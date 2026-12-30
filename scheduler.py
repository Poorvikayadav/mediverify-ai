"""APScheduler job that turns schedules into 'pending' reminders."""
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from apscheduler.schedulers.background import BackgroundScheduler

import notifier
from database import connect

FMT = "%Y-%m-%d %H:%M"
IST = ZoneInfo("Asia/Kolkata")

def create_due_reminders(db_path, now=None):
    """Create a reminder row for every dose that became due in the last 24 hours.
    Returns the names of the newly created ones."""
    now = now or datetime.now(IST).replace(tzinfo=None)
    conn = connect(db_path)
    new = []
    rows = conn.execute("""SELECT s.*, m.name, m.strength, m.user_id FROM medicine_schedules s
                           JOIN medicines m ON m.id=s.medicine_id WHERE s.active=1""").fetchall()
    for row in rows:
        for day in (now.date() - timedelta(days=1), now.date()):
            if not row["start_date"] <= day.isoformat() <= row["end_date"]:
                continue
            due = f"{day.isoformat()} {row['reminder_time']}"
            due_dt = datetime.strptime(due, FMT)
            created = datetime.strptime(row["created_at"], FMT)
            if due_dt > now or due_dt < created or now - due_dt > timedelta(hours=24):
                continue
            label = f"{row['name']} {row['strength']}".strip()
            cur = conn.execute("""INSERT OR IGNORE INTO reminder_history
                (schedule_id,user_id,medicine_name,due_at) VALUES (?,?,?,?)""",
                (row["id"], row["user_id"], label, due))
            if cur.rowcount:
                new.append(label)
    conn.commit()
    conn.close()
    return new

def start(app):
    def job():
        for name in create_due_reminders(app.config["DATABASE"]):
            if app.config["DESKTOP_ALERTS"]:
                notifier.alert(name, app.config["ALARM_SOUND"])

    sched = BackgroundScheduler(daemon=True, timezone=IST)
    sched.add_job(job, "interval", seconds=15, next_run_time=datetime.now(IST),
                  max_instances=1, coalesce=True)
    sched.start()
    return sched
