"""Раздел учителя «Проверка»: предмет → класс → домашнее задание → ученик → его работа.

Здесь учитель видит, как каждый ученик класса выполнил ДЗ, и проверяет развёрнутые ответы
(принять или вернуть на доработку, с комментарием). Раньше это было в разделе «Домашнее задание».
Учитель видит только ДЗ своих классов.
"""

import json
from datetime import date, datetime

import accounts
import grading
import handin
import wallet
from accounts import AccountError, MOSCOW, STUDENT
from db import connect

NO_SUBJECT = ""   # ДЗ, выданные до появления предметов


def _teacher_hw(conn, teacher_row, hw_id):
    hw = conn.execute("SELECT * FROM homework WHERE id = ?", (hw_id,)).fetchone()
    if hw is None or not accounts.teaches(teacher_row["id"], hw["cls"]):
        raise AccountError("Задание не найдено среди ваших классов.")
    return hw


def _students_for(conn, hw):
    """Кому выдано ДЗ: всему классу или одному ученику. По алфавиту."""
    if hw["student_id"]:
        rows = conn.execute("SELECT * FROM users WHERE id = ? AND role = ?", (hw["student_id"], STUDENT)).fetchall()
    else:
        rows = conn.execute("SELECT * FROM users WHERE role = ? AND cls = ?", (STUDENT, hw["cls"])).fetchall()
    return sorted(rows, key=lambda s: (s["surname"].lower(), s["name"].lower()))


def _student_state(conn, hw, student_id, tasks, today):
    solved = {r["idx"]: r for r in conn.execute("SELECT idx, pts, max_pts, at FROM solved WHERE user_id = ? AND hw_id = ?", (student_id, hw["id"]))}
    subs = {r["idx"]: r for r in conn.execute("SELECT idx, status FROM submissions WHERE user_id = ? AND hw_id = ?", (student_id, hw["id"]))}
    total = len(tasks)
    done = sum(1 for i in range(total) if i in solved)
    handed = handin.progress(conn, hw["id"], student_id, total)
    pending = sum(1 for i, s in subs.items() if s["status"] == "pending" and i not in solved)
    returned = sum(1 for i, s in subs.items() if s["status"] == "returned" and i not in solved)
    due, extended = accounts.personal_due(conn, hw, student_id)
    late = any(r["max_pts"] is None and r["pts"] < 10 for r in solved.values()) or bool(due and (handed["finished_at"] or "")[:10] > due)
    missed = bool(due) and date.fromisoformat(due) < today and done < total and not handed["finished"]
    if total and (done == total or (handed["finished"] and not pending and not returned)):
        status = "done_late" if late else "done"
    elif pending:
        status = "pending"
    elif missed:
        status = "missed"
    elif done or returned or handed["answered"]:
        status = "progress"
    else:
        status = "todo" if total else "read"
    overdue = bool(due) and date.fromisoformat(due) < today
    score, limit = wallet.homework_score(tasks, {i: (r["pts"], r["max_pts"]) for i, r in solved.items()})
    grade = grading.homework_grade(score, limit, pending, overdue, grading.manual(conn, "hw", hw["id"], student_id),
                                   grading.scale(hw["created_by"]), handed["finished"], returned)
    return {"score": score, "max": limit, "finished": handed["finished"], "answered": handed["answered"], "done": done, "total": total, "pending": pending, "returned": returned, "late": late, "missed": missed,
            "due": due, "extended": extended, "status": status, **grade}


def overview(teacher_row):
    """Первый экран: предметы учителя, его классы и все ответы, которые ждут проверки."""
    classes = accounts.teacher_classes(teacher_row["id"])
    subjects = accounts.subjects_of(teacher_row)
    with connect() as conn:
        hw_subjects = set()
        if classes:
            marks = ",".join("?" * len(classes))
            hw_subjects = {r["subject"] or NO_SUBJECT for r in conn.execute(
                f"SELECT DISTINCT subject FROM homework WHERE cls IN ({marks}) AND created_by = ?", (*classes, teacher_row["id"]))}
            pend = conn.execute(
                f"SELECT s.user_id, s.hw_id, s.idx, s.submitted_at, u.surname, u.name, h.title, h.cls, h.subject "
                f"FROM submissions s JOIN users u ON u.id = s.user_id JOIN homework h ON h.id = s.hw_id "
                f"WHERE h.cls IN ({marks}) AND s.status = 'pending' ORDER BY s.submitted_at", tuple(classes)).fetchall()
        else:
            pend = []
    all_subjects = list(subjects) + sorted(s for s in hw_subjects if s and s not in subjects)
    if NO_SUBJECT in hw_subjects:
        all_subjects.append(NO_SUBJECT)
    pending = [{"student_id": r["user_id"], "student": f"{r['surname']} {r['name']}", "hw_id": r["hw_id"], "idx": r["idx"],
                "title": r["title"], "cls": r["cls"], "subject": r["subject"] or NO_SUBJECT, "submitted_at": r["submitted_at"]}
               for r in pend]
    return {"subjects": all_subjects, "classes": classes, "pending": pending}


