"""Уроки: задания, которые класс решает на уроке в школе.

Учитель создаёт урок (тема, дата) и добавляет задания трёх видов:
- choice — варианты ответа, один верный;
- number — ответ числом (так устроены задания из банка ФИПИ);
- text — развёрнутый ответ, его читает учитель.

Правильные ответы хранятся только на сервере: ученик узнаёт, верно ли он ответил, после ответа.
В зачёт идёт первый ответ на каждое задание. Баллы за уроки не начисляются.
Теория (конспекты и видео) теперь живёт отдельно — в theory.py.
«Урок дня» — последний урок класса, дата которого не позже сегодняшней.
"""

import json
import re
from datetime import date

import accounts
import answers
import grading
from accounts import AccountError, STUDENT
from activity import today
from clock import now_iso
from db import connect

MAX_QUESTIONS, MAX_OPTIONS = 30, 6
TYPES = ("choice", "number", "text")


def _clean_question(i, q):
    """Одно задание из формы учителя. None — пустой блок, его пропускаем."""
    kind = q.get("type") or "choice"
    if kind not in TYPES:
        raise AccountError(f"В задании {i + 1} неизвестный тип ответа.")
    text = accounts.fit(q.get("q"), 3000, f"Задание {i + 1}")
    tag = str(q.get("tag", "")).strip()[:60]
    img = None
    if q.get("img"):
        import images
        img = images.check_task_image(str(q["img"]))
    item = _clean_question_body(i, q, kind, text, tag)
    if item and img:
        item["img"] = img
    return item


def _clean_question_body(i, q, kind, text, tag):
    if kind == "choice":
        options = [str(o).strip()[:300] for o in (q.get("options") or []) if str(o).strip()][:MAX_OPTIONS]
        if not text and not options:
            return None
        if not text:
            raise AccountError(f"В задании {i + 1} нет текста.")
        if len(options) < 2:
            raise AccountError(f"В задании {i + 1} нужно хотя бы два варианта ответа.")
        try:
            correct = int(q.get("correct"))
        except (TypeError, ValueError):
            raise AccountError(f"В задании {i + 1} отметьте правильный ответ.")
        if not 0 <= correct < len(options):
            raise AccountError(f"В задании {i + 1} отметьте правильный ответ.")
        return {"type": "choice", "q": text, "options": options, "correct": correct, "tag": tag}
    if kind == "number":
        a = answers.tidy(q.get("a"))[:50]   # длинный минус из скопированного текста → обычный
        if not text and not a:
            return None
        if not text:
            raise AccountError(f"В задании {i + 1} нет текста.")
        if not a:
            raise AccountError(f"В задании {i + 1} напишите правильный ответ числом.")
        if not re.fullmatch(r"-?[\d\s]+([.,]\d+)?", a):
            raise AccountError(f"В задании {i + 1} ответ должен быть числом, например 12 или 0,25.")
        return {"type": "number", "q": text, "a": a, "s": accounts.fit(q.get("s"), 2000, f"Решение к заданию {i + 1}"), "tag": tag}
    if not text:
        return None
    return {"type": "text", "q": text, "tag": tag}


def _clean(data):
    title = (data.get("title") or "").strip()[:200]
    if not title:
        raise AccountError("Напишите тему урока.")
    day = (data.get("day") or "").strip()
    if day:
        try:
            date.fromisoformat(day)
        except ValueError:
            raise AccountError("Неверная дата урока.")
    questions = []
    for i, q in enumerate(data.get("questions") or []):
        if isinstance(q, dict):
            item = _clean_question(i, q)
            if item:
                questions.append(item)
    if len(questions) > MAX_QUESTIONS:
        raise AccountError(f"Не больше {MAX_QUESTIONS} заданий в уроке.")
    if not questions:
        raise AccountError("Добавьте в урок хотя бы одно задание.")
    return title, day or None, questions


def _questions(row):
    """Задания урока. У старых уроков тип не записан — это были варианты ответа."""
    return [{**q, "type": q.get("type") or "choice"} for q in json.loads(row["questions"])]


def create(teacher_row, data):
    cls = data.get("cls", "")
    if not accounts.teaches(teacher_row["id"], cls):
        raise AccountError("Этот класс не закреплён за вами.")
    title, day, questions = _clean(data)
    subject = accounts.pick_subject(teacher_row["id"], data.get("subject"))
    with connect() as conn:
        cur = conn.execute(
            "INSERT INTO lessons (cls, title, day, summary, video, questions, created_by, created, subject) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (accounts.normalize_class(cls), title, day, "", None, json.dumps(questions, ensure_ascii=False),
             teacher_row["id"], now_iso(), subject))
        return cur.lastrowid


def _get(lesson_id):
    with connect() as conn:
        return conn.execute("SELECT * FROM lessons WHERE id = ?", (lesson_id,)).fetchone()


def _check_access(user, row):
    if row is None:
        raise AccountError("Урок не найден.")
    if user["role"] == STUDENT:
        if row["cls"] != user["cls"]:
            raise AccountError("Урок не найден.")
    elif not accounts.teaches(user["id"], row["cls"]):
        raise AccountError("Урок не найден среди ваших классов.")


