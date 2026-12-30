"""Start the website with:  python app.py"""
import logging
import os
import secrets

from flask import Flask, abort, request, send_file, session

import scheduler
from auth import bp as auth_bp, login_manager
from config import Config
from database import init_db
from routes import bp as main_bp

def create_app(overrides=None):
    app = Flask(__name__)
    app.config.from_object(Config)
    app.config.update(overrides or {})
    os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)
    init_db(app)
    login_manager.init_app(app)
    app.register_blueprint(auth_bp)
    app.register_blueprint(main_bp)

    def csrf_token():
        if "csrf" not in session:
            session["csrf"] = secrets.token_hex(16)
        return session["csrf"]

    @app.before_request
    def check_csrf():
        """Stops other websites from submitting forms as the logged-in user."""
        if request.method == "POST":
            sent = request.form.get("csrf") or request.headers.get("X-CSRF-Token", "")
            if not secrets.compare_digest(sent.encode(), session.get("csrf", "-").encode()):
                abort(400, "Page expired. Go back, refresh and try again.")

    app.jinja_env.globals["csrf_token"] = csrf_token

    @app.route("/tts")
    def tts():
        from gtts import gTTS
        import io
        text = request.args.get("text", "")
        lang = request.args.get("lang", "en")
        mp3 = io.BytesIO()
        gTTS(text=text, lang=lang).write_to_fp(mp3)
        mp3.seek(0)
        return send_file(mp3, mimetype="audio/mpeg")

    return app

app = create_app()

if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    if app.config["DESKTOP_ALERTS"]:
        scheduler.start(app)
    # use_reloader=False prevents the scheduler from starting twice.
    app.run(
        host="0.0.0.0",
        port=int(os.environ.get("PORT", "5000")),
        debug=False,
        use_reloader=False,
    )