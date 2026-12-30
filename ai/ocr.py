"""Read the letters printed on a tablet or wrapper using EasyOCR (optional)."""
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

def _get_reader():
    global _reader
    if _reader is None:
        import easyocr
        _reader = easyocr.Reader(["en"], gpu=False, verbose=False)
    return _reader

def read_imprint(image):
    """Return every reading of the tablet, tried at a few angles, separated by spaces."""
    global _failed
    if _failed:
        return ""
    try:
        reader = _get_reader()
        image = cv2.resize(image, (400, 400), interpolation=cv2.INTER_CUBIC)
        readings = []
        for angle in (0, 180, -15, 15):
            turn = cv2.getRotationMatrix2D((200, 200), angle, 1.0)
            turned = cv2.warpAffine(image, turn, (400, 400), borderMode=cv2.BORDER_REPLICATE)
            words = reader.readtext(turned, allowlist="ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789")
            text = "".join(w[1] for w in words if w[2] > 0.3)
            if text and text not in readings:
                readings.append(text)
        return " ".join(readings)
    except Exception as exc:
        log.warning("OCR switched off: %s", exc)
        _failed = True
        return ""

def read_wrapper(image):
    """Read all text on a wrapper, trying all 4 directions (strip may be sideways)."""
    global _failed
    if _failed:
        return ""
    try:
        reader = _get_reader()
        # Make image bigger so small printed letters are readable
        scale = 2000 / max(image.shape[:2])
        big = cv2.resize(image, None, fx=scale, fy=scale, interpolation=cv2.INTER_CUBIC)

        # Sharper black-and-white version also
        gray = cv2.cvtColor(big, cv2.COLOR_BGR2GRAY)
        gray = cv2.createCLAHE(clipLimit=2.0).apply(gray)
        sharp = cv2.cvtColor(gray, cv2.COLOR_GRAY2BGR)

        versions = [
            big,
            cv2.rotate(big, cv2.ROTATE_90_CLOCKWISE),
            cv2.rotate(big, cv2.ROTATE_90_COUNTERCLOCKWISE),
            cv2.rotate(big, cv2.ROTATE_180),
            sharp,
            cv2.rotate(sharp, cv2.ROTATE_90_CLOCKWISE),
            cv2.rotate(sharp, cv2.ROTATE_90_COUNTERCLOCKWISE),
        ]

        seen_words = []
        for turned in versions:
            words = reader.readtext(turned)
            for w in words:
                word = w[1].strip()
                if w[2] > 0.2 and word and word.upper() not in [x.upper() for x in seen_words]:
                    seen_words.append(word)
            # If medicine-like long word found, no need to try all versions
            if any(len(re.sub(r"[^A-Za-z]", "", x)) >= 7 for x in seen_words):
                # still continue a little? break for speed after 2 versions
                if len(seen_words) >= 5:
                    break
        return " ".join(seen_words)
    except Exception as exc:
        log.warning("OCR switched off: %s", exc)
        _failed = True
        return ""