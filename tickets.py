"""Обращения, переданные человеку, — для панели сотрудника.

Хранятся в базе SQLite (db.py). Старый файл logs/tickets.json, если он есть,
при первом запуске переносится в базу и переименовывается в tickets.json.migrated.
В отличие от журнала, здесь есть текст вопроса: без него сотрудник не сможет помочь.
Личные данные (телефон, почта и т. п.) в тексте уже скрыты агентом.
"""

import json
import os
from datetime import datetime

from db import connect
from journal import LOG_DIR

OLD_TICKETS_FILE = os.path.join(LOG_DIR, "tickets.json")

NEW, IN_PROGRESS, CLOSED = "новое", "в работе", "закрыто"
STATUSES = [NEW, IN_PROGRESS, CLOSED]


def _migrate_old_file():
    """Однократно переносит обращения из старого tickets.json в базу."""
    if not os.path.exists(OLD_TICKETS_FILE):
        return
    with open(OLD_TICKETS_FILE, encoding="utf-8") as file:
        old = json.load(file)
    with connect() as conn:
        for t in old:
            conn.execute(
                "INSERT OR IGNORE INTO tickets (case_id, created, category, handoff_to, text, status, reply) "
                "VALUES (?, ?, ?, ?, ?, ?, ?)",
                (t["case_id"], t["created"], t.get("category"), t.get("handoff_to"),
                 t.get("text", ""), t.get("status", NEW), t.get("reply")),
            )
    os.replace(OLD_TICKETS_FILE, OLD_TICKETS_FILE + ".migrated")


_migrate_old_file()


def create_ticket(case_id, category, handoff_to, text, author=None):
    """Сохраняет новое обращение со статусом «новое». author — кто написал, если вошёл в аккаунт."""
    with connect() as conn:
        conn.execute(
            "INSERT INTO tickets (case_id, created, category, handoff_to, text, status, author) "
            "VALUES (?, ?, ?, ?, ?, ?, ?)",
            (case_id, datetime.now().isoformat(timespec="seconds"), category,
             handoff_to, text[:1000], NEW, author),
        )


def list_tickets(limit=500):
    """Последние обращения, новые — сверху."""
    with connect() as conn:
        rows = conn.execute("SELECT * FROM tickets ORDER BY created DESC LIMIT ?", (limit,))
        return [dict(row) for row in rows]


def count_by_status():
    """Сколько обращений в каждом статусе (по всей базе, а не только на странице)."""
    with connect() as conn:
        rows = conn.execute("SELECT status, COUNT(*) AS n FROM tickets GROUP BY status")
        counts = {row["status"]: row["n"] for row in rows}
    return {status: counts.get(status, 0) for status in STATUSES}


def set_reply(case_id, reply):
    """Сохраняет ответ сотрудника и закрывает обращение. Возвращает True, если обращение нашлось."""
    reply = reply.strip()[:2000]
    if not reply:
        return False
    with connect() as conn:
        cur = conn.execute("UPDATE tickets SET reply = ?, status = ? WHERE case_id = ?",
                           (reply, CLOSED, case_id))
        return cur.rowcount == 1


def get_replies(case_ids):
    """Ответы сотрудников для указанных обращений: словарь «номер → текст ответа»."""
    if not case_ids:
        return {}
    marks = ",".join("?" * len(case_ids))
    with connect() as conn:
        rows = conn.execute(
            f"SELECT case_id, reply FROM tickets WHERE reply IS NOT NULL AND case_id IN ({marks})",
            list(case_ids),
        )
        return {row["case_id"]: row["reply"] for row in rows}


def set_status(case_id, status):
    """Меняет статус обращения. Возвращает True, если обращение нашлось."""
    if status not in STATUSES:
        return False
    with connect() as conn:
        cur = conn.execute("UPDATE tickets SET status = ? WHERE case_id = ?", (status, case_id))
        return cur.rowcount == 1
