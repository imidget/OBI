"""«Чат с преподавателем»: переписка ученика с учителями.

У каждого ученика одна переписка. Её видят учителя его класса (те, кто добавил
этот класс себе на главной), ответить может любой из них — ученик видит, кто
именно ответил. Сообщения хранятся в базе SQLite (db.py).
"""

from datetime import datetime

import accounts
from accounts import AccountError, STUDENT, TEACHER
from db import connect

MAX_LENGTH = 2000


def _row_to_message(row, viewer_role):
    teacher_name = None
    if row["from_role"] == TEACHER:
        # Ученику — «Мария Петровна», как в школе
        teacher_name = " ".join(x for x in (row["t_name"], row["t_patronymic"]) if x) or "Учитель"
    return {
        "id": row["id"],
        "text": row["text"],
        "created": row["created"],
        "mine": row["from_role"] == viewer_role,
        "from": teacher_name,
    }


def send(sender_row, text, student_id=None):
    """Ученик пишет в свою переписку; учитель — в переписку ученика student_id."""
    text = (text or "").strip()
    if not text:
        raise AccountError("Напишите сообщение.")
    if len(text) > MAX_LENGTH:
        raise AccountError(f"Сообщение слишком длинное: не больше {MAX_LENGTH} символов.")
    if sender_row["role"] == STUDENT:
        student_id = sender_row["id"]
    elif not accounts.teaches_student(sender_row["id"], student_id):
        raise AccountError("Этот ученик не из ваших классов.")
    with connect() as conn:
        conn.execute(
            "INSERT INTO messages (student_id, sender_id, from_role, text, created) VALUES (?, ?, ?, ?, ?)",
            (student_id, sender_row["id"], sender_row["role"], text,
             datetime.now().isoformat(timespec="seconds")))


def thread(viewer_row, student_id=None, after_id=0):
    """Сообщения переписки. Входящие сразу отмечаются прочитанными."""
    if viewer_row["role"] == STUDENT:
        student_id = viewer_row["id"]
    elif not accounts.teaches_student(viewer_row["id"], student_id):
        raise AccountError("Этот ученик не из ваших классов.")
    with connect() as conn:
        rows = conn.execute(
            "SELECT m.*, t.name AS t_name, t.patronymic AS t_patronymic FROM messages m "
            "LEFT JOIN users t ON t.id = m.sender_id "
            "WHERE m.student_id = ? AND m.id > ? ORDER BY m.id LIMIT 500",
            (student_id, after_id)).fetchall()
        # Прочитали всё, что написала другая сторона
        conn.execute("UPDATE messages SET read = 1 WHERE student_id = ? AND from_role != ? AND read = 0",
                     (student_id, viewer_row["role"]))
    return [_row_to_message(r, viewer_row["role"]) for r in rows]


def unread_count(viewer_row):
    """Сколько непрочитанных: у ученика — ответов учителей, у учителя — сообщений учеников его классов."""
    with connect() as conn:
        if viewer_row["role"] == STUDENT:
            row = conn.execute("SELECT COUNT(*) FROM messages WHERE student_id = ? AND from_role = ? AND read = 0",
                               (viewer_row["id"], TEACHER)).fetchone()
        else:
            row = conn.execute(
                "SELECT COUNT(*) FROM messages m JOIN users u ON u.id = m.student_id "
                "JOIN teacher_classes tc ON tc.cls = u.cls AND tc.teacher_id = ? "
                "WHERE m.from_role = ? AND m.read = 0", (viewer_row["id"], STUDENT)).fetchone()
    return row[0]


def threads(teacher_id):
    """Для учителя: переписки учеников его классов, сверху — с непрочитанными и самые свежие."""
    with connect() as conn:
        rows = conn.execute(
            "SELECT u.id, u.surname, u.name, u.cls, "
            "  MAX(m.id) AS last_id, "
            "  SUM(CASE WHEN m.from_role = 'student' AND m.read = 0 THEN 1 ELSE 0 END) AS unread "
            "FROM messages m JOIN users u ON u.id = m.student_id "
            "JOIN teacher_classes tc ON tc.cls = u.cls AND tc.teacher_id = ? "
            "GROUP BY u.id", (teacher_id,)).fetchall()
        result = []
        for r in rows:
            last = conn.execute("SELECT text, created, from_role FROM messages WHERE id = ?", (r["last_id"],)).fetchone()
            result.append({
                "student_id": r["id"], "student": f"{r['surname']} {r['name']}", "cls": r["cls"],
                "unread": r["unread"], "last_text": last["text"][:80], "last_time": last["created"],
                "last_from_student": last["from_role"] == STUDENT, "_order": r["last_id"],
            })
    result.sort(key=lambda t: (t["unread"] == 0, -t["_order"]))
    for t in result:
        del t["_order"]
    return result
