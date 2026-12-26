"""Уроки: задания, которые класс решает на уроке в школе.

Учитель создаёт урок (тема, дата) и добавляет задания трёх видов:
- choice — варианты ответа, один верный;
- number — ответ числом (так устроены задания из банка ФИПИ);
- text — развёрнутый ответ, его читает учитель.

Ученик может ошибаться и пробовать снова (правила — в tries.py): после 3 ошибок сервер отдаёт подсказку,
после 5 — совет обратиться к учителю. Правильный ответ и решение ученику не показываются.
За решённое задание — баллы и бонусы, тем больше, чем меньше ошибок (wallet.lesson_award): 3 и 3 с первого раза,
2 и 2 после одной-двух ошибок, 1 и 1 после подсказки, дальше — только 1 балл. Оценка за урок — доля набранных баллов.
Сколько стоит развёрнутый ответ, назначает учитель; баллы (от 0 до назначенных) он ставит в «Кто прошёл».
Пока он не проверил, оценки за урок нет. У уроков, созданных раньше, развёрнутые ответы баллов не дают.
Задание закончено, когда решено или когда ошибок стало 5 (дальше можно пробовать ещё).
Теория (конспекты и видео) теперь живёт отдельно — в theory.py.
«Урок дня» — последний урок класса, дата которого не позже сегодняшней.
"""

import json
import re
from datetime import date

import accounts
import answers
import grading
import tries
import wallet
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
    hint = accounts.fit(q.get("h"), 1000, f"Подсказка к заданию {i + 1}")
    if item and hint and kind != "text":
        item["h"] = hint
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
    return {"type": "text", "q": text, "tag": tag, "pts": wallet.clean_text_points(q.get("pts"), i + 1)}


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


def closed(row, question):
    """Задание закончено: решено, отправлен развёрнутый ответ или ошибок уже 5 (пусто — ответ по старому правилу)."""
    return bool(row["correct"]) or question["type"] == "text" or row["mistakes"] is None \
        or row["mistakes"] >= tries.SOLUTION_AFTER


def points(row, question):
    """Баллы за задание. Старый ответ (до подсчёта ошибок) засчитан с первого раза."""
    if question["type"] == "text":
        return row["pts"] or 0
    if not row["correct"]:
        return 0
    return wallet.lesson_award(row["mistakes"] or 0)[0]


def question_max(question):
    """Сколько баллов стоит задание (развёрнутый ответ из старого урока — 0)."""
    return question.get("pts", 0) if question["type"] == "text" else wallet.TASK_POINTS


def max_points(questions):
    return sum(question_max(q) for q in questions)


def waits(row, question):
    """Развёрнутый ответ ждёт, когда учитель поставит баллы."""
    return question["type"] == "text" and question_max(question) > 0 and row["pts"] is None


def _status(conn, user_id, lesson_id, questions):
    """answered — сколько заданий закончено; score — сколько верных из graded (проверяемых автоматически);
    points — сколько набрано баллов из max."""
    rows = [r for r in conn.execute("SELECT idx, correct, mistakes, pts FROM lesson_answers WHERE user_id = ? AND lesson_id = ?",
                                    (user_id, lesson_id)) if r["idx"] < len(questions) and closed(r, questions[r["idx"]])]
    total = len(questions)
    graded = sum(1 for q in questions if q["type"] != "text")
    return {"points": sum(points(r, questions[r["idx"]]) for r in rows), "max": max_points(questions),
            "pending": sum(waits(r, questions[r["idx"]]) for r in rows),
            "answered": len(rows), "score": sum(r["correct"] for r in rows), "total": total, "graded": graded,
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
                states = [_status(conn, sid, r["id"], qs) for sid in students]
                item.update(done=sum(x["done"] for x in states), pending=sum(x["pending"] for x in states), students=len(students), can_edit=accounts.can_manage(user["id"], r["created_by"], r["cls"]))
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
    """Урок целиком. Ученику — без правильных ответов, но с его последним ответом, числом ошибок и подсказкой (после трёх)."""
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
            "SELECT idx, choice, correct, answer, mistakes, pts FROM lesson_answers WHERE user_id = ? AND lesson_id = ?", (user["id"], lesson_id))}
        result["status"] = _status(conn, user["id"], lesson_id, questions)
    result["questions"] = []
    for i, q in enumerate(questions):
        item = {"type": q["type"], "q": q["q"], "max": question_max(q)}
        if q.get("img"):
            item["img"] = q["img"]
        if q["type"] == "choice":
            item["options"] = q["options"]
        if q["type"] != "text":
            item["worth"] = wallet.lesson_award(0)
        if i in answers:
            a = answers[i]
            item.update({"choice": a["choice"]} if q["type"] == "choice" else {"answer": a["answer"]})
            item.update(_view(q, a))
        result["questions"].append(item)
    return result


