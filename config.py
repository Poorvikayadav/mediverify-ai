"""All settings in one place."""
import os
import secrets

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
INSTANCE_DIR = os.path.join(BASE_DIR, "instance")
os.makedirs(INSTANCE_DIR, exist_ok=True)


def _secret_key():
    """Create a random key on first run and reuse it, so logins survive restarts."""
    path = os.path.join(INSTANCE_DIR, "secret_key")
    if not os.path.exists(path):
        with open(path, "w") as f:
            f.write(secrets.token_hex(32))
    with open(path) as f:
        return f.read().strip()


class Config:
    SECRET_KEY = _secret_key()
    DATABASE = os.path.join(INSTANCE_DIR, "mediverify.db")
    UPLOAD_FOLDER = os.path.join(BASE_DIR, "uploads")
    MODEL_PATH = os.path.join(BASE_DIR, "models", "tablet_model.keras")
    META_PATH = os.path.join(BASE_DIR, "models", "model_info.json")
    MAX_CONTENT_LENGTH = 6 * 1024 * 1024        # 6 MB upload limit
    CONFIDENCE_THRESHOLD = 0.80                 # below this = "cannot identify"
    MARGIN_THRESHOLD = 0.30                     # gap between 1st and 2nd guess
    ENABLE_OCR = True                           # read the imprint with EasyOCR
    REQUIRE_IMPRINT = True                      # no match unless the printed code is read
    DESKTOP_ALERTS = True                       # pop-up, sound and voice on this computer
    ALARM_SOUND = os.path.join(BASE_DIR, "static", "sounds", "alarm.wav")
