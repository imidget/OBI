"""«Чат с преподавателем»: отдельная переписка ученика с каждым учителем его класса.

Переписка — это пара (ученик, учитель). Ученик сначала выбирает учителя, учитель —
класс, а затем ученика. Другой учитель чужую переписку не видит.
Сообщения от бота-помощника и уведомления о покупках получают все учителя класса:
каждому кладётся копия в его переписку с учеником.
Сообщения хранятся в базе SQLite (db.py), таблица messages.
"""

from datetime import datetime

import accounts
from accounts import AccountError, STUDENT, TEACHER
from db import connect

MAX_LENGTH = 2000


def _teacher_name(row):
    """Ученику учитель показывается как в школе: «Мария Петровна»."""
    return " ".join(x for x in (row["name"], row["patronymic"]) if x) or "Учитель"


def _check_pair(student_id, teacher_id):
    """Ученик и учитель существуют, и учитель ведёт класс ученика."""
    student = accounts.get_user(student_id)
    teacher = accounts.get_user(teacher_id)
    if student is None or student["role"] != STUDENT or teacher is None or teacher["role"] != TEACHER:
        raise AccountError("Переписка не найдена.")
    if not accounts.teaches(teacher_id, student["cls"]):
        raise AccountError("Этот учитель не ведёт ваш класс." if student else "Этот ученик не из ваших классов.")
    return student, teacher


def _insert(conn, student_id, teacher_id, sender_id, role, text):
    conn.execute(
        "INSERT INTO messages (student_id, teacher_id, sender_id, from_role, text, created) VALUES (?, ?, ?, ?, ?, ?)",
        (student_id, teacher_id, sender_id, role, text, datetime.now().isoformat(timespec="seconds")))


def _clean(text):
    text = (text or "").strip()
    if not text:
        raise AccountError("Напишите сообщение.")
    if len(text) > MAX_LENGTH:
        raise AccountError(f"Сообщение слишком длинное: не больше {MAX_LENGTH} символов.")
    return text


def send(sender_row, text, other_id):
    """Ученик пишет учителю other_id, учитель — ученику other_id."""
    text = _clean(text)
    if sender_row["role"] == STUDENT:
        student_id, teacher_id = sender_row["id"], other_id
        try:
            _check_pair(student_id, teacher_id)
        except AccountError:
            raise AccountError("Этот учитель не ведёт ваш класс.")
    else:
        student_id, teacher_id = other_id, sender_row["id"]
        try:
            _check_pair(student_id, teacher_id)
        except AccountError:
            raise AccountError("Этот ученик не из ваших классов.")
    with connect() as conn:
        _insert(conn, student_id, teacher_id, sender_row["id"], sender_row["role"], text)


def send_to_class_teachers(student_row, text):
    """Сообщение от имени ученика всем учителям его класса (бот-помощник, покупки).
    Возвращает, скольким учителям ушло."""
    text = _clean(text)
    with connect() as conn:
        teachers = [r["teacher_id"] for r in conn.execute(
            "SELECT teacher_id FROM teacher_classes WHERE cls = ?", (student_row["cls"],))]
        for tid in teachers:
            _insert(conn, student_row["id"], tid, student_row["id"], STUDENT, text)
    return len(teachers)


def thread(viewer_row, other_id, after_id=0):
    """Переписка ученика с учителем. Входящие сразу отмечаются прочитанными."""
    if viewer_row["role"] == STUDENT:
        student_id, teacher_id = viewer_row["id"], other_id
    else:
        student_id, teacher_id = other_id, viewer_row["id"]
    try:
        _check_pair(student_id, teacher_id)
    except AccountError:
        raise AccountError("Этот учитель не ведёт ваш класс." if viewer_row["role"] == STUDENT
                           else "Этот ученик не из ваших классов.")
    with connect() as conn:
        rows = conn.execute(
            "SELECT m.*, t.name, t.patronymic FROM messages m JOIN users t ON t.id = m.teacher_id "
            "WHERE m.student_id = ? AND m.teacher_id = ? AND m.id > ? ORDER BY m.created, m.id LIMIT 500",
            (student_id, teacher_id, after_id)).fetchall()
        conn.execute("UPDATE messages SET read = 1 WHERE student_id = ? AND teacher_id = ? "
                     "AND from_role != ? AND read = 0", (student_id, teacher_id, viewer_row["role"]))
    return [{"id": r["id"], "text": r["text"], "created": r["created"],
             "mine": r["from_role"] == viewer_row["role"],
             "from": _teacher_name(r) if r["from_role"] == TEACHER else None} for r in rows]


