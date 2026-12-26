"""Уведомления на сайте — «колокольчик» в правом верхнем углу.

Кому и о чём:
- ученику: новое ДЗ и новый урок, ответ принят или возвращён, учитель поставил оценку,
  срок сдачи ДЗ завтра или сегодня (если задание не сделано), новое сообщение от учителя;
- учителю: развёрнутый ответ пришёл на проверку, новое сообщение от ученика, решение администратора о классе;
- родителю: учитель поставил ребёнку оценку.

Уведомления о сообщениях и ответах на проверку не копятся: новое заменяет непрочитанное
от того же человека (по тому же заданию). Уведомления старше 60 дней удаляются сами.
Колокольчик работает всегда; Telegram (reminders.py) — дополнительно, по настройкам.
"""

import json
from datetime import datetime, timedelta

import accounts
from accounts import MOSCOW, STUDENT
from db import connect

KEEP_DAYS = 60
LIST_LIMIT = 30


def _now():
    return datetime.now(MOSCOW).replace(tzinfo=None).isoformat(timespec="seconds")


def add(user_ids, icon, text, target=None, once=None, group=None, conn=None):
    """Добавляет уведомление каждому из user_ids. once — не повторять; group — заменить непрочитанное той же группы."""
    if isinstance(user_ids, int):
        user_ids = [user_ids]
    if not user_ids:
        return 0
    target = json.dumps(target or {}, ensure_ascii=False)
    text = str(text)[:300]

    def run(c):
        n = 0
        for uid in user_ids:
            if group:
                old = c.execute("SELECT id FROM notifications WHERE user_id = ? AND grp = ? AND read = 0", (uid, group)).fetchone()
                if old:
                    c.execute("UPDATE notifications SET icon = ?, text = ?, target = ?, at = ? WHERE id = ?",
                              (icon, text, target, _now(), old["id"]))
                    n += 1
                    continue
            cur = c.execute("INSERT OR IGNORE INTO notifications (user_id, icon, text, target, once_key, grp, at) VALUES (?, ?, ?, ?, ?, ?, ?)",
                            (uid, icon, text, target, once, group, _now()))
            n += cur.rowcount
        return n

    if conn is not None:
        return run(conn)
    with connect() as c:
        return run(c)


def safely(fn, *args, **kwargs):
    """Уведомление — не главное: если что-то пошло не так, основное действие всё равно выполнено."""
    try:
        return fn(*args, **kwargs)
    except Exception as e:  # noqa: BLE001
        print("Колокольчик: не получилось добавить уведомление:", e)
        return 0


# ---------- Чтение ----------

def _deadlines(conn, user):
    """Ученику: «срок завтра / сегодня», если ДЗ не сделано. Добавляется один раз на каждый срок."""
    import handin
    today = datetime.now(MOSCOW).date()
    rows = conn.execute("SELECT * FROM homework WHERE cls = ? AND (student_id IS NULL OR student_id = ?)",
                        (user["cls"], user["id"])).fetchall()
    for hw in rows:
        due, _ = accounts.personal_due(conn, hw, user["id"])
        if not due:
            continue
        try:
            days = (datetime.fromisoformat(due).date() - today).days
        except ValueError:
            continue
        if days not in (0, 1):
            continue
        tasks = json.loads(hw["tasks"])
        rest = handin.reminder(conn, hw, user["id"])
        if rest is None:
            continue
        if not tasks:  # ДЗ без заданий («прочитать параграф») — напоминаем только накануне
            if days == 0:
                continue
        when = "Сегодня до 23:59" if days == 0 else "Завтра"
        add(user["id"], "⏰", f"{when} срок сдачи ДЗ «{hw['title']}». {rest}".strip(),
            {"go": "homework", "hw": hw["id"]}, once=f"due:{hw['id']}:{due}:{days}", conn=conn)


def _row(r):
    return {"id": r["id"], "icon": r["icon"], "text": r["text"], "at": r["at"], "read": bool(r["read"]),
            "target": json.loads(r["target"] or "{}")}


def unread(user):
    with connect() as conn:
        if user["role"] == STUDENT:
            _deadlines(conn, user)
        return conn.execute("SELECT COUNT(*) FROM notifications WHERE user_id = ? AND read = 0", (user["id"],)).fetchone()[0]


