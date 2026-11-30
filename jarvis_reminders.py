"""Persistent local reminders for the Windows JARVIS deployment."""
from contextlib import closing
import asyncio
import logging
import json
from datetime import datetime, timedelta
from pathlib import Path
import re
import sqlite3
from threading import Lock


DB = Path(__file__).resolve().with_name("reminders.sqlite3")
SCHEMA_LOCK = Lock()
RULE = re.compile(
    r"(每天|今天|今晚|明天|后天|\d{4}-\d{2}-\d{2})?\s*(上午|下午|晚上|早上)?\s*"
    r"(十[0０]|[零〇一二两三四五六七八九十\d]{1,3})"
    r"(?:[:：](\d{2})|点(?:(\d{1,2})分|(半))?)\s*[,，]?\s*(?:提醒我|帮我安排|安排|我需要|我要|我得|要)\s*(.+)"
)
TIME_FIRST = r"((?:每天|今天|今晚|明天|后天)?\s*(?:上午|下午|晚上|早上)?\s*[一二两三四五六七八九十零〇\d]+(?:[:：]\d{2}|点(?:半|[一二两三四五六七八九十零〇\d]+分)?))"
TASK_FIRST = re.compile(r"(?:我需要|我要|我得|帮我安排)?\s*(.+?)[，,]\s*" + TIME_FIRST + r"\s*提醒我")
RELATIVE = re.compile(r"([一二两三四五六七八九十零〇\d]{1,3})\s*(分钟|小时)后\s*提醒我\s*(.+)")


def parse_hour(value):
    if value in ("十0", "十０"):
        return 10
    digits = dict(zip("零〇一二两三四五六七八九", (0, 0, 1, 2, 2, 3, 4, 5, 6, 7, 8, 9)))
    if "十" in value:
        tens, units = value.split("十", 1)
        return 10 * digits[tens or "一"] + digits[units or "零"]
    if value in digits:
        return digits[value]
    return int(value)


def connect():
    db = sqlite3.connect(DB)
    db.execute("""CREATE TABLE IF NOT EXISTS reminders (
        id INTEGER PRIMARY KEY, due TEXT NOT NULL, title TEXT NOT NULL,
        daily INTEGER NOT NULL
    )""")
    with SCHEMA_LOCK:
        columns = {row[1] for row in db.execute("PRAGMA table_info(reminders)")}
        for name in ("completed", "announced"):
            if name not in columns:
                db.execute(f"ALTER TABLE reminders ADD COLUMN {name} INTEGER NOT NULL DEFAULT 0")
    return db


def handle_request(text, now=None, clarify=True):
    text = text.strip().rstrip("。！？!?").removeprefix("请").strip()
    text = re.sub(r"^(?:(?:好吧|好的|好|嗯|呃|那就|那)\s*[,，、。]\s*)+", "", text)
    if text.startswith("帮我") and not text.startswith("帮我安排"):
        text = text.removeprefix("帮我").strip()
    now = now or datetime.now()
    if text in ("查看提醒", "查看我的提醒"):
        with closing(connect()) as db:
            rows = db.execute("SELECT id,due,title,daily FROM reminders WHERE due<>'' AND completed=0 AND announced=0 ORDER BY due").fetchall()
        return "\n".join(f"{i} · {due} · {title}" + ("（每天）" if daily else "")
                         for i, due, title, daily in rows) or "目前没有待提醒的事项。"
    cancel = re.fullmatch(r"取消提醒\s*(\d{1,15})", text)
    if cancel:
        with closing(connect()) as db, db:
            changed = db.execute("UPDATE reminders SET due='',daily=0 WHERE id=? AND due<>'' AND completed=0", (int(cancel[1]),)).rowcount
        return "已取消提醒。" if changed else "没有找到这条提醒。"
    relative = RELATIVE.fullmatch(text)
    if relative:
        amount, unit, title = relative.groups()
        try:
            minutes = parse_hour(amount) * (60 if unit == "小时" else 1)
            if not 1 <= minutes <= 525600:
                raise ValueError
        except (KeyError, ValueError):
            return "请输入有效的等待时间。"
        due = now + timedelta(minutes=minutes)
        return save_reminder(due, title, False)
    reversed_request = TASK_FIRST.fullmatch(text)
    if reversed_request:
        title, when = reversed_request.groups()
        text = f"{when}提醒我{title}"
    match = RULE.fullmatch(text)
    if not match:
        if clarify and "提醒我" in text and (text.startswith("提醒我") or re.search(r"点|[:：]|每天", text)):
            return "请补充具体时间，例如「明天 20:00 提醒我交报告」或「每天 08:30 提醒我吃药」。"
        return None
    day, period, hour, minute, chinese_minute, half, title = match.groups()
    title = title.strip().rstrip("。！？!?")
    if not title:
        return "你想让我提醒你做什么？"
    try:
        hour = parse_hour(hour)
        if period in ("下午", "晚上") or day == "今晚":
            if hour < 12:
                hour += 12
        if day and day[0].isdigit():
            date = datetime.strptime(day, "%Y-%m-%d").date()
        else:
            date = (now + timedelta(days={"明天": 1, "后天": 2}.get(day, 0))).date()
        due = datetime.combine(date, datetime.min.time()).replace(
            hour=hour, minute=int(minute or chinese_minute or (30 if half else 0))
        )
    except (KeyError, ValueError):
        return "时间无效。请用 24 小时制，例如「明天 20:00 提醒我交报告」。"
    if not day and not period and 1 <= hour <= 12:
        return f"你指的是上午还是晚上 {hour} 点？请说完整时间，例如「今晚 {hour} 点提醒我{title}」。"
    if due <= now:
        if day and day != "每天":
            return "这个时间已经过去，请给我一个未来时间。"
        due += timedelta(days=1)
    return save_reminder(due, title, day == "每天")