def unread_count(viewer_row):
    """Всего непрочитанных: у ученика — от учителей, у учителя — от учеников его классов."""
    with connect() as conn:
        if viewer_row["role"] == STUDENT:
            row = conn.execute("SELECT COUNT(*) FROM messages WHERE student_id = ? AND from_role = ? AND read = 0",
                               (viewer_row["id"], TEACHER)).fetchone()
        else:
            row = conn.execute(
                "SELECT COUNT(*) FROM messages m JOIN users u ON u.id = m.student_id "
                "JOIN teacher_classes tc ON tc.cls = u.cls AND tc.teacher_id = m.teacher_id "
                "WHERE m.teacher_id = ? AND m.from_role = ? AND m.read = 0", (viewer_row["id"], STUDENT)).fetchone()
    return row[0]


def _last(conn, student_id, teacher_id):
    return conn.execute("SELECT text, created, from_role FROM messages WHERE student_id = ? AND teacher_id = ? "
                        "ORDER BY created DESC, id DESC LIMIT 1", (student_id, teacher_id)).fetchone()


def my_teachers(student_row):
    """Ученику: учителя его класса с непрочитанными и последним сообщением."""
    result = []
    with connect() as conn:
        rows = conn.execute(
            "SELECT u.* FROM teacher_classes tc JOIN users u ON u.id = tc.teacher_id WHERE tc.cls = ?",
            (student_row["cls"],)).fetchall()
        for t in rows:
            unread = conn.execute("SELECT COUNT(*) FROM messages WHERE student_id = ? AND teacher_id = ? "
                                  "AND from_role = ? AND read = 0", (student_row["id"], t["id"], TEACHER)).fetchone()[0]
            last = _last(conn, student_row["id"], t["id"])
            result.append({"id": t["id"], "name": _teacher_name(t), "full_name": accounts.full_name(t),
                           "subjects": accounts.subjects_of(t),
                           "unread": unread,
                           "last_text": last["text"][:80] if last else "", "last_time": last["created"] if last else "",
                           "last_mine": bool(last) and last["from_role"] == STUDENT})
    result.sort(key=lambda t: (t["unread"] == 0, t["last_time"] == "", t["name"]))
    return result


def class_unread(teacher_id):
    """Учителю: непрочитанные по каждому его классу — для выбора класса в чате."""
    with connect() as conn:
        rows = conn.execute(
            "SELECT u.cls, COUNT(*) AS n FROM messages m JOIN users u ON u.id = m.student_id "
            "WHERE m.teacher_id = ? AND m.from_role = ? AND m.read = 0 GROUP BY u.cls", (teacher_id, STUDENT)).fetchall()
    counts = {r["cls"]: r["n"] for r in rows}
    return [{"cls": c, "unread": counts.get(c, 0)} for c in accounts.teacher_classes(teacher_id)]


def class_students(teacher_id, cls):
    """Учителю: ученики класса с непрочитанными и последним сообщением (вверху — с новыми)."""
    if not accounts.teaches(teacher_id, cls):
        raise AccountError("Этот класс не закреплён за вами.")
    cls = accounts.normalize_class(cls)
    result = []
    with connect() as conn:
        students = conn.execute("SELECT id, surname, name FROM users WHERE role = ? AND cls = ?", (STUDENT, cls)).fetchall()
        for s in students:
            unread = conn.execute("SELECT COUNT(*) FROM messages WHERE student_id = ? AND teacher_id = ? "
                                  "AND from_role = ? AND read = 0", (s["id"], teacher_id, STUDENT)).fetchone()[0]
            last = _last(conn, s["id"], teacher_id)
            result.append({"student_id": s["id"], "student": f"{s['surname']} {s['name']}", "cls": cls,
                           "unread": unread,
                           "last_text": last["text"][:80] if last else "", "last_time": last["created"] if last else "",
                           "last_from_student": bool(last) and last["from_role"] == STUDENT})
    # Сверху — с непрочитанными, потом с перепиской (свежие выше), потом остальные по алфавиту.
    # Сортируем трижды: каждая следующая сортировка сохраняет порядок предыдущей среди равных.
    result.sort(key=lambda t: t["student"].lower())
    result.sort(key=lambda t: t["last_time"], reverse=True)
    result.sort(key=lambda t: t["unread"] == 0)
    return result
