"""Напоминания и личные настройки.

Настройки каждого пользователя хранятся на сервере (таблица user_settings), поэтому
тёмная тема и уведомления не теряются при входе с другого устройства.

Telegram подключает сам пользователь: в «Настройках» нажимает «Подключить Telegram»,
открывается бот с одноразовым кодом, бот запоминает его чат. Отключить можно там же.

Кто что получает (если включено в настройках и подключён Telegram):
- ученик — о новом ДЗ и накануне срока сдачи (после 16:00 по Москве), если ДЗ ещё не сделано;
- учитель — о новом сообщении ученика и о развёрнутом ответе на проверку.

Текст сообщений учеников и их ответы в Telegram не отправляются: только «пришло новое
сообщение» и ссылка на сайт. Серверы Telegram за границей, а в тексте может быть личное.

Бот работает тем же токеном, что и уведомления сотрудникам (TELEGRAM_BOT_TOKEN в .env).
Сервер сам забирает сообщения боту (getUpdates) в фоновом потоке, отдельный бот запускать не нужно.
"""

import json
import os
import re
import secrets
import sys
import threading
import time
from datetime import datetime, timedelta

import requests

import accounts
import notify
from accounts import MOSCOW, STUDENT
from db import connect

SITE_URL = (os.getenv("SITE_URL") or notify.PANEL_URL.rsplit("/operator", 1)[0]).rstrip("/")
LINK_TTL = timedelta(minutes=30)       # сколько живёт код подключения
THROTTLE = timedelta(minutes=10)       # не чаще одного уведомления учителю о том же ученике
REMIND_HOUR = 16                       # напоминание о сроке — накануне после 16:00 МСК

DEFAULTS = {
    "theme": "light",
    "remind_deadline": True,   # ученик: напоминать накануне срока
    "remind_new_hw": True,     # ученик: сообщать о новом ДЗ
    "tg_messages": True,       # учитель: новые сообщения учеников
    "tg_submissions": True,    # учитель: развёрнутые ответы на проверку
}
FLAGS = [k for k, v in DEFAULTS.items() if isinstance(v, bool)]

def now():
    return datetime.now(MOSCOW)


# ---------- Настройки ----------

def get_settings(user_row):
    with connect() as conn:
        row = conn.execute("SELECT data, tg_chat_id FROM user_settings WHERE user_id = ?", (user_row["id"],)).fetchone()
    data = {**DEFAULTS, **(json.loads(row["data"]) if row else {})}
    keys = ["theme"] + (["remind_deadline", "remind_new_hw"] if user_row["role"] == STUDENT else ["tg_messages", "tg_submissions"])
    result = {k: data[k] for k in keys}
    result["telegram"] = {"available": bool(notify.TOKEN), "linked": bool(row and row["tg_chat_id"])}
    return result


def save_settings(user_row, incoming):
    """Сохраняет только известные поля нужного вида."""
    with connect() as conn:
        row = conn.execute("SELECT data FROM user_settings WHERE user_id = ?", (user_row["id"],)).fetchone()
        data = json.loads(row["data"]) if row else {}
        if incoming.get("theme") in ("light", "dark"):
            data["theme"] = incoming["theme"]
        for k in FLAGS:
            if isinstance(incoming.get(k), bool):
                data[k] = incoming[k]
        conn.execute("INSERT INTO user_settings (user_id, data) VALUES (?, ?) "
                     "ON CONFLICT(user_id) DO UPDATE SET data = excluded.data",
                     (user_row["id"], json.dumps(data)))
    return get_settings(user_row)


def _flag(conn, user_id, key):
    row = conn.execute("SELECT data, tg_chat_id FROM user_settings WHERE user_id = ?", (user_id,)).fetchone()
    if not row or not row["tg_chat_id"]:
        return None
    return row["tg_chat_id"] if {**DEFAULTS, **json.loads(row["data"])}.get(key) else None


# ---------- Подключение Telegram ----------

_bot_name = os.getenv("TELEGRAM_BOT_USERNAME", "").strip().lstrip("@")


def bot_username():
    global _bot_name
    if not _bot_name and notify.TOKEN:
        try:
            data = requests.get(notify.API.format(token=notify.TOKEN, method="getMe"), timeout=notify.TIMEOUT).json()
            _bot_name = (data.get("result") or {}).get("username", "")
        except (requests.RequestException, ValueError):
            pass
    return _bot_name


def link_start(user_row):
    """Одноразовая ссылка на бота. Код действует 30 минут."""
    if not notify.TOKEN:
        raise accounts.AccountError("Telegram пока не настроен на сервере. Обратитесь к администратору.")
    name = bot_username()
    if not name:
        raise accounts.AccountError("Не удалось связаться с Telegram. Попробуйте позже.")
    code = secrets.token_urlsafe(12)
    with connect() as conn:
        conn.execute("DELETE FROM tg_links WHERE user_id = ? OR created < ?",
                     (user_row["id"], (now() - LINK_TTL).isoformat()))
        conn.execute("INSERT INTO tg_links VALUES (?, ?, ?)", (code, user_row["id"], now().isoformat()))
    return {"url": f"https://t.me/{name}?start={code}", "bot": name}


