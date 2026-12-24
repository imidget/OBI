"""Новый учебный год: перевод всех классов в следующий одной кнопкой в админке.

Что происходит при переводе:
- ученики переходят в следующий класс: 9А → 10А (вход — с новым классом);
- 11-е классы — выпускники: их аккаунты отключаются (вход закрыт), данные остаются, пока
  администратор их не удалит кнопкой «Удалить аккаунты выпускников»;
- учителя «переходят» вместе со своими классами: у учителя 9А теперь 10А;
- домашние задания и уроки прошлого года уходят в архив: у них класс становится «9А·2025/26»,
  поэтому новые 9-классники их не видят, а в журнале и «Проверке» они больше не показываются;
- темы «Теории» остаются за номером класса: программу 9А получит следующий 9А;
- коды классов сбрасываются: учителя увидят в «Учениках» новые;
- баллы, оценки, переписка и связи с родителями сохраняются (они привязаны к ученику, а не к классу).
Перед переводом автоматически делается резервная копия (backup.py).
"""

import re
from datetime import datetime

import accounts
from accounts import AccountError, MOSCOW, STUDENT
from db import connect

ALUMNI = "alumni"          # роль выпускника: войти нельзя, данные сохранены
MAX_GRADE = 11
CLASS = re.compile(r"^(\d{1,2})([А-ЯЁ])$")


def year_label(now=None):
    """Учебный год, который заканчивается: в июне 2027 — «2026/27»."""
    now = now or datetime.now(MOSCOW)
    start = now.year if now.month >= 9 else now.year - 1
    return f"{start}/{(start + 1) % 100:02d}"


def _next(cls):
    m = CLASS.match(cls or "")
    if not m:
        return False  # не похоже на класс (например, уже архив) — не трогаем
    num = int(m.group(1))
    return None if num >= MAX_GRADE else f"{num + 1}{m.group(2)}"


def plan():
    """Что будет при переводе: [{from, to (None — выпуск), students, homework, lessons, teachers}]."""
    with connect() as conn:
        classes = {r[0] for r in conn.execute("SELECT DISTINCT cls FROM users WHERE role = ? AND cls IS NOT NULL", (STUDENT,))}
        classes |= {r[0] for r in conn.execute("SELECT DISTINCT cls FROM teacher_classes")}
        classes |= {r[0] for r in conn.execute("SELECT DISTINCT cls FROM homework")}
        classes |= {r[0] for r in conn.execute("SELECT DISTINCT cls FROM lessons")}
        result = []
        for cls in classes:
            to = _next(cls)
            if to is False:
                continue
            count = lambda sql: conn.execute(sql, (cls,)).fetchone()[0]  # noqa: E731
            result.append({"from": cls, "to": to,
                           "students": conn.execute("SELECT COUNT(*) FROM users WHERE role = ? AND cls = ?", (STUDENT, cls)).fetchone()[0],
                           "homework": count("SELECT COUNT(*) FROM homework WHERE cls = ?"),
                           "lessons": count("SELECT COUNT(*) FROM lessons WHERE cls = ?"),
                           "teachers": count("SELECT COUNT(*) FROM teacher_classes WHERE cls = ?")})
    key = lambda p: (-int(CLASS.match(p["from"]).group(1)), p["from"])  # noqa: E731
    return sorted(result, key=key)


def run(label=None):
    """Переводит все классы. Возвращает сводку. Всё в одной транзакции: или всё, или ничего."""
    label = label or year_label()
    steps = plan()
    summary = {"moved": 0, "graduated": 0, "archived_homework": 0, "archived_lessons": 0, "label": label, "classes": []}
    with connect() as conn:
        conn.execute("BEGIN IMMEDIATE")
        try:
            # 1. Архив: ДЗ и уроки прошлого года получают метку года и больше не видны новым классам
            for p in steps:
                arch = f"{p['from']}·{label}"
                summary["archived_homework"] += conn.execute("UPDATE homework SET cls = ? WHERE cls = ?", (arch, p["from"])).rowcount
                summary["archived_lessons"] += conn.execute("UPDATE lessons SET cls = ? WHERE cls = ?", (arch, p["from"])).rowcount
            # 2. Классы — от старших к младшим, чтобы 10А освободился раньше, чем в него перейдёт 9А
            for p in steps:
                students = conn.execute("SELECT * FROM users WHERE role = ? AND cls = ?", (STUDENT, p["from"])).fetchall()
                if p["to"] is None:  # выпуск: отключаем вход, данные храним
                    for s in students:
                        conn.execute("UPDATE users SET role = ?, key = ?, cls = ? WHERE id = ?",
                                     (ALUMNI, f"{label}|{s['id']}|{s['key']}", f"выпуск {label}", s["id"]))
                    conn.execute("DELETE FROM teacher_classes WHERE cls = ?", (p["from"],))
                    summary["graduated"] += len(students)
                else:
                    for s in students:
                        new_key = accounts.student_key(s["surname"], s["name"], p["to"])
                        if conn.execute("SELECT 1 FROM users WHERE role = ? AND key = ? AND id != ?",
                                        (STUDENT, new_key, s["id"])).fetchone():
                            raise AccountError(f"В {p['to']} уже есть ученик «{s['surname']} {s['name']}». "
                                               "Переименуйте одного из них и повторите перевод.")
                        conn.execute("UPDATE users SET cls = ?, key = ? WHERE id = ?", (p["to"], new_key, s["id"]))
                    # учитель, который вёл 9А, ведёт теперь 10А (если 10А у него уже был — просто остаётся)
                    for t in conn.execute("SELECT teacher_id FROM teacher_classes WHERE cls = ?", (p["from"],)).fetchall():
                        conn.execute("INSERT OR IGNORE INTO teacher_classes (teacher_id, cls) VALUES (?, ?)", (t[0], p["to"]))
                    conn.execute("DELETE FROM teacher_classes WHERE cls = ?", (p["from"],))
                    summary["moved"] += len(students)
                summary["classes"].append({"from": p["from"], "to": p["to"], "students": len(students)})
            # 3. Коды классов — новые: прошлогодний код 9А знают те, кто теперь в 10А
            conn.execute("DELETE FROM class_codes")
            conn.execute("COMMIT")
        except Exception:
            conn.execute("ROLLBACK")
            raise
    return summary


def change_class(student_id, new_cls):
    """Перевод одного ученика (например, остался на второй год или перешёл в параллельный класс)."""
    new_cls = accounts.normalize_class(new_cls)
    with connect() as conn:
        s = conn.execute("SELECT * FROM users WHERE id = ? AND role = ?", (student_id, STUDENT)).fetchone()
        if s is None:
            raise AccountError("Ученик не найден.")
        key = accounts.student_key(s["surname"], s["name"], new_cls)
        if conn.execute("SELECT 1 FROM users WHERE role = ? AND key = ? AND id != ?", (STUDENT, key, student_id)).fetchone():
            raise AccountError(f"В {new_cls} уже есть ученик с такими фамилией и именем.")
        conn.execute("UPDATE users SET cls = ?, key = ? WHERE id = ?", (new_cls, key, student_id))
    return s, new_cls


def alumni_count():
    with connect() as conn:
        return conn.execute("SELECT COUNT(*) FROM users WHERE role = ?", (ALUMNI,)).fetchone()[0]


def delete_alumni(delete_user):
    """Удаляет аккаунты выпускников со всеми их данными (delete_user — из admin.py)."""
    with connect() as conn:
        ids = [r[0] for r in conn.execute("SELECT id FROM users WHERE role = ?", (ALUMNI,))]
    for uid in ids:
        delete_user(uid)
    return len(ids)