def list_for(user):
    with connect() as conn:
        if user["role"] == STUDENT:
            _deadlines(conn, user)
        border = (datetime.now(MOSCOW).replace(tzinfo=None) - timedelta(days=KEEP_DAYS)).isoformat(timespec="seconds")
        conn.execute("DELETE FROM notifications WHERE user_id = ? AND at < ?", (user["id"], border))
        rows = conn.execute("SELECT * FROM notifications WHERE user_id = ? ORDER BY read, at DESC, id DESC LIMIT ?",
                            (user["id"], LIST_LIMIT)).fetchall()
        count = conn.execute("SELECT COUNT(*) FROM notifications WHERE user_id = ? AND read = 0", (user["id"],)).fetchone()[0]
    rows = sorted(rows, key=lambda r: (r["at"], r["id"]), reverse=True)
    return {"items": [_row(r) for r in rows], "unread": count}


def mark_read(user, ids=None):
    """Отмечает прочитанными свои уведомления: выбранные или все (ids=None)."""
    with connect() as conn:
        if ids is None:
            return conn.execute("UPDATE notifications SET read = 1 WHERE user_id = ? AND read = 0", (user["id"],)).rowcount
        ids = [int(i) for i in ids][:200]
        if not ids:
            return 0
        marks = ",".join("?" * len(ids))
        return conn.execute(f"UPDATE notifications SET read = 1 WHERE user_id = ? AND id IN ({marks})",
                            (user["id"], *ids)).rowcount


def read_group(user_id, group):
    """Переписку открыли — уведомление о ней больше не нужно."""
    with connect() as conn:
        conn.execute("UPDATE notifications SET read = 1 WHERE user_id = ? AND grp = ? AND read = 0", (user_id, group))


# ---------- События ----------

def _students(conn, cls, student_id=None):
    if student_id:
        return [int(student_id)]
    return [r["id"] for r in conn.execute("SELECT id FROM users WHERE role = ? AND cls = ?", (STUDENT, cls))]


def _subj(subject):
    return f" по предмету «{subject}»" if subject else ""


def new_homework(hw_id):
    with connect() as conn:
        hw = conn.execute("SELECT * FROM homework WHERE id = ?", (hw_id,)).fetchone()
        if hw is None:
            return 0
        when = f" Сдать до {datetime.fromisoformat(hw['due']).strftime('%d.%m')}." if hw["due"] else ""
        return add(_students(conn, hw["cls"], hw["student_id"]), "📚", f"Новое домашнее задание{_subj(hw['subject'])}: «{hw['title']}».{when}",
                   {"go": "homework", "hw": hw["id"]}, once=f"hw:{hw['id']}", conn=conn)


def new_lesson(lesson_id):
    with connect() as conn:
        ls = conn.execute("SELECT * FROM lessons WHERE id = ?", (lesson_id,)).fetchone()
        if ls is None:
            return 0
        return add(_students(conn, ls["cls"]), "🧑‍🏫", f"Новый урок{_subj(ls['subject'])}: «{ls['title']}».",
                   {"go": "lesson", "lesson": ls["id"]}, once=f"lesson:{ls['id']}", conn=conn)


def _points(n):
    word = "баллов" if n % 100 in (11, 12, 13, 14) or n % 10 in (0, 5, 6, 7, 8, 9) else "балл" if n % 10 == 1 else "балла"
    return f"{n} {word}"


def reviewed(student_id, hw_id, idx, accepted, awarded=0):
    """Ученику: ответ принят или возвращён. Когда учитель проверил последний ответ — окончательный результат за всё ДЗ."""
    import handin
    if accepted:
        final = handin.final_result(student_id, hw_id)
        if final:
            return add(student_id, "🏁", f"Учитель проверил ДЗ «{final['title']}» и выставил окончательные баллы: "
                       f"{_points(final['score'])} из {final['max']}.",
                       {"go": "homework", "hw": hw_id}, group=f"hwrev:{hw_id}")
    with connect() as conn:
        hw = conn.execute("SELECT title FROM homework WHERE id = ?", (hw_id,)).fetchone()
        if hw is None:
            return 0
        if accepted:
            pts = f" +{_points(awarded)} и столько же бонусов." if awarded else " Баллов: 0."
            return add(student_id, "✅", f"Учитель проверил ответ: «{hw['title']}», задание {idx + 1}.{pts}",
                       {"go": "homework", "hw": hw_id}, group=f"hwrev:{hw_id}", conn=conn)
        return add(student_id, "↩️", f"Ответ вернули на доработку: «{hw['title']}», задание {idx + 1}. Посмотрите комментарий учителя.",
                   {"go": "homework", "hw": hw_id}, conn=conn)