def delete(teacher_row, lesson_id):
    row = _get(lesson_id)
    _check_access(teacher_row, row)
    accounts.must_manage(teacher_row["id"], row["created_by"], row["cls"], "этот урок")
    with connect() as conn:
        conn.execute("DELETE FROM lesson_answers WHERE lesson_id = ?", (lesson_id,))
        conn.execute("DELETE FROM lessons WHERE id = ?", (lesson_id,))


def _status(conn, user_id, lesson_id, questions):
    """answered — на сколько заданий ответил; score — сколько верных из graded (проверяемых автоматически)."""
    rows = conn.execute("SELECT idx, correct FROM lesson_answers WHERE user_id = ? AND lesson_id = ?",
                        (user_id, lesson_id)).fetchall()
    total = len(questions)
    graded = sum(1 for q in questions if q["type"] != "text")
    return {"answered": len(rows), "score": sum(r["correct"] for r in rows), "total": total, "graded": graded,
            "done": total > 0 and len(rows) >= total}


def list_for(user, cls=None):
    """Уроки класса, новые сверху. Ученику — его статус, учителю — сколько учеников прошли."""
    cls = user["cls"] if user["role"] == STUDENT else cls
    if user["role"] != STUDENT and not accounts.teaches(user["id"], cls or ""):
        raise AccountError("Этот класс не закреплён за вами.")
    cls = accounts.normalize_class(cls)
    with connect() as conn:
        rows = conn.execute("SELECT * FROM lessons WHERE cls = ? ORDER BY COALESCE(day, substr(created, 1, 10)) DESC, id DESC",
                            (cls,)).fetchall()
        students = [r["id"] for r in conn.execute("SELECT id FROM users WHERE role = ? AND cls = ?", (STUDENT, cls))]
        result = []
        for r in rows:
            qs = _questions(r)
            item = {"id": r["id"], "title": r["title"], "day": r["day"], "subject": r["subject"] or "", "has_summary": bool(r["summary"]),
                    "summary": r["summary"], "video": r["video"], "questions": len(qs)}
            if user["role"] == STUDENT:
                item["status"] = _status(conn, user["id"], r["id"], qs)
                g = grading.lesson_grade(item["status"], grading.manual(conn, "lesson", r["id"], user["id"]),
                                         grading.scale(r["created_by"]))
                item.update(grade=g["grade"], grade_manual=g["manual"])
            else:
                done = sum(1 for sid in students if _status(conn, sid, r["id"], qs)["done"])
                item.update(done=done, students=len(students), can_edit=accounts.can_manage(user["id"], r["created_by"], r["cls"]))
            result.append(item)
    return result


def lesson_of_day(cls):
    """Последний урок класса с датой не позже сегодня (или без даты)."""
    with connect() as conn:
        row = conn.execute(
            "SELECT id, title, day, COALESCE(subject, '') AS subject FROM lessons WHERE cls = ? AND (day IS NULL OR day <= ?) "
            "ORDER BY COALESCE(day, substr(created, 1, 10)) DESC, id DESC LIMIT 1",
            (cls, today().isoformat())).fetchone()
    return dict(row) if row else None


def detail(user, lesson_id):
    """Урок целиком. Ученику — без правильных ответов (кроме заданий, на которые он уже ответил)."""
    row = _get(lesson_id)
    _check_access(user, row)
    questions = _questions(row)
    result = {"id": row["id"], "cls": row["cls"], "title": row["title"], "day": row["day"], "subject": row["subject"] or "",
              "summary": row["summary"], "video": row["video"]}
    if user["role"] != STUDENT:
        result["questions"] = questions
        return result
    with connect() as conn:
        answers = {r["idx"]: r for r in conn.execute(
            "SELECT idx, choice, correct, answer FROM lesson_answers WHERE user_id = ? AND lesson_id = ?", (user["id"], lesson_id))}
        result["status"] = _status(conn, user["id"], lesson_id, questions)
    result["questions"] = []
    for i, q in enumerate(questions):
        item = {"type": q["type"], "q": q["q"]}
        if q.get("img"):
            item["img"] = q["img"]
        if q["type"] == "choice":
            item["options"] = q["options"]
        if i in answers:  # уже ответил — можно показать, какой ответ был верным
            a = answers[i]
            if q["type"] == "choice":
                item.update(choice=a["choice"], correct=q["correct"])
            elif q["type"] == "number":
                item.update(answer=a["answer"], is_correct=bool(a["correct"]), right=q["a"])
            else:
                item.update(answer=a["answer"])
        result["questions"].append(item)
    return result


