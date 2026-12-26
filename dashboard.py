"""Главная страница-сводка: всё важное одним запросом /api/dashboard.

Ученику — ближайшие дедлайны, последние события (баллы и ответы учителей),
место в рейтинге, серия, ошибки на повтор. Учителю — его классы с прогрессом
по последнему ДЗ, новые сообщения учеников и покупки в «Подарочках».
Ничего не меняет в базе (сообщения при этом не отмечаются прочитанными).
"""

from datetime import date

import accounts
import activity
import gifts
import teacher_chat
from accounts import STUDENT
from db import connect


def _days_left(due):
    if not due:
        return None
    return (date.fromisoformat(due) - activity.today()).days


def student(user):
    uid, cls = user["id"], user["cls"]
    ranking = accounts.rating(cls)
    place = next((i + 1 for i, r in enumerate(ranking) if r["id"] == uid), None)

    deadlines = []
    for h in accounts.list_homework(cls, with_answers=False, user_id=uid):
        total = len(h["tasks"])
        if total and h["finished"] and not h["returned"]:
            continue  # завершено — в дедлайнах не нужно
        solved = total - (h["returned"] if h["finished"] else h["left"])  # на сколько заданий ответил
        deadlines.append({"id": h["id"], "title": h["title"], "subject": h["subject"], "due": h["due"], "days_left": _days_left(h["due"]),
                          "solved": solved, "total": total, "returned": h["returned"], "extended": h["extended"]})
    deadlines.sort(key=lambda d: (d["due"] is None, d["due"] or ""))

    events = [{"kind": "points", "delta": e["delta"], "bonus": e["bonus"], "text": e["reason"], "at": e["created"]}
              for e in gifts.history(uid, limit=6)]
    with connect() as conn:
        rows = conn.execute(
            "SELECT m.text, m.created, m.read, m.teacher_id, t.name, t.patronymic FROM messages m JOIN users t ON t.id = m.sender_id "
            "WHERE m.student_id = ? AND m.from_role = 'teacher' ORDER BY m.id DESC LIMIT 3", (uid,)).fetchall()
        favorites = conn.execute("SELECT COUNT(*) FROM favorites WHERE user_id = ?", (uid,)).fetchone()[0]
    for r in rows:
        who = " ".join(x for x in (r["name"], r["patronymic"]) if x)
        events.append({"kind": "message", "text": r["text"][:140], "from": who, "teacher_id": r["teacher_id"],
                       "at": r["created"], "unread": not r["read"]})
    events.sort(key=lambda e: e["at"], reverse=True)

    fresh = accounts.get_user(uid)
    return {
        "role": "student",
        "pts": fresh["pts"], "bonus": fresh["bonus"], "place": place, "class_size": len(ranking), "cls": cls,
        "deadlines": deadlines[:6], "deadlines_total": len(deadlines),
        "left_tasks": sum(d["total"] - d["solved"] for d in deadlines),
        "events": events[:6],
        "review": len(activity.review(user)),
        "motivation": activity.motivation(user),
        "favorites": favorites,
        "unread": teacher_chat.unread_count(user),
        "lesson": _lesson_of_day(user),
    }


def _lesson_of_day(user):
    import lessons
    lesson = lessons.lesson_of_day(user["cls"])
    if lesson:
        lesson["status"] = next((l["status"] for l in lessons.list_for(user) if l["id"] == lesson["id"]), None)
    return lesson


def teacher(user):
    """Учителю: его классы (со счётчиком учеников) и число непрочитанных сообщений."""
    classes = []
    with connect() as conn:
        for cls in accounts.teacher_classes(user["id"]):
            n = conn.execute("SELECT COUNT(*) FROM users WHERE role = ? AND cls = ?", (STUDENT, cls)).fetchone()[0]
            classes.append({"cls": cls, "students": n})
    return {"role": "teacher", "classes": classes, "unread": teacher_chat.unread_count(user),
            "pending": accounts.pending_count(user["id"])}
