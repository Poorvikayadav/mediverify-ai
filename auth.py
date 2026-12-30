"""Registration, login, logout and profile."""
from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import (LoginManager, UserMixin, current_user, login_required,
                         login_user, logout_user)
from werkzeug.security import check_password_hash, generate_password_hash

from database import get_db, make_family_code

bp = Blueprint("auth", __name__)
login_manager = LoginManager()
login_manager.login_view = "auth.login"

class User(UserMixin):
    def __init__(self, row):
        self.id = row["id"]
        self.name = row["name"]
        self.email = row["email"]
        self.phone = row["phone"]
        self.created_at = row["created_at"]
        self.role = row["role"] or "patient"
        self.family_code = row["family_code"] or ""
        self.patient_id = row["patient_id"]
        # Family member sees patient's medicines/reminders
        self.patient_user_id = row["patient_id"] if self.role == "family" and row["patient_id"] else row["id"]

@login_manager.user_loader
def load_user(user_id):
    row = get_db().execute("SELECT * FROM users WHERE id=?", (user_id,)).fetchone()
    return User(row) if row else None

@bp.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        family_code = request.form.get("family_code", "").strip().upper()
        db = get_db()
        patient = None
        if family_code:
            patient = db.execute(
                "SELECT * FROM users WHERE family_code=? AND role='patient'",
                (family_code,)).fetchone()
        if not name or "@" not in email:
            flash("Please enter your name and a valid email.", "danger")
        elif len(password) < 8:
            flash("Password must be at least 8 characters.", "danger")
        elif password != request.form.get("confirm", ""):
            flash("The two passwords do not match.", "danger")
        elif db.execute("SELECT 1 FROM users WHERE email=?", (email,)).fetchone():
            flash("That email is already registered.", "warning")
        elif family_code and not patient:
            flash("Family code not found. Check the code and try again.", "danger")
        elif patient:
            # Joining as family member
            db.execute("""INSERT INTO users (name,email,password_hash,role,patient_id)
                          VALUES (?,?,?,'family',?)""",
                       (name, email, generate_password_hash(password), patient["id"]))
            db.commit()
            flash("Family account created. Please log in.", "success")
            return redirect(url_for("auth.login"))
        else:
            # New patient gets own family code
            db.execute("""INSERT INTO users (name,email,password_hash,role,family_code)
                          VALUES (?,?,?,'patient',?)""",
                       (name, email, generate_password_hash(password), make_family_code(db)))
            db.commit()
            flash("Account created. Please log in.", "success")
            return redirect(url_for("auth.login"))
    return render_template("register.html")

@bp.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        row = get_db().execute("SELECT * FROM users WHERE email=?", (email,)).fetchone()
        if row and check_password_hash(row["password_hash"], request.form.get("password", "")):
            login_user(User(row))
            return redirect(url_for("main.dashboard"))
        flash("Wrong email or password.", "danger")
    return render_template("login.html")

@bp.route("/logout", methods=["POST"])
@login_required
def logout():
    logout_user()
    return redirect(url_for("main.home"))

@bp.route("/profile", methods=["GET", "POST"])
@login_required
def profile():
    db = get_db()
    # Safety: patient without code gets one now
    if current_user.role == "patient" and not current_user.family_code:
        code = make_family_code(db)
        db.execute("UPDATE users SET family_code=? WHERE id=?", (code, current_user.id))
        db.commit()
        current_user.family_code = code
    if request.method == "POST":
        name = request.form.get("name", "").strip() or current_user.name
        phone = request.form.get("phone", "").strip()
        db.execute("UPDATE users SET name=?, phone=? WHERE id=?", (name, phone, current_user.id))
        new = request.form.get("new_password", "")
        if new:
            row = db.execute("SELECT password_hash FROM users WHERE id=?", (current_user.id,)).fetchone()
            if len(new) < 8 or not check_password_hash(row[0], request.form.get("current_password", "")):
                flash("Password not changed: check the current password; new one needs 8+ characters.", "danger")
            else:
                db.execute("UPDATE users SET password_hash=? WHERE id=?",
                           (generate_password_hash(new), current_user.id))
        db.commit()
        flash("Profile saved.", "success")
        return redirect(url_for("auth.profile"))
    return render_template("profile.html")