def lesson_reviewed(student_id, lesson_id, idx, points, limit):
    """Ученику: учитель поставил баллы за развёрнутый ответ на уроке (исправил — заменяется непрочитанное)."""
    with connect() as conn:
        row = conn.execute("SELECT title FROM lessons WHERE id = ?", (lesson_id,)).fetchone()
        return add(student_id, "✅", f"Учитель проверил ответ: урок «{row['title']}», задание {idx + 1} — {_points(points)} из {limit}.",
                   {"go": "lesson", "lesson": lesson_id}, group=f"lrev:{lesson_id}:{idx}", conn=conn) if row else 0


def graded(kind, item_id, student_id, grade):
    """Учитель поставил оценку вручную: ученику и его родителям."""
    if grade is None:
        return 0
    with connect() as conn:
        table = "homework" if kind == "hw" else "lessons"
        item = conn.execute(f"SELECT title FROM {table} WHERE id = ?", (item_id,)).fetchone()
        student = conn.execute("SELECT * FROM users WHERE id = ?", (student_id,)).fetchone()
        if item is None or student is None:
            return 0
        what = "ДЗ" if kind == "hw" else "урок"
        target = {"go": "homework", "hw": item_id} if kind == "hw" else {"go": "lesson", "lesson": item_id}
        n = add(student_id, "🎓", f"Оценка {grade} за {what} «{item['title']}».", target,
                group=f"grade:{kind}:{item_id}", conn=conn)
        parents = [r["parent_id"] for r in conn.execute("SELECT parent_id FROM parent_links WHERE student_id = ?", (student_id,))]
        n += add(parents, "🎓", f"{student['surname']} {student['name']}: оценка {grade} за {what} «{item['title']}».",
                 {"go": "home"}, group=f"grade:{kind}:{item_id}:{student_id}", conn=conn)
        return n


def class_answer(teacher_id, cls, text):
    """Учителю — решение администратора о классе."""
    return add(teacher_id, "👥", text, {"go": "students"}, group=f"class:{cls}")


def submission(student_row, hw_id):
    """Учителям класса — ответ на проверку (по одному уведомлению на задание, обновляется)."""
    with connect() as conn:
        hw = conn.execute("SELECT * FROM homework WHERE id = ?", (hw_id,)).fetchone()
        if hw is None:
            return 0
        teachers = [r["teacher_id"] for r in conn.execute("SELECT teacher_id FROM teacher_classes WHERE cls = ?", (hw["cls"],))]
        if hw["subject"]:  # по предмету — только тому, кто его ведёт (или выдал)
            teachers = [t for t in teachers if t == hw["created_by"]
                        or hw["subject"] in accounts.subjects_of(conn.execute("SELECT * FROM users WHERE id = ?", (t,)).fetchone())]
        who = f"{student_row['surname']} {student_row['name']}"
        waiting = conn.execute("SELECT COUNT(DISTINCT user_id) FROM submissions WHERE hw_id = ? AND status = 'pending'",
                               (hw_id,)).fetchone()[0]
        target = {"go": "checking", "hw": hw_id, "cls": hw["cls"], "subject": hw["subject"] or ""}
        if waiting > 1:  # несколько учеников — ведём в список класса по этому заданию
            text = f"Ответы на проверку: «{hw['title']}», {hw['cls']} — ждут {waiting} учеников, последний: {who}."
        else:
            text = f"Ответ на проверку: {who}, {hw['cls']} — «{hw['title']}»."
            target["student"] = student_row["id"]
        return add(teachers, "📝", text, target, group=f"sub:{hw_id}", conn=conn)


def message(sender_row, recipient_id):
    """Новое сообщение в чате — получателю (одно уведомление на собеседника, обновляется)."""
    if sender_row["role"] == STUDENT:
        text = f"Новое сообщение от ученика: {sender_row['surname']} {sender_row['name']}, {sender_row['cls']}."
        target = {"go": "chat", "student": sender_row["id"], "cls": sender_row["cls"],
                  "who": f"{sender_row['surname']} {sender_row['name']}"}
    else:
        text = f"Новое сообщение от учителя: {accounts.full_name(sender_row)}."
        target = {"go": "chat", "teacher": sender_row["id"], "name": accounts.full_name(sender_row)}
    return add(recipient_id, "💬", text, target, group=f"msg:{sender_row['id']}")
