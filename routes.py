"""All pages and JSON APIs for logged-in users."""
import os
import uuid
from datetime import date, datetime

from flask import (Blueprint, abort, current_app, flash, jsonify, redirect,
                   render_template, request, send_from_directory, url_for)
from flask_login import current_user, login_required

import verification
from ai import google_check, ocr, predictor
from database import get_db
from scheduler import FMT, create_due_reminders

bp = Blueprint("main", __name__)

@bp.route("/")
def home():
    return render_template("home.html")

@bp.route("/dashboard")
@login_required
def dashboard():
    db, uid = get_db(), current_user.patient_user_id

    def count(sql, *args):
        return db.execute(sql, (uid, *args)).fetchone()[0]

    stats = {
        "medicines": count("SELECT COUNT(*) FROM medicines WHERE user_id=?"),
        "scans": count("SELECT COUNT(*) FROM scan_history WHERE user_id=?"),
        "pending": count("SELECT COUNT(*) FROM reminder_history WHERE user_id=? AND status='pending'"),
        "taken": count("SELECT COUNT(*) FROM reminder_history WHERE user_id=? AND status LIKE 'taken%' "
                       "AND date(due_at)=?", date.today().isoformat()),
    }
    today = db.execute("""SELECT s.reminder_time, m.name, m.strength FROM medicine_schedules s
        JOIN medicines m ON m.id=s.medicine_id
        WHERE m.user_id=? AND s.active=1 AND ? BETWEEN s.start_date AND s.end_date
        ORDER BY s.reminder_time""", (uid, date.today().isoformat())).fetchall()
    return render_template("dashboard.html", stats=stats, today=today)

# ---------- Verification ----------
@bp.route("/verify")
@login_required
def verify():
    db = get_db()
    meds = db.execute("SELECT * FROM medicines WHERE user_id=? ORDER BY name",
                      (current_user.patient_user_id,)).fetchall()
    reminder = None
    if request.args.get("reminder"):
        reminder = db.execute("SELECT * FROM reminder_history WHERE id=? AND user_id=? AND status='pending'",
                              (request.args["reminder"], current_user.patient_user_id)).fetchone()
    return render_template("verify.html", medicines=meds, reminder=reminder,
                           model_ready=predictor.model_ready(current_app.config))

@bp.route("/api/verify", methods=["POST"])
@login_required
def api_verify():
    db = get_db()
    file = request.files.get("image")
    name = request.form.get("prescribed_name", "").strip()
    strength = request.form.get("strength", "").strip()
    reminder_id = request.form.get("reminder_id") or None
    if reminder_id:
        row = db.execute("""SELECT r.id, m.name, m.strength FROM reminder_history r
            JOIN medicine_schedules s ON s.id=r.schedule_id JOIN medicines m ON m.id=s.medicine_id
            WHERE r.id=? AND r.user_id=?""", (reminder_id, current_user.patient_user_id)).fetchone()
        if not row:
            return jsonify(error="Reminder not found."), 404
        name, strength = row["name"], row["strength"]
    if not file or not name:
        return jsonify(error="Choose a photo and enter the prescribed medicine."), 400
    try:
        image = predictor.decode_image(file.read())
        if request.form.get("mode") == "wrapper":
            prediction = google_check.identify(ocr.read_wrapper(image), name)
        else:
            prediction = predictor.predict(image, current_app.config)
    except ValueError as exc:
        return jsonify(error=str(exc)), 400
    except FileNotFoundError:
        return jsonify(error="The AI model is not trained yet. Run: python ml/train.py"), 503

    result, message = verification.compare(prediction, name, strength)
    filename = f"{current_user.id}_{uuid.uuid4().hex}.jpg"
    predictor.save_image(image, os.path.join(current_app.config["UPLOAD_FOLDER"], filename))
    cur = db.execute("""INSERT INTO scan_history (user_id,reminder_id,image_file,predicted_name,
        confidence,imprint_text,prescribed_name,result,message) VALUES (?,?,?,?,?,?,?,?,?)""",
        (current_user.patient_user_id, reminder_id, filename, prediction["name"], prediction["confidence"],
         prediction["imprint"], f"{name} {strength}".strip(), result, message))
    db.commit()
    return jsonify(scan_id=cur.lastrowid, result=result, message=message,
                   predicted=prediction["name"] if prediction["reliable"] else None,
                   confidence=prediction["confidence"], imprint=prediction["imprint"],
                   google_url=prediction.get("google_url", ""),
                   disclaimer=verification.DISCLAIMER)

@bp.route("/uploads/<int:scan_id>")
@login_required
def scan_image(scan_id):
    row = get_db().execute("SELECT image_file FROM scan_history WHERE id=? AND user_id=?",
                           (scan_id, current_user.patient_user_id)).fetchone()
    if not row:
        abort(404)
    return send_from_directory(current_app.config["UPLOAD_FOLDER"], row["image_file"])

