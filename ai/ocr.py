"""Read the letters printed on a tablet using EasyOCR (optional)."""
import logging
import re

import cv2

log = logging.getLogger(__name__)
_reader = None
_failed = False


def normalise(text):
    """OCR often confuses look-alike characters, so treat them as the same."""
    return re.sub(r"[^A-Z0-9]", "", text.upper()).translate(str.maketrans("OQSZI", "00521"))


def contains(seen, code):
    return bool(code) and normalise(code) in normalise(seen)


def read_imprint(image):
    """Return every reading of the tablet, tried at a few angles, separated by spaces."""
    global _reader, _failed
    if _failed:
        return ""
    try:
        if _reader is None:
            import easyocr                       # slow to load, so load only when needed
            _reader = easyocr.Reader(["en"], gpu=False, verbose=False)
        image = cv2.resize(image, (400, 400), interpolation=cv2.INTER_CUBIC)
        readings = []
        for angle in (0, 180, -15, 15):
            turn = cv2.getRotationMatrix2D((200, 200), angle, 1.0)
            turned = cv2.warpAffine(image, turn, (400, 400), borderMode=cv2.BORDER_REPLICATE)
            words = _reader.readtext(turned, allowlist="ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789")
            text = "".join(w[1] for w in words if w[2] > 0.3)
            if text and text not in readings:
                readings.append(text)
        return " ".join(readings)
    except Exception as exc:
        log.warning("OCR switched off: %s", exc)
        _failed = True
        return ""
