"""OpenCV preprocessing. Training and prediction MUST both use this file."""
import cv2
import numpy as np

IMG_SIZE = 160


def quality_problem(image):
    """Return a reason if the photo is unusable, otherwise ''."""
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    if min(gray.shape) < 100:
        return "The photo is too small."
    if gray.mean() < 40:
        return "The photo is too dark."
    small = cv2.resize(gray, (320, 320))
    if cv2.Laplacian(small, cv2.CV_64F).var() < 15:
        return "The photo is blurred or shows no clear object."
    return ""


def crop_tablet(image):
    """Cut out the tablet: find what differs from the background colour at the border."""
    h, w = image.shape[:2]
    lab = cv2.cvtColor(cv2.GaussianBlur(image, (5, 5), 0), cv2.COLOR_BGR2LAB).astype(np.float32)
    border = np.concatenate([lab[0], lab[-1], lab[:, 0], lab[:, -1]])
    diff = np.linalg.norm(lab - np.median(border, axis=0), axis=2)
    diff = np.clip(diff, 0, 255).astype(np.uint8)
    otsu, _ = cv2.threshold(diff, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    mask = (diff > max(otsu, 12)).astype(np.uint8) * 255
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, np.ones((9, 9), np.uint8))
    contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    if contours:
        x, y, cw, ch = cv2.boundingRect(max(contours, key=cv2.contourArea))
        if cw * ch > 0.02 * w * h:
            side = int(max(cw, ch) * 1.2)
            cx, cy = x + cw // 2, y + ch // 2
            padded = cv2.copyMakeBorder(image, side, side, side, side, cv2.BORDER_REPLICATE)
            x0, y0 = cx - side // 2 + side, cy - side // 2 + side
            return padded[y0:y0 + side, x0:x0 + side]
    side = min(h, w)
    return image[(h - side) // 2:(h + side) // 2, (w - side) // 2:(w + side) // 2]


def prepare(image):
    """BGR photo -> 160x160 RGB float array (0-255), ready for the network."""
    crop = cv2.resize(crop_tablet(image), (IMG_SIZE, IMG_SIZE), interpolation=cv2.INTER_AREA)
    return cv2.cvtColor(crop, cv2.COLOR_BGR2RGB).astype(np.float32)
