"""Страница для родителей: только просмотр успеваемости своего ребёнка.

Как родитель получает доступ:
1. Ученик в «Профиле» нажимает «Код для родителя» — появляется одноразовый код (действует 7 дней).
2. Родитель регистрируется с ролью «Родитель» и вводит этот код (или добавляет ребёнка позже).
Так ребёнок сам решает, кто видит его успеваемость, и может отвязать родителя в «Профиле».

Что видит родитель: баллы и место в рейтинге, ДЗ со сроками и статусом, процент выполнения
за 30 дней, результаты уроков, историю баллов, учителей класса.
Чего не видит: переписку с учителями, тексты ответов и фото решений, рейтинг других учеников.
Родитель ничего не может изменить на платформе.
"""

import secrets
from datetime import datetime, timedelta

import accounts
from accounts import AccountError, MOSCOW, PARENT, STUDENT
from db import connect

CODE_TTL = timedelta(days=7)
MAX_CHILDREN = 6
_ALPHABET = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"   # без похожих 0/O, 1/I/L


def _now():
    return datetime.now(MOSCOW)


def _norm_code(code):
    return "".join(ch for ch in str(code or "").upper() if ch.isalnum())


def new_code(student_row):
    """Новый код для родителя (старый перестаёт действовать)."""
    raw = "".join(secrets.choice(_ALPHABET) for _ in range(8))
    with connect() as conn:
        conn.execute("DELETE FROM parent_codes WHERE student_id = ?", (student_row["id"],))
        conn.execute("INSERT INTO parent_codes VALUES (?, ?, ?)", (raw, student_row["id"], _now().isoformat()))
    expires = (_now() + CODE_TTL).date().isoformat()
    return {"code": f"{raw[:4]}-{raw[4:]}", "expires": expires}


def _student_by_code(conn, code):
    row = conn.execute("SELECT * FROM parent_codes WHERE code = ?", (_norm_code(code),)).fetchone()
    if row is None or datetime.fromisoformat(row["created"]) < _now() - CODE_TTL:
        raise AccountError("Код не подошёл. Попросите ребёнка открыть «Профиль» → «Код для родителя» и дать новый.")
    return row["student_id"]


def check_code(code):
    with connect() as conn:
        return _student_by_code(conn, code)


def link(parent_id, code):
    """Привязывает ребёнка по коду. Код одноразовый."""
    with connect() as conn:
        student_id = _student_by_code(conn, code)
        count = conn.execute("SELECT COUNT(*) FROM parent_links WHERE parent_id = ?", (parent_id,)).fetchone()[0]
        if count >= MAX_CHILDREN:
            raise AccountError(f"Можно добавить не больше {MAX_CHILDREN} детей.")
        conn.execute("INSERT OR IGNORE INTO parent_links VALUES (?, ?, ?)", (parent_id, student_id, _now().isoformat()))
        conn.execute("DELETE FROM parent_codes WHERE code = ?", (_norm_code(code),))
    return student_id


def parents_of(student_row):
    with connect() as conn:
        rows = conn.execute("SELECT u.id, u.surname, u.name, u.patronymic FROM parent_links l JOIN users u ON u.id = l.parent_id "
                            "WHERE l.student_id = ? ORDER BY l.created", (student_row["id"],)).fetchall()
    return [{"id": r["id"], "name": accounts.full_name(r)} for r in rows]


def unlink(student_row, parent_id):
    with connect() as conn:
        conn.execute("DELETE FROM parent_links WHERE student_id = ? AND parent_id = ?", (student_row["id"], parent_id))


def children(parent_row):
    with connect() as conn:
        rows = conn.execute("SELECT u.id, u.surname, u.name, u.cls FROM parent_links l JOIN users u ON u.id = l.student_id "
                            "WHERE l.parent_id = ? AND u.role = ? ORDER BY u.surname, u.name", (parent_row["id"], STUDENT)).fetchall()
    return [dict(r) for r in rows]