# ---------- Reminders ----------
@bp.route("/reminders", methods=["GET", "POST"])
@login_required
def reminders():
    db = get_db()
    if request.method == "POST":
        if current_user.role == "family":
            flash("Family members can view medicines. Only the patient can add medicines.", "warning")
            return redirect(url_for("main.reminders"))
        f = request.form
        name, start, end = f.get("name", "").strip(), f.get("start_date", ""), f.get("end_date", "")
        times = sorted({t for t in f.getlist("times") if t})
        try:
            date.fromisoformat(start), date.fromisoformat(end)
            for t in times:
                datetime.strptime(t, "%H:%M")
            valid = bool(name and times and start <= end)
        except ValueError:
            valid = False
        if not valid:
            flash("Enter a name, valid dates (end not before start) and at least one time.", "danger")
        else:
            med = db.execute("INSERT INTO medicines (user_id,name,strength,notes) VALUES (?,?,?,?)",
                (current_user.id, name, f.get("strength", "").strip(), f.get("notes", "").strip())).lastrowid
            now = datetime.now().strftime(FMT)
            for t in times:
                db.execute("""INSERT INTO medicine_schedules (medicine_id,start_date,end_date,
                    reminder_time,created_at) VALUES (?,?,?,?,?)""", (med, start, end, t, now))
            db.commit()
            flash("Reminder saved.", "success")
            return redirect(url_for("main.reminders"))
    rows = db.execute("""SELECT m.id, m.name, m.strength, m.notes, s.start_date, s.end_date,
        group_concat(s.reminder_time, ', ') AS times FROM medicines m
        JOIN medicine_schedules s ON s.medicine_id=m.id WHERE m.user_id=? AND s.active=1
        GROUP BY m.id ORDER BY m.name""", (current_user.patient_user_id,)).fetchall()
    return render_template("reminders.html", medicines=rows, today=date.today().isoformat())

@bp.route("/medicines/<int:med_id>/delete", methods=["POST"])
@login_required
def delete_medicine(med_id):
    if current_user.role == "family":
        flash("Family members cannot delete medicines.", "warning")
        return redirect(url_for("main.reminders"))
    db = get_db()
    if db.execute("SELECT 1 FROM medicines WHERE id=? AND user_id=?", (med_id, current_user.id)).fetchone():
        db.execute("""UPDATE reminder_history SET status='cancelled' WHERE status='pending' AND schedule_id IN
            (SELECT id FROM medicine_schedules WHERE medicine_id=?)""", (med_id,))
        db.execute("DELETE FROM medicines WHERE id=?", (med_id,))
        db.commit()
        flash("Medicine removed.", "info")
    return redirect(url_for("main.reminders"))

@bp.route("/api/due")
@login_required
def api_due():
    create_due_reminders(current_app.config["DATABASE"])
    rows = get_db().execute("""SELECT r.id, r.medicine_name, r.due_at,
        (SELECT result FROM scan_history WHERE reminder_id=r.id ORDER BY id DESC LIMIT 1) AS scan
        FROM reminder_history r WHERE r.user_id=? AND r.status='pending' ORDER BY r.due_at""",
        (current_user.patient_user_id,)).fetchall()
    return jsonify([dict(r) for r in rows])

@bp.route("/api/reminders/<int:rid>/ack", methods=["POST"])
@login_required
def api_ack(rid):
    db = get_db()
    data = request.get_json(silent=True) or {}
    if not db.execute("SELECT 1 FROM reminder_history WHERE id=? AND user_id=? AND status='pending'",
                      (rid, current_user.patient_user_id)).fetchone():
        return jsonify(error="Reminder not found."), 404
    if data.get("action") == "skipped":
        status = "skipped"
    else:
        scan = db.execute("SELECT result FROM scan_history WHERE reminder_id=? ORDER BY id DESC LIMIT 1",
                          (rid,)).fetchone()
        if not scan:
            return jsonify(error="Please scan the tablet first."), 409
        if scan["result"] == "match":
            status = "taken (image matched)"
        elif data.get("label_checked") is True:
            status = "taken (label checked, image not matched)"
        else:
            return jsonify(error="The scan did not match. Check the label first."), 409
    db.execute("UPDATE reminder_history SET status=?, acknowledged_at=? WHERE id=?",
               (status, datetime.now().strftime(FMT), rid))
    db.commit()
    return jsonify(ok=True, status=status)

# ---------- History and pharmacy ----------
@bp.route("/history")
@login_required
def history():
    db = get_db()
    scans = db.execute("SELECT * FROM scan_history WHERE user_id=? ORDER BY id DESC LIMIT 100",
                       (current_user.patient_user_id,)).fetchall()
    logs = db.execute("SELECT * FROM reminder_history WHERE user_id=? ORDER BY due_at DESC LIMIT 100",
                      (current_user.patient_user_id,)).fetchall()
    return render_template("history.html", scans=scans, logs=logs)

@bp.route("/pharmacy")
@login_required
def pharmacy():
    meds = get_db().execute("SELECT name, strength FROM medicines WHERE user_id=?",
                            (current_user.patient_user_id,)).fetchall()
    return render_template("pharmacy.html", medicines=meds)