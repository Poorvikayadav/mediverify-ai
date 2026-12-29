"""Load the trained model and decide whether a prediction can be trusted."""
import json
import os
import threading

import cv2
import numpy as np

from ai import ocr
from ai.preprocess import crop_tablet, prepare, quality_problem

_cache = {}
_lock = threading.Lock()


def model_ready(config):
    return os.path.exists(config["MODEL_PATH"]) and os.path.exists(config["META_PATH"])


def decode_image(data):
    image = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR) if data else None
    if image is None:
        raise ValueError("That file is not a readable image. Use a JPG or PNG.")
    scale = 1000 / max(image.shape[:2])
    if scale < 1:
        image = cv2.resize(image, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
    return image


def save_image(image, path):
    cv2.imwrite(path, image)


def _load(config):
    if not model_ready(config):
        raise FileNotFoundError(config["MODEL_PATH"])
    stamp = os.path.getmtime(config["MODEL_PATH"])
    with _lock:
        if _cache.get("stamp") != stamp:
            import tensorflow as tf
            model = tf.keras.models.load_model(config["MODEL_PATH"])
            with open(config["META_PATH"]) as f:
                meta = json.load(f)
            both = tf.keras.Model(model.input,
                                  [model.output, model.get_layer("features").output])
            _cache.update(stamp=stamp, model=both, meta=meta)
    return _cache["model"], _cache["meta"]


def predict(image, config):
    model, meta = _load(config)
    probs, features = model(prepare(image)[None], training=False)
    probs, features = probs.numpy()[0], features.numpy()[0]
    order = probs.argsort()[::-1]
    best, second = order[0], order[1]
    name = meta["classes"][best]
    confidence = float(probs[best])

    # A classifier must always pick a class, even for a photo of a shoe.
    # So also check that the features look like the training photos of that class.
    features = features / (np.linalg.norm(features) + 1e-8)
    similarity = float(features @ np.array(meta["centroids"][best]))

    imprint = ocr.read_imprint(crop_tablet(image)) if config["ENABLE_OCR"] else ""
    imprints = meta.get("imprints", {})
    other = [n for n, code in imprints.items() if n != name and ocr.contains(imprint, code)]
    expected = imprints.get(name, "")

    reason = quality_problem(image)
    if not reason and name.lower().startswith("unknown"):
        reason = "It does not look like any tablet the system knows."
    if not reason and (confidence < config["CONFIDENCE_THRESHOLD"]
                       or confidence - probs[second] < config["MARGIN_THRESHOLD"]):
        reason = "The confidence is too low."
    if not reason and similarity < meta["min_similarity"][best]:
        reason = "It looks different from the training photos."
    if not reason and other:
        reason = f"The printed letters suggest {other[0]}, which disagrees with the shape and colour."
    if not reason and config["REQUIRE_IMPRINT"] and expected and not ocr.contains(imprint, expected):
        reason = "I could not read the expected letters on the tablet. Turn the printed side up."
    if reason:
        reason += " Retake it in good light on a plain background."

    return {"name": name, "confidence": round(confidence, 4), "imprint": imprint,
            "reliable": not reason, "reason": reason}