def unlink(user_row):
    with connect() as conn:
        conn.execute("UPDATE user_settings SET tg_chat_id = NULL WHERE user_id = ?", (user_row["id"],))


def handle_update(update):
    """Сообщение боту. Отвечает на «/start КОД». Возвращает id привязанного пользователя или None."""
    msg = update.get("message") or {}
    chat = msg.get("chat") or {}
    text = (msg.get("text") or "").strip()
    if chat.get("type") != "private":
        return None
    m = re.fullmatch(r"/start ([A-Za-z0-9_-]{8,40})", text)
    chat_id = str(chat.get("id"))
    if not m:
        if text.startswith("/start"):
            _send(chat_id, "Чтобы получать уведомления «Вектора успеха», откройте на сайте «Настройки» → «Подключить Telegram».")
        return None
    with connect() as conn:
        row = conn.execute("SELECT user_id, created FROM tg_links WHERE code = ?", (m.group(1),)).fetchone()
        if not row or datetime.fromisoformat(row["created"]) < now() - LINK_TTL:
            _send(chat_id, "Ссылка устарела. Откройте «Настройки» на сайте и нажмите «Подключить Telegram» ещё раз.")
            return None
        conn.execute("DELETE FROM tg_links WHERE code = ?", (m.group(1),))
        conn.execute("UPDATE user_settings SET tg_chat_id = NULL WHERE tg_chat_id = ?", (chat_id,))  # один чат — один аккаунт
        conn.execute("INSERT INTO user_settings (user_id, tg_chat_id) VALUES (?, ?) "
                     "ON CONFLICT(user_id) DO UPDATE SET tg_chat_id = excluded.tg_chat_id", (row["user_id"], chat_id))
    _send(chat_id, "✅ Готово! Уведомления «Вектора успеха» будут приходить сюда. Настроить их можно на сайте в разделе «Настройки».")
    return row["user_id"]


# ---------- Отправка ----------

def _send(chat_id, text):
    """Отправка в Telegram (в тестах подменяется)."""
    if not notify.TOKEN:
        return
    try:
        requests.post(notify.API.format(token=notify.TOKEN, method="sendMessage"),
                      json={"chat_id": chat_id, "text": text, "disable_web_page_preview": True}, timeout=notify.TIMEOUT)
    except requests.RequestException as e:
        print(f"[reminders] не удалось отправить: {type(e).__name__}", file=sys.stderr)


def _deliver(chat_id, text, background=True):
    if background:
        threading.Thread(target=_send, args=(chat_id, text), daemon=True).start()
    else:
        _send(chat_id, text)


def _once(conn, user_id, kind, every=None):
    """True, если такое уведомление ещё не отправлялось (или прошло `every`). Сразу отмечает отправку."""
    row = conn.execute("SELECT at FROM sent_notes WHERE user_id = ? AND kind = ?", (user_id, kind)).fetchone()
    if row and (every is None or datetime.fromisoformat(row["at"]) > now() - every):
        return False
    conn.execute("INSERT OR REPLACE INTO sent_notes VALUES (?, ?, ?)", (user_id, kind, now().isoformat()))
    return True


def new_homework(cls, title, due, student_id=None, background=True):
    """Ученикам класса (или одному ученику) — о новом ДЗ. Возвращает, скольким ушло."""
    sent = 0
    with connect() as conn:
        if student_id:
            ids = [student_id]
        else:
            ids = [r["id"] for r in conn.execute("SELECT id FROM users WHERE role = ? AND cls = ?", (STUDENT, cls))]
        for uid in ids:
            chat = _flag(conn, uid, "remind_new_hw")
            if chat:
                when = f" Сдать до {datetime.fromisoformat(due).strftime('%d.%m')}." if due else ""
                _deliver(chat, f"📚 Новое домашнее задание: «{title}».{when}\n{SITE_URL}", background)
                sent += 1
    return sent


def student_message(student_row, teacher_id, background=True):
    """Учителю — что ученик написал в чат (без текста, не чаще раза в 10 минут на ученика)."""
    with connect() as conn:
        chat = _flag(conn, teacher_id, "tg_messages")
        if chat and _once(conn, teacher_id, f"msg:{student_row['id']}", THROTTLE):
            _deliver(chat, f"💬 Новое сообщение от ученика: {student_row['surname']} {student_row['name']}, "
                           f"{student_row['cls']}.\nОткрыть чат: {SITE_URL}", background)
            return True
    return False


def submission(student_row, hw_id, background=True):
    """Учителям класса — что пришёл развёрнутый ответ на проверку."""
    sent = 0
    with connect() as conn:
        hw = conn.execute("SELECT title FROM homework WHERE id = ?", (hw_id,)).fetchone()
        hw_title = hw["title"] if hw else "задание"
        teachers = [r["teacher_id"] for r in conn.execute(
            "SELECT teacher_id FROM teacher_classes WHERE cls = ?", (student_row["cls"],))]
        for tid in teachers:
            chat = _flag(conn, tid, "tg_submissions")
            if chat and _once(conn, tid, f"sub:{student_row['id']}", THROTTLE):
                _deliver(chat, f"📝 Ответ на проверку: {student_row['surname']} {student_row['name']}, "
                               f"{student_row['cls']} — «{hw_title}».\nПроверить: {SITE_URL}", background)
                sent += 1
    return sent


