"""All settings in one place."""
import os
import secrets

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
INSTANCE_DIR = os.environ.get("INSTANCE_DIR", os.path.join(BASE_DIR, "instance"))
os.makedirs(INSTANCE_DIR, exist_ok=True)

def _secret_key():
    """Create a random key on first run and reuse it, so logins survive restarts."""
    if os.environ.get("SECRET_KEY"):
        return os.environ["SECRET_KEY"]
    path = os.path.join(INSTANCE_DIR, "secret_key")
    if not os.path.exists(path):
        with open(path, "w") as f:
            f.write(secrets.token_hex(32))
    with open(path) as f:
        return f.read().strip()

def _on(name, default=True):
    value = os.environ.get(name)
    if value is None:
        return default
    return value.strip().lower() in ("1", "true", "yes", "on")

class Config:
    SECRET_KEY = _secret_key()
    DATABASE = os.environ.get("DATABASE", os.path.join(INSTANCE_DIR, "mediverify.db"))
    UPLOAD_FOLDER = os.environ.get("UPLOAD_FOLDER", os.path.join(BASE_DIR, "uploads"))
    MODEL_PATH = os.path.join(BASE_DIR, "models", "tablet_model.keras")
    META_PATH = os.path.join(BASE_DIR, "models", "model_info.json")
    MAX_CONTENT_LENGTH = 6 * 1024 * 1024
    CONFIDENCE_THRESHOLD = 0.80
    MARGIN_THRESHOLD = 0.30
    ENABLE_OCR = _on("ENABLE_OCR", True)
    REQUIRE_IMPRINT = _on("REQUIRE_IMPRINT", ENABLE_OCR)
    DESKTOP_ALERTS = _on("DESKTOP_ALERTS", True)
    INVITE_CODE = os.environ.get("INVITE_CODE", "")
    ALARM_SOUND = os.path.join(BASE_DIR, "static", "sounds", "alarm.wav")