def answer(student_row, lesson_id, idx, choice=None, text=None):
    """Ответ ученика на задание урока. В зачёт идёт только первый ответ."""
    row = _get(lesson_id)
    _check_access(student_row, row)
    questions = _questions(row)
    if not 0 <= idx < len(questions):
        raise AccountError("Задание не найдено.")
    q = questions[idx]
    result = {}
    if q["type"] == "choice":
        try:
            choice = int(choice)
        except (TypeError, ValueError):
            raise AccountError("Выберите вариант ответа.")
        if not 0 <= choice < len(q["options"]):
            raise AccountError("Задание не найдено.")
        ok, stored = choice == q["correct"], None
        result = {"correct": ok, "correct_choice": q["correct"]}
    else:
        stored = str(text or "").strip()[:50] if q["type"] == "number" else accounts.fit(text, 5000, "Ответ")
        if not stored:
            raise AccountError("Напишите ответ.")
        choice = -1
        if q["type"] == "number":
            ok = answers.same(stored, q["a"])
            result = {"correct": ok, "right": q["a"]}
        else:
            ok = False  # развёрнутый ответ оценивает учитель
            result = {"correct": None}
    with connect() as conn:
        cur = conn.execute("INSERT OR IGNORE INTO lesson_answers (user_id, lesson_id, idx, choice, correct, at, answer) "
                           "VALUES (?, ?, ?, ?, ?, ?, ?)",
                           (student_row["id"], lesson_id, idx, choice, int(ok),
                            now_iso(), stored))
        first = cur.rowcount == 1
        status = _status(conn, student_row["id"], lesson_id, questions)
    return {**result, "counted": first, "status": status}


def progress(teacher_row, lesson_id):
    """Учителю: как каждый ученик класса прошёл урок и что написал в развёрнутых ответах."""
    row = _get(lesson_id)
    _check_access(teacher_row, row)
    questions = _questions(row)
    with connect() as conn:
        students = conn.execute("SELECT id, surname, name FROM users WHERE role = ? AND cls = ?", (STUDENT, row["cls"])).fetchall()
        result = []
        for s in students:
            texts = [{"idx": r["idx"], "q": questions[r["idx"]]["q"], "answer": r["answer"]}
                     for r in conn.execute("SELECT idx, answer FROM lesson_answers WHERE user_id = ? AND lesson_id = ? ORDER BY idx",
                                           (s["id"], lesson_id))
                     if r["idx"] < len(questions) and questions[r["idx"]]["type"] == "text"]
            result.append({"student": f"{s['surname']} {s['name']}", **_status(conn, s["id"], lesson_id, questions), "texts": texts})
    return sorted(result, key=lambda r: r["student"].lower())


def live(teacher_row, lesson_id):
    """Учителю во время урока: по каждому заданию — сколько ответили и сколько верно,
    по каждому ученику — что он ответил. Для выбора из вариантов — сколько выбрали каждый вариант."""
    row = _get(lesson_id)
    _check_access(teacher_row, row)
    questions = _questions(row)
    with connect() as conn:
        students = conn.execute("SELECT id, surname, name FROM users WHERE role = ? AND cls = ?", (STUDENT, row["cls"])).fetchall()
        answers = {}
        for a in conn.execute("SELECT user_id, idx, choice, correct, answer FROM lesson_answers WHERE lesson_id = ?", (lesson_id,)):
            answers.setdefault(a["user_id"], {})[a["idx"]] = a
    students = sorted(students, key=lambda s: (s["surname"].lower(), s["name"].lower()))
    tasks = []
    for i, q in enumerate(questions):
        given = [answers[s["id"]][i] for s in students if i in answers.get(s["id"], {})]
        item = {"idx": i, "type": q["type"], "q": q["q"], "answered": len(given),
                "correct": sum(a["correct"] for a in given) if q["type"] != "text" else None}
        if q["type"] == "choice":
            item["options"] = q["options"]
            item["right"] = q["correct"]
            item["counts"] = [sum(1 for a in given if a["choice"] == k) for k in range(len(q["options"]))]
        elif q["type"] == "number":
            item["right"] = q["a"]
        tasks.append(item)
    rows = []
    for s in students:
        mine = answers.get(s["id"], {})
        marks = []
        for i, q in enumerate(questions):
            a = mine.get(i)
            if a is None:
                marks.append(None)
            elif q["type"] == "text":
                marks.append({"state": "text", "answer": a["answer"]})
            else:
                marks.append({"state": "ok" if a["correct"] else "bad",
                              "answer": a["answer"] if q["type"] == "number" else q["options"][a["choice"]]})
        rows.append({"student": f"{s['surname']} {s['name']}", "marks": marks, "answered": len(mine)})
    return {"id": row["id"], "title": row["title"], "cls": row["cls"], "students": len(students), "tasks": tasks, "rows": rows}


def copy(teacher_row, lesson_id, to_cls):
    """Копия урока (с заданиями и картинками) для другого своего класса. Ответы учеников не копируются."""
    row = _get(lesson_id)
    _check_access(teacher_row, row)
    if not accounts.teaches(teacher_row["id"], to_cls or ""):
        raise AccountError("Этот класс не закреплён за вами.")
    to_cls = accounts.normalize_class(to_cls)
    if to_cls == row["cls"]:
        raise AccountError("Выберите другой класс.")
    with connect() as conn:
        cur = conn.execute(
            "INSERT INTO lessons (cls, title, day, summary, video, questions, created_by, created, subject) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (to_cls, row["title"], row["day"], row["summary"], row["video"], row["questions"], teacher_row["id"],
             now_iso(), row["subject"]))
        return cur.lastrowid
