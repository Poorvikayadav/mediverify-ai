"""Desktop pop-up, alarm sound and spoken message on the computer running Flask.
Each one is optional: if a library fails, the others still work."""
import logging
import subprocess
import sys
import threading

log = logging.getLogger(__name__)


def _speak(text):
    # pyttsx3 runs in its own process because it can hang inside background threads.
    code = "import sys,pyttsx3; e=pyttsx3.init(); e.setProperty('rate',150); e.say(sys.argv[1]); e.runAndWait()"
    subprocess.run([sys.executable, "-c", code, text], timeout=30, check=True)


def _run(medicine, sound_path):
    message = f"Time to take your medicine: {medicine}"
    try:
        from plyer import notification
        notification.notify(title="MediVerify AI", message=message, timeout=15)
    except Exception as exc:
        log.warning("Pop-up not available: %s", exc)
    try:
        from playsound3 import playsound
        playsound(sound_path)
    except Exception as exc:
        log.warning("Sound not available: %s", exc)
    try:
        _speak(message)
    except Exception as exc:
        log.warning("Voice not available: %s", exc)


def alert(medicine, sound_path):
    threading.Thread(target=_run, args=(medicine, sound_path), daemon=True).start()