def _unfinished(conn, hw, user_id):
    """Сколько заданий ученик ещё не сделал (ответ на проверке считается сделанным)."""
    tasks = json.loads(hw["tasks"])
    done = {r[0] for r in conn.execute("SELECT idx FROM solved WHERE user_id = ? AND hw_id = ?", (user_id, hw["id"]))}
    done |= {r[0] for r in conn.execute("SELECT idx FROM submissions WHERE user_id = ? AND hw_id = ? AND status != 'returned'",
                                         (user_id, hw["id"]))}
    return len(tasks) - len(done & set(range(len(tasks))))


def due_reminders(at=None, background=True):
    """Накануне срока (после 16:00 МСК) — ученикам, у кого ДЗ не сделано. Возвращает, скольким ушло."""
    at = at or now()
    if at.hour < REMIND_HOUR:
        return 0
    tomorrow = (at.date() + timedelta(days=1)).isoformat()
    sent = 0
    with connect() as conn:
        rows = conn.execute("SELECT * FROM homework").fetchall()
        for hw in rows:
            if hw["student_id"]:
                students = [hw["student_id"]]
            else:
                students = [r["id"] for r in conn.execute("SELECT id FROM users WHERE role = ? AND cls = ?", (STUDENT, hw["cls"]))]
            for uid in students:
                due, _ = accounts.personal_due(conn, hw, uid)
                if due != tomorrow:
                    continue
                left = _unfinished(conn, hw, uid)
                if left <= 0 and json.loads(hw["tasks"]):
                    continue
                chat = _flag(conn, uid, "remind_deadline")
                if chat and _once(conn, uid, f"due:{hw['id']}:{due}"):
                    _deliver(chat, f"⏰ Завтра до 23:59 срок сдачи ДЗ «{hw['title']}». Осталось заданий: {left}.\n{SITE_URL}", background)
                    sent += 1
    return sent


def site_reminders(user_row):
    """Для главной ученика: ДЗ со сроком сегодня или завтра, которые ещё не сделаны (если напоминания включены)."""
    if user_row["role"] != STUDENT or not get_settings(user_row)["remind_deadline"]:
        return []
    today = now().date()
    days = {today.isoformat(): "сегодня", (today + timedelta(days=1)).isoformat(): "завтра"}
    result = []
    with connect() as conn:
        rows = conn.execute("SELECT * FROM homework WHERE cls = ? AND (student_id IS NULL OR student_id = ?)",
                            (user_row["cls"], user_row["id"])).fetchall()
        for hw in rows:
            due, _ = accounts.personal_due(conn, hw, user_row["id"])
            if due in days:
                left = _unfinished(conn, hw, user_row["id"])
                if left > 0:
                    result.append({"hw_id": hw["id"], "title": hw["title"], "when": days[due], "left": left})
    return sorted(result, key=lambda r: r["when"] != "сегодня")


# ---------- Фоновый поток: сообщения боту и напоминания о сроках ----------

_started = False


def _offset(conn, value=None):
    if value is None:
        row = conn.execute("SELECT value FROM settings WHERE key = 'tg_offset'").fetchone()
        return int(row["value"]) if row else 0
    conn.execute("INSERT OR REPLACE INTO settings VALUES ('tg_offset', ?)", (str(value),))


def _loop():
    last_due = 0.0
    while True:
        try:
            with connect() as conn:
                offset = _offset(conn)
            data = requests.get(notify.API.format(token=notify.TOKEN, method="getUpdates"),
                                params={"offset": offset, "timeout": 25, "allowed_updates": '["message"]'},
                                timeout=35).json()
            for update in data.get("result", []):
                handle_update(update)
                with connect() as conn:
                    _offset(conn, update["update_id"] + 1)
        except Exception as e:  # сеть, Telegram, база — поток не должен умирать
            print(f"[reminders] {type(e).__name__}", file=sys.stderr)
            time.sleep(10)
        if time.time() - last_due > 600:  # раз в 10 минут проверяем сроки
            last_due = time.time()
            try:
                due_reminders()
            except Exception as e:
                print(f"[reminders] напоминания: {type(e).__name__}", file=sys.stderr)


def safely(fn, *args, **kwargs):
    """Уведомление не должно ломать основное действие (сохранение ДЗ, отправку сообщения)."""
    try:
        return fn(*args, **kwargs)
    except Exception as e:
        print(f"[reminders] {fn.__name__}: {type(e).__name__}", file=sys.stderr)


def start_background():
    """Запускает фоновый поток один раз (если есть токен Telegram)."""
    global _started
    if _started or not notify.TOKEN:
        return False
    _started = True
    threading.Thread(target=_loop, daemon=True, name="reminders").start()
    return True