def _view(q, row):
    """Что ученик видит у задания: решено ли, сколько ошибок, подсказка и совет обратиться к учителю."""
    result = {"solved": bool(row["correct"]), "closed": closed(row, q)}
    if q["type"] == "text":
        return {**result, "pts": row["pts"], "waits": waits(row, q)}
    if row["mistakes"] is None:  # старое правило: засчитан первый ответ, правильный ученик уже видел
        return {**result, "old": True, "mistakes": 0 if row["correct"] else 1,
                "right": q["options"][q["correct"]] if q["type"] == "choice" else q["a"]}
    result["mistakes"] = row["mistakes"]
    result["worth"] = wallet.lesson_award(row["mistakes"])   # [баллы, бонусы]: получено, а если не решено — можно получить
    if row["mistakes"] >= tries.HINT_AFTER:
        result["hint"] = tries.hint_of(q)
    if row["mistakes"] >= tries.SOLUTION_AFTER and not row["correct"]:
        result["ask_teacher"] = True
    return result


def answer(student_row, lesson_id, idx, choice=None, text=None):
    """Ответ ученика на задание урока. Ошибаться можно сколько угодно, после верного ответа задание решено."""
    row = _get(lesson_id)
    _check_access(student_row, row)
    questions = _questions(row)
    if not 0 <= idx < len(questions):
        raise AccountError("Задание не найдено.")
    q = questions[idx]
    if q["type"] == "choice":
        try:
            choice = int(choice)
        except (TypeError, ValueError):
            raise AccountError("Выберите вариант ответа.")
        if not 0 <= choice < len(q["options"]):
            raise AccountError("Задание не найдено.")
        ok, stored = choice == q["correct"], None
    else:
        stored = accounts.fit(text, 50 if q["type"] == "number" else 5000, "Ответ")
        if not stored:
            raise AccountError("Напишите ответ.")
        choice = -1
        ok = q["type"] == "number" and answers.same(stored, q["a"])  # развёрнутый ответ оценивает учитель
    wrong = int(not ok and q["type"] != "text")
    key = (student_row["id"], lesson_id, idx)
    find = "SELECT * FROM lesson_answers WHERE user_id = ? AND lesson_id = ? AND idx = ?"
    with connect() as conn:
        conn.execute("BEGIN IMMEDIATE")  # два ответа сразу не потеряют ошибку
        try:
            old = conn.execute(find, key).fetchone()
            counted = old is None or not (old["correct"] or old["mistakes"] is None or q["type"] == "text")
            if old is None:
                conn.execute("INSERT INTO lesson_answers (user_id, lesson_id, idx, choice, correct, at, answer, mistakes) "
                             "VALUES (?, ?, ?, ?, ?, ?, ?, ?)", (*key, choice, int(ok), now_iso(), stored, wrong))
            elif counted:
                conn.execute("UPDATE lesson_answers SET choice = ?, correct = ?, at = ?, answer = ?, mistakes = mistakes + ? "
                             "WHERE user_id = ? AND lesson_id = ? AND idx = ?", (choice, int(ok), now_iso(), stored, wrong, *key))
            now = conn.execute(find, key).fetchone()
            if ok and counted:   # баллы — один раз: у решённого задания counted уже не бывает
                wallet.give(conn, student_row["id"], *wallet.lesson_award(now["mistakes"]), f"Урок «{row['title']}», задание {idx + 1}")
            conn.execute("COMMIT")
        except Exception:
            conn.execute("ROLLBACK")
            raise
        status = _status(conn, student_row["id"], lesson_id, questions)
    return {"correct": None if q["type"] == "text" else ok, "counted": counted, **_view(q, now), "status": status}


