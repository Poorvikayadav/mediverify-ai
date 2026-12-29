"""Train the CNN.   python ml/train.py            (transfer learning, needs internet once)
                 python ml/train.py --scratch   (small CNN, works offline)
Folders inside dataset/ are the class names."""
import argparse
import json
import os
import random
import sys

import cv2
import numpy as np
import tensorflow as tf
from tensorflow.keras import layers

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from ai.preprocess import IMG_SIZE, prepare   # noqa: E402

AUGMENT = tf.keras.Sequential([
    layers.RandomFlip("horizontal_and_vertical"),
    layers.RandomRotation(0.15),
    layers.RandomZoom(0.1),
    layers.RandomContrast(0.15),
])


def load_data(folder):
    classes = sorted(d for d in os.listdir(folder) if os.path.isdir(os.path.join(folder, d)))
    if len(classes) < 2:
        sys.exit("Need at least 2 class folders in dataset/")
    splits = {"train": ([], []), "val": ([], []), "test": ([], [])}
    for label, name in enumerate(classes):
        files = sorted(os.listdir(os.path.join(folder, name)))
        random.Random(1).shuffle(files)
        images = [cv2.imread(os.path.join(folder, name, f)) for f in files]
        images = [prepare(i) for i in images if i is not None]
        n = len(images)
        if n < 10:
            sys.exit(f"{name}: needs at least 10 photos (100+ recommended)")
        a, b = int(n * 0.7), int(n * 0.85)
        for key, part in (("train", images[:a]), ("val", images[a:b]), ("test", images[b:])):
            splits[key][0].extend(part)
            splits[key][1].extend([label] * len(part))
    return classes, {k: (np.array(x), np.array(y)) for k, (x, y) in splits.items()}


def build_model(n_classes, scratch):
    inputs = layers.Input((IMG_SIZE, IMG_SIZE, 3))
    if scratch:
        x = layers.Rescaling(1 / 255)(inputs)
        for filters in (32, 64, 128, 128):
            x = layers.Conv2D(filters, 3, padding="same", use_bias=False)(x)
            x = layers.BatchNormalization(momentum=0.8)(x)
            x = layers.ReLU()(x)
            x = layers.MaxPooling2D()(x)
        base = None
    else:
        base = tf.keras.applications.MobileNetV2(input_shape=(IMG_SIZE, IMG_SIZE, 3),
                                                 include_top=False, weights="imagenet")
        base.trainable = False
        x = layers.Rescaling(1 / 127.5, offset=-1)(inputs)
        x = base(x, training=False)
    x = layers.GlobalAveragePooling2D()(x)
    x = layers.Dense(128, activation="relu", name="features")(x)
    x = layers.Dropout(0.3)(x)
    outputs = layers.Dense(n_classes, activation="softmax")(x)
    return tf.keras.Model(inputs, outputs), base


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--data", default=os.path.join(ROOT, "dataset"))
    parser.add_argument("--scratch", action="store_true")
    parser.add_argument("--epochs", type=int, default=15)
    args = parser.parse_args()
    tf.keras.utils.set_random_seed(1)

    classes, data = load_data(args.data)
    (x_train, y_train), (x_val, y_val), (x_test, y_test) = data["train"], data["val"], data["test"]
    print("Classes:", classes, "| train", len(x_train), "val", len(x_val), "test", len(x_test))

    train = (tf.data.Dataset.from_tensor_slices((x_train, y_train))
             .shuffle(len(x_train)).batch(16)
             .map(lambda x, y: (tf.clip_by_value(AUGMENT(x, training=True), 0, 255), y)))
    val = tf.data.Dataset.from_tensor_slices((x_val, y_val)).batch(16)

    model, base = build_model(len(classes), args.scratch)

    def fit(rate, epochs):
        model.compile(optimizer=tf.keras.optimizers.Adam(rate), loss="sparse_categorical_crossentropy",
                      metrics=["accuracy"])
        model.fit(train, validation_data=val, epochs=epochs, verbose=2,
                  callbacks=[tf.keras.callbacks.EarlyStopping(
                      monitor="val_loss", patience=6, restore_best_weights=True, start_from_epoch=8)])

    fit(1e-3, args.epochs)
    if base is not None:                      # fine-tune the last layers gently
        base.trainable = True
        for layer in base.layers[:-30]:
            layer.trainable = False
        fit(1e-5, 5)

    loss, acc = model.evaluate(x_test, y_test, verbose=0)
    predicted = model.predict(x_test, verbose=0).argmax(1)
    matrix = tf.math.confusion_matrix(y_test, predicted).numpy()
    print(f"\nTest accuracy: {acc:.1%}\nConfusion matrix (rows = true class):\n{matrix}")

    # "Typical features" of each class, used to reject unfamiliar photos.
    extractor = tf.keras.Model(model.input, model.get_layer("features").output)

    def features(x):
        f = extractor.predict(x, verbose=0)
        return f / (np.linalg.norm(f, axis=1, keepdims=True) + 1e-8)

    f_train, f_val = features(x_train), features(x_val)
    centroids, minimums = [], []
    for i in range(len(classes)):
        c = f_train[y_train == i].mean(0)
        c /= np.linalg.norm(c) + 1e-8
        centroids.append(c)
        minimums.append(float(np.percentile(f_val[y_val == i] @ c, 2) - 0.03))

    imprint_file = os.path.join(args.data, "imprints.json")
    imprints = json.load(open(imprint_file)) if os.path.exists(imprint_file) else {}
    os.makedirs(os.path.join(ROOT, "models"), exist_ok=True)
    model.save(os.path.join(ROOT, "models", "tablet_model.keras"))
    with open(os.path.join(ROOT, "models", "model_info.json"), "w") as f:
        json.dump({"classes": classes, "centroids": np.array(centroids).tolist(),
                   "min_similarity": minimums, "imprints": imprints,
                   "test_accuracy": float(acc)}, f)
    print("Saved models/tablet_model.keras and models/model_info.json")


if __name__ == "__main__":
    main()