def _child(parent_row, child_id):
    with connect() as conn:
        ok = conn.execute("SELECT 1 FROM parent_links WHERE parent_id = ? AND student_id = ?", (parent_row["id"], child_id)).fetchone()
    child = accounts.get_user(child_id) if ok else None
    if child is None or child["role"] != STUDENT:
        raise AccountError("Ребёнок не найден среди ваших.")
    return child


def summary(parent_row, child_id):
    """Всё, что родитель видит о ребёнке. Только чтение."""
    import gifts
    import gradebook
    import lessons
    child = _child(parent_row, child_id)
    cid, cls = child["id"], child["cls"]
    ranking = accounts.rating(cls)
    place = next((i + 1 for i, r in enumerate(ranking) if r["id"] == cid), None)
    today = _now().date()

    with connect() as conn:
        pts = {}
        for r in conn.execute("SELECT hw_id, idx, pts, max_pts FROM solved WHERE user_id = ?", (cid,)):
            pts.setdefault(r["hw_id"], []).append((r["pts"], r["max_pts"]))
        pending = {}
        for r in conn.execute("SELECT hw_id FROM submissions WHERE user_id = ? AND status = 'pending'", (cid,)):
            pending[r["hw_id"]] = pending.get(r["hw_id"], 0) + 1
        teachers = conn.execute("SELECT u.surname, u.name, u.patronymic, u.subjects FROM teacher_classes tc JOIN users u ON u.id = tc.teacher_id "
                                "WHERE tc.cls = ?", (cls,)).fetchall()

    homework = []
    for h in accounts.list_homework(cls, with_answers=False, user_id=cid)[:30]:
        total = len(h["tasks"])
        done = sum(1 for t in h["tasks"] if t["solved"])
        late = h["late"] or any(m is None and p < 10 for p, m in pts.get(h["id"], []))
        overdue = bool(h["due"]) and datetime.fromisoformat(h["due"]).date() < today
        if total and done == total:
            status = "done_late" if late else "done"
        elif h["finished"]:
            status = "progress" if h["pending"] or h["returned"] else "done_late" if late else "done"
        elif overdue and total:
            status = "missed"
        elif done or h["left"] < total:
            status = "progress"
        else:
            status = "todo" if total else "read"
        homework.append({"title": h["title"], "subject": h["subject"], "grade": h.get("grade"), "due": h["due"], "extended": h["extended"], "total": total, "done": done, "score": h["score"], "max": h["max"], "finished": h["finished"],
                         "pending": pending.get(h["id"], 0), "status": status, "personal": h["personal"]})

    month = gradebook.for_student(child, (today - timedelta(days=30)).isoformat(), today.isoformat())
    lesson_items = []
    for l in lessons.list_for(child)[:10]:
        st = l.get("status") or {}
        lesson_items.append({"title": l["title"], "day": l["day"], "subject": l.get("subject", ""), "grade": l.get("grade"), "answered": st.get("answered", 0), "total": st.get("total", 0),
                             "score": st.get("score", 0), "points": st.get("points", 0), "max": st.get("max", 0), "pending": st.get("pending", 0), "graded": st.get("graded", st.get("total", 0)), "done": st.get("done", False)})
    history = [{"delta": e["delta"], "bonus": e["bonus"], "reason": e["reason"], "at": e["created"]} for e in gifts.history(cid, limit=15)]
    return {
        "child": {"id": cid, "surname": child["surname"], "name": child["name"], "cls": cls},
        "pts": child["pts"], "bonus": child["bonus"], "place": place, "class_size": len(ranking),
        "month_pct": month["total_pct"], "month_grade": month["avg_grade"], "month_items": month["items"],
        "homework": homework, "lessons": lesson_items, "history": history,
        "teachers": [accounts.full_name(t) + (" — " + ", ".join(accounts.subjects_of(t)) if accounts.subjects_of(t) else "")
                     for t in teachers],
    }