def progress(teacher_row, lesson_id):
    """Учителю: как каждый ученик класса прошёл урок и что написал в развёрнутых ответах."""
    row = _get(lesson_id)
    _check_access(teacher_row, row)
    questions = _questions(row)
    with connect() as conn:
        students = conn.execute("SELECT id, surname, name FROM users WHERE role = ? AND cls = ?", (STUDENT, row["cls"])).fetchall()
        result = []
        for s in students:
            texts = [{"idx": r["idx"], "q": questions[r["idx"]]["q"], "answer": r["answer"], "pts": r["pts"], "max": question_max(questions[r["idx"]])}
                     for r in conn.execute("SELECT idx, answer, pts FROM lesson_answers WHERE user_id = ? AND lesson_id = ? ORDER BY idx",
                                           (s["id"], lesson_id))
                     if r["idx"] < len(questions) and questions[r["idx"]]["type"] == "text"]
            wrong = [{"idx": r["idx"], "mistakes": r["mistakes"], "solved": bool(r["correct"])} for r in conn.execute(
                "SELECT idx, mistakes, correct FROM lesson_answers WHERE user_id = ? AND lesson_id = ? AND mistakes > 0 ORDER BY idx",
                (s["id"], lesson_id))]
            result.append({"id": s["id"], "mistakes": wrong, "student": f"{s['surname']} {s['name']}", **_status(conn, s["id"], lesson_id, questions), "texts": texts})
    return sorted(result, key=lambda r: r["student"].lower())


def review_text(teacher_row, student_id, lesson_id, idx, given):
    """Учитель ставит баллы за развёрнутый ответ на уроке. Можно исправить: счёт ученика изменится на разницу.
    Если бонусы уже потрачены, лишнее не уводит счёт в минус."""
    row = _get(lesson_id)
    _check_access(teacher_row, row)
    questions = _questions(row)
    if not 0 <= idx < len(questions) or questions[idx]["type"] != "text":
        raise AccountError("Задание не найдено.")
    limit = question_max(questions[idx])
    if not limit:
        raise AccountError("Этот урок создан до появления баллов за развёрнутый ответ.")
    given = wallet.given_points(given, limit)
    key = (student_id, lesson_id, idx)
    with connect() as conn:
        conn.execute("BEGIN IMMEDIATE")
        try:
            old = conn.execute("SELECT pts FROM lesson_answers WHERE user_id = ? AND lesson_id = ? AND idx = ?", key).fetchone()
            if old is None:
                raise AccountError("Ученик ещё не ответил на это задание.")
            have = conn.execute("SELECT pts, bonus FROM users WHERE id = ?", (student_id,)).fetchone()
            diff = given - (old["pts"] or 0)
            wallet.give(conn, student_id, max(diff, -have["pts"]), max(diff, -have["bonus"]),
                        f"Урок «{row['title']}», задание {idx + 1} (проверил учитель)")
            conn.execute("UPDATE lesson_answers SET pts = ? WHERE user_id = ? AND lesson_id = ? AND idx = ?", (given, *key))
            conn.execute("COMMIT")
        except Exception:
            conn.execute("ROLLBACK")
            raise
    return {"pts": given, "max": limit}


def live(teacher_row, lesson_id):
    """Учителю во время урока: по каждому заданию — сколько ответили и сколько верно,
    по каждому ученику — что он ответил. Для выбора из вариантов — сколько выбрали каждый вариант."""
    row = _get(lesson_id)
    _check_access(teacher_row, row)
    questions = _questions(row)
    with connect() as conn:
        students = conn.execute("SELECT id, surname, name FROM users WHERE role = ? AND cls = ?", (STUDENT, row["cls"])).fetchall()
        answers = {}
        for a in conn.execute("SELECT user_id, idx, choice, correct, answer, mistakes FROM lesson_answers WHERE lesson_id = ?", (lesson_id,)):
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
                marks.append({"state": "ok" if a["correct"] else "bad", "mistakes": a["mistakes"] or 0,
                              "answer": a["answer"] if q["type"] == "number" else q["options"][a["choice"]]})
        rows.append({"student": f"{s['surname']} {s['name']}", "marks": marks,
                     "answered": sum(1 for i, a in mine.items() if i < len(questions) and closed(a, questions[i]))})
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