def save_reminder(due, title, daily):
    timestamp = due.isoformat(sep=" ", timespec="seconds" if due.second else "minutes")
    with closing(connect()) as db, db:
        existing = db.execute("SELECT id FROM reminders WHERE completed=0 AND due='' AND title=? ORDER BY id LIMIT 1",
                              (title.strip(),)).fetchone()
        if existing:
            reminder_id = existing[0]
            db.execute("UPDATE reminders SET due=?,daily=?,announced=0 WHERE id=?",
                       (timestamp, daily, reminder_id))
        else:
            reminder_id = db.execute("INSERT INTO reminders(due,title,daily) VALUES(?,?,?)",
                                     (timestamp, title.strip(), daily)).lastrowid
    return f"已安排日程并设置语音提醒 {reminder_id}：{timestamp}，{title.strip()}。" + ("之后每天同一时间提醒。" if daily else "")


async def extract_tasks(text, agent, now=None):
    """Interpret free-form input using the configured model, then validate locally."""
    model = getattr(agent, "_llm", None)
    if model is None or not text.strip():
        return None
    now = now or datetime.now()
    system = (
        f"现在的本地时间是 {now.isoformat(sep=' ', timespec='seconds')}，星期{now.isoweekday()}。"
        '从当前用户原话提取实际要做的事项。只返回 JSON：'
        '{"tasks":[{"title":"简短任务","due":"YYYY-MM-DD HH:MM:SS 或空字符串","daily":false}]}。'
        '具体未来计划、约定、待办或明确请求，即使没有说提醒我，也可提取。'
        '闲聊、举例、假设、助手能力问题、否定、转述、取消、改期和已完成事项返回空列表。'
        '理解相对时间和星期，只在时间明确时换算。只有日期或时间有歧义则留空，不猜时间。'
        '只支持每日重复；其他重复规则不要擅自设成每天。最多五项。'
    )

    async def collect():
        stream = model.chat_completion([{"role": "user", "content": text}], system)
        return "".join([chunk async for chunk in stream if isinstance(chunk, str)])

    try:
        raw = (await asyncio.wait_for(collect(), timeout=25)).strip()
        if raw.startswith("```") and raw.endswith("```"):
            raw = raw.partition("\n")[2][:-3].strip()
        tasks = json.loads(raw).get("tasks")
    except (TimeoutError, asyncio.TimeoutError, ValueError, AttributeError, TypeError):
        return None
    except Exception:
        logging.exception("JARVIS task extraction failed")
        return None
    if not isinstance(tasks, list):
        return None
    replies = []
    seen = set()
    for task in tasks[:5]:
        if not isinstance(task, dict) or not isinstance(task.get("title"), str):
            continue
        title = task["title"].strip()[:200]
        if not title or title in seen:
            continue
        seen.add(title)
        try:
            value = task.get("due", "")
            due = datetime.fromisoformat(value) if isinstance(value, str) and re.fullmatch(r"\d{4}-\d{2}-\d{2}[ T]\d{2}:\d{2}(?::\d{2})?", value) else None
            if due and due <= now:
                due = None
        except (TypeError, ValueError):
            due = None
        if due:
            replies.append(save_reminder(due, title, task.get("daily") is True))
        else:
            with closing(connect()) as db, db:
                db.execute("INSERT INTO reminders(due,title,daily) SELECT '',?,0 WHERE NOT EXISTS (SELECT 1 FROM reminders WHERE title=? AND completed=0 AND due='')", (title, title))
            replies.append(f"已把「{title}」加入待安排。告诉我具体时间后，我可以设置语音提醒。")
    return "\n".join(replies) or None


def next_due(now):
    with closing(connect()) as db:
        return db.execute(
            "SELECT id,due,title,daily FROM reminders WHERE due<>'' AND due<=? AND completed=0 AND announced=0 ORDER BY due,id LIMIT 1",
            (now.isoformat(sep=" ", timespec="seconds"),),
        ).fetchone()


def mark_delivered(row, now):
    reminder_id, due, _, daily = row
    with closing(connect()) as db, db:
        if daily:
            following = datetime.combine(now.date(), datetime.fromisoformat(due).time())
            if following <= now:
                following += timedelta(days=1)
            db.execute("UPDATE reminders SET due=? WHERE id=? AND due=?",
                       (following.isoformat(sep=" ", timespec="minutes"), reminder_id, due))
        else:
            db.execute("UPDATE reminders SET announced=1 WHERE id=? AND due=?", (reminder_id, due))


async def deliver_due(send_audio, lock, is_busy):
    while True:
        await asyncio.sleep(2)
        if is_busy():
            continue
        try:
            async with lock:
                row = next_due(datetime.now())
                if row and not is_busy() and await send_audio(row):
                    mark_delivered(row, datetime.now())
        except Exception:
            logging.exception("JARVIS voice reminder delivery failed")
            await asyncio.sleep(15)
