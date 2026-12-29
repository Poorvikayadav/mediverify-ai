"""Draw a SAMPLE dataset of made-up tablets so you can train and demo today.
These are NOT real medicines.   Run:  python ml/generate_dataset.py"""
import json
import os

import cv2
import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "dataset")
SAMPLES = os.path.join(ROOT, "sample_images")

# name: (colour in BGR, half-width, half-height, imprint, score line)
TABLETS = {
    "Demoxin 5":     ((235, 238, 240), 90, 90, "DX5", True),
    "Samplol 20":    ((60, 60, 205), 130, 62, "SL20", False),
    "Testamine 10":  ((50, 210, 240), 88, 88, "TM10", False),
    "Mockprofen 40": ((180, 150, 240), 115, 78, "MK40", True),
    "Trialzole 2":   ((200, 120, 40), 72, 72, "TZ2", False),
}
rng = np.random.default_rng(7)


def draw(name):
    colour, rx, ry, code, line = TABLETS[name]
    base = rng.integers(60, 200) + rng.integers(-15, 16, 3)
    img = np.clip(base + rng.normal(0, 4, (400, 400, 3)), 0, 255).astype(np.uint8)
    if abs(int(base.mean()) - int(np.mean(colour))) < 35:   # keep tablet visible
        img = (img * 0.55).astype(np.uint8)
    layer, mask = np.zeros_like(img), np.zeros(img.shape[:2], np.uint8)
    centre = (200, 200)
    if rx > ry * 1.6:     # capsule shape
        for target, col in ((layer, colour), (mask, 255)):
            cv2.line(target, (200 - rx + ry, 200), (200 + rx - ry, 200), col, ry * 2)
    else:
        cv2.ellipse(layer, centre, (rx, ry), 0, 0, 360, colour, -1, cv2.LINE_AA)
        cv2.ellipse(mask, centre, (rx, ry), 0, 0, 360, 255, -1)
    dark = tuple(int(c * 0.5) for c in colour)
    (tw, th), _ = cv2.getTextSize(code, cv2.FONT_HERSHEY_SIMPLEX, 1.2, 3)
    cv2.putText(layer, code, (200 - tw // 2, 200 + th // 2 - (18 if line else 0)),
                cv2.FONT_HERSHEY_SIMPLEX, 1.2, dark, 3, cv2.LINE_AA)
    if line:
        cv2.line(layer, (200 - rx + 25, 222), (200 + rx - 25, 222), dark, 3)
    # random rotation, size and position
    m = cv2.getRotationMatrix2D(centre, rng.uniform(-25, 25), rng.uniform(0.7, 1.15))
    m[:, 2] += rng.uniform(-35, 35, 2)
    layer = cv2.warpAffine(layer, m, (400, 400))
    mask = cv2.warpAffine(mask, m, (400, 400))
    shadow = cv2.GaussianBlur(np.roll(mask, (8, 8), (0, 1)), (21, 21), 0)[..., None] / 255.0
    img = img * (1 - 0.35 * shadow)
    alpha = cv2.GaussianBlur(mask, (3, 3), 0)[..., None] / 255.0
    img = img * (1 - alpha) + layer * alpha
    img = img * rng.uniform(0.85, 1.12) + rng.normal(0, 3, img.shape)
    return np.clip(img, 0, 255).astype(np.uint8)


def main():
    os.makedirs(SAMPLES, exist_ok=True)
    for name in TABLETS:
        folder = os.path.join(DATA, name)
        os.makedirs(folder, exist_ok=True)
        for i in range(150):
            cv2.imwrite(os.path.join(folder, f"{i:03}.jpg"), draw(name))
        cv2.imwrite(os.path.join(SAMPLES, f"{name.replace(' ', '_')}.jpg"), draw(name))
    with open(os.path.join(DATA, "imprints.json"), "w") as f:
        json.dump({n: v[3] for n, v in TABLETS.items()}, f, indent=2)
    print(f"Created {150 * len(TABLETS)} training images in {DATA}")


if __name__ == "__main__":
    main()
