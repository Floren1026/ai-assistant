"""Persistent local reminders for the Windows JARVIS deployment."""
from contextlib import closing
import ctypes
from datetime import datetime, timedelta
from pathlib import Path
import re
import sqlite3
import threading

DB = Path(__file__).resolve().with_name("reminders.sqlite3")
RULE = re.compile(
    r"(每天|今天|今晚|明天|\d{4}-\d{2}-\d{2})\s*(上午|下午|晚上)?\s*"
    r"(\d{1,2})(?::(\d{2})|点(?:(\d{1,2})分|(半))?)\s*提醒我\s*(.+)"
)


def connect():
    db = sqlite3.connect(DB)
    db.execute("""CREATE TABLE IF NOT EXISTS reminders (
        id INTEGER PRIMARY KEY, due TEXT NOT NULL, title TEXT NOT NULL,
        daily INTEGER NOT NULL
    )""")
    return db


def handle_request(text, now=None):
    text = text.strip().removeprefix("请").removeprefix("帮我").strip()
    if text in ("查看提醒", "查看我的提醒"):
        with closing(connect()) as db:
            rows = db.execute("SELECT id,due,title,daily FROM reminders ORDER BY due").fetchall()
        return "\n".join(f"{i} · {due} · {title}" + ("（每天）" if daily else "")
                         for i, due, title, daily in rows) or "目前没有待提醒的事项。"
    cancel = re.fullmatch(r"取消提醒\s*(\d{1,15})", text)
    if cancel:
        with closing(connect()) as db, db:
            changed = db.execute("DELETE FROM reminders WHERE id=?", (int(cancel[1]),)).rowcount
        return "已取消提醒。" if changed else "没有找到这条提醒。"
    match = RULE.fullmatch(text)
    if not match:
        if text.startswith(("提醒我", "每天提醒我")):
            return "请补充具体时间，例如「明天 20:00 提醒我交报告」或「每天 08:30 提醒我吃药」。"
        return None
    day, period, hour, minute, chinese_minute, half, title = match.groups()
    now = now or datetime.now()
    try:
        hour = int(hour)
        if period in ("下午", "晚上") or day == "今晚":
            if hour < 12:
                hour += 12
        date = (now + timedelta(days=day == "明天")).date() if not day[0].isdigit() else datetime.strptime(day, "%Y-%m-%d").date()
        due = datetime.combine(date, datetime.min.time()).replace(
            hour=hour, minute=int(minute or chinese_minute or (30 if half else 0))
        )
    except ValueError:
        return "时间无效。请用 24 小时制，例如「明天 20:00 提醒我交报告」。"
    if due <= now:
        if day != "每天":
            return "这个时间已经过去，请给我一个未来时间。"
        due += timedelta(days=1)
    timestamp = due.isoformat(sep=" ", timespec="minutes")
    with closing(connect()) as db, db:
        reminder_id = db.execute("INSERT INTO reminders(due,title,daily) VALUES(?,?,?)",
                                 (timestamp, title.strip(), day == "每天")).lastrowid
    return f"已设置提醒 {reminder_id}：{timestamp}，{title.strip()}。" + ("之后每天同一时间提醒。" if day == "每天" else "")


def notify_due(now):
    with closing(connect()) as db:
        rows = db.execute("SELECT id,due,title,daily FROM reminders WHERE due<=? ORDER BY due",
                          (now.isoformat(sep=" ", timespec="minutes"),)).fetchall()
    for reminder_id, due, title, daily in rows:
        # A blocking dialog lives on the scheduler thread, leaving the server responsive.
        if not ctypes.windll.user32.MessageBoxW(None, title, "JARVIS 提醒", 0x41040):
            continue
        with closing(connect()) as db, db:
            if daily:
                next_due = datetime.combine(datetime.now().date(), datetime.fromisoformat(due).time())
                if next_due <= datetime.now():
                    next_due += timedelta(days=1)
                db.execute("UPDATE reminders SET due=? WHERE id=?",
                           (next_due.isoformat(sep=" ", timespec="minutes"), reminder_id))
            else:
                db.execute("DELETE FROM reminders WHERE id=?", (reminder_id,))


def start_scheduler():
    def run():
        from time import sleep
        while True:
            try:
                notify_due(datetime.now())
            except (OSError, sqlite3.Error):
                import logging
                logging.exception("JARVIS reminder delivery failed")
            sleep(2)

    threading.Thread(target=run, daemon=True, name="jarvis-reminders").start()