def class_homework(teacher_row, cls, subject):
    """ДЗ класса по предмету — с тем, сколько учеников сделали и сколько ответов ждут проверки."""
    if not accounts.teaches(teacher_row["id"], cls or ""):
        raise AccountError("Этот класс не закреплён за вами.")
    cls = accounts.normalize_class(cls)
    today = datetime.now(MOSCOW).date()
    with connect() as conn:
        if subject:
            rows = conn.execute("SELECT * FROM homework WHERE cls = ? AND subject = ? ORDER BY id DESC", (cls, subject)).fetchall()
        else:
            rows = conn.execute("SELECT * FROM homework WHERE cls = ? AND (subject IS NULL OR subject = '') ORDER BY id DESC",
                                (cls,)).fetchall()
        result = []
        for hw in rows:
            tasks = json.loads(hw["tasks"])
            states = [_student_state(conn, hw, s["id"], tasks, today) for s in _students_for(conn, hw)]
            who = None
            if hw["student_id"]:
                st = accounts.get_user(hw["student_id"])
                who = f"{st['surname']} {st['name']}" if st else "?"
            result.append({"id": hw["id"], "title": hw["title"], "due": hw["due"], "created": hw["created"], "tasks": len(tasks),
                           "students": len(states), "done": sum(1 for x in states if x["status"] in ("done", "done_late")),
                           "pending": sum(x["pending"] for x in states), "for_student": who})
    return result


def homework_students(teacher_row, hw_id):
    """Одно ДЗ: описание и как его выполнил каждый ученик."""
    today = datetime.now(MOSCOW).date()
    with connect() as conn:
        hw = _teacher_hw(conn, teacher_row, hw_id)
        tasks = json.loads(hw["tasks"])
        rows = [{"id": s["id"], "student": f"{s['surname']} {s['name']}", **_student_state(conn, hw, s["id"], tasks, today)}
                for s in _students_for(conn, hw)]
    author = accounts.get_user(hw["created_by"])
    return {"hw": {"id": hw["id"], "title": hw["title"], "text": hw["text"], "due": hw["due"], "cls": hw["cls"],
                   "subject": hw["subject"] or NO_SUBJECT, "tasks": len(tasks), "personal": bool(hw["student_id"]),
                   "link": hw["link"], "can_edit": accounts.can_manage(teacher_row["id"], hw["created_by"], hw["cls"]),
                   "author": accounts.full_name(author) if author else ""},
            "students": rows}


def student_work(teacher_row, hw_id, student_id):
    """Работа одного ученика по ДЗ: каждое задание, верный ответ, что сделал ученик, его развёрнутые ответы."""
    today = datetime.now(MOSCOW).date()
    with connect() as conn:
        hw = _teacher_hw(conn, teacher_row, hw_id)
        if not any(s["id"] == student_id for s in _students_for(conn, hw)):
            raise AccountError("Это задание не выдавалось этому ученику.")
        student = accounts.get_user(student_id)
        tasks = json.loads(hw["tasks"])
        solved = {r["idx"]: r for r in conn.execute("SELECT idx, pts, max_pts, at FROM solved WHERE user_id = ? AND hw_id = ?", (student_id, hw_id))}
        subs = {r["idx"]: r for r in conn.execute("SELECT * FROM submissions WHERE user_id = ? AND hw_id = ?", (student_id, hw_id))}
        given = {r["idx"]: r["answer"] for r in conn.execute("SELECT idx, answer FROM hw_answers WHERE user_id = ? AND hw_id = ?",
                                                             (student_id, hw_id))}
        state = _student_state(conn, hw, student_id, tasks, today)
        order = [s["id"] for s in _students_for(conn, hw)]
    items = []
    for i, t in enumerate(tasks):
        item = {"idx": i, "q": t["q"], "type": t.get("type", "number"), "img": t.get("img"), "a": t.get("a", ""),
                "solved": i in solved, "max": wallet.task_max(t)}
        if i in solved:
            item.update(pts=solved[i]["pts"], at=solved[i]["at"])
        if state["finished"] and i in given and item["type"] != "text":  # что ответил — после «Завершить»
            item["given"] = given[i]
        sub = subs.get(i)
        if sub:
            item["submission"] = {"answer": sub["answer"], "photos": json.loads(sub["photos"] or "[]"), "status": sub["status"],
                                  "comment": sub["comment"], "pts": sub["pts"], "submitted_at": sub["submitted_at"], "reviewed_at": sub["reviewed_at"]}
        items.append(item)
    pos = order.index(student_id)
    sc = grading.scale(hw["created_by"])
    auto = grading.homework_grade(state["score"], state["max"], state["pending"],
                                  bool(state["due"]) and date.fromisoformat(state["due"]) < today, None, sc,
                                  state["finished"], state["returned"])["grade"]
    return {"hw": {"id": hw["id"], "title": hw["title"], "cls": hw["cls"], "subject": hw["subject"] or NO_SUBJECT, "due": hw["due"]},
            "student": {"id": student_id, "name": f"{student['surname']} {student['name']}"},
            "auto_grade": auto, "scale": {"t5": sc[0], "t4": sc[1], "t3": sc[2]},
            "state": state, "tasks": items,
            "prev": order[pos - 1] if pos > 0 else None, "next": order[pos + 1] if pos + 1 < len(order) else None}
