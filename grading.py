"""Оценки 2–5 за домашние задания и уроки.

Оценка ставится двумя способами:
- автоматически — по проценту выполнения и порогам учителя (по умолчанию 5 — от 85%, 4 — от 65%,
  3 — от 45%, ниже — 2). Учитель меняет пороги в «Настройках»;
- вручную — учитель ставит оценку в «Проверке», и она заменяет автоматическую.

Автоматическая оценка появляется, только когда работа закончена:
- ДЗ — все задания сделаны или срок сдачи прошёл (и нет ответов, ждущих проверки);
- урок — ученик ответил на все задания.
У ДЗ без заданий (только описание) автоматической оценки нет — только ручная.
Пороги берутся у того учителя, который выдал ДЗ или создал урок.
"""


import accounts
from accounts import AccountError, STUDENT
from clock import now_iso
from db import connect

DEFAULT_SCALE = (85, 65, 45)   # от скольки процентов 5, 4, 3
KINDS = ("hw", "lesson")


# ---------- Пороги ----------

def scale(teacher_id):
    with connect() as conn:
        row = conn.execute("SELECT t5, t4, t3 FROM grade_scales WHERE teacher_id = ?", (teacher_id,)).fetchone()
    return tuple(row) if row else DEFAULT_SCALE


def set_scale(teacher_id, t5, t4, t3):
    try:
        t5, t4, t3 = int(t5), int(t4), int(t3)
    except (TypeError, ValueError):
        raise AccountError("Пороги — целые числа от 1 до 100.")
    if not 100 >= t5 > t4 > t3 >= 1:
        raise AccountError("Пороги должны идти по убыванию: для «5» больше, чем для «4», для «4» больше, чем для «3».")
    with connect() as conn:
        conn.execute("INSERT INTO grade_scales VALUES (?, ?, ?, ?) ON CONFLICT(teacher_id) DO UPDATE SET "
                     "t5 = excluded.t5, t4 = excluded.t4, t3 = excluded.t3", (teacher_id, t5, t4, t3))
    return {"t5": t5, "t4": t4, "t3": t3}


def from_percent(pct, sc=DEFAULT_SCALE):
    t5, t4, t3 = sc
    return 5 if pct >= t5 else 4 if pct >= t4 else 3 if pct >= t3 else 2


# ---------- Ручные оценки ----------

def manual(conn, kind, item_id, student_id):
    row = conn.execute("SELECT grade FROM grades WHERE kind = ? AND item_id = ? AND student_id = ?",
                       (kind, item_id, student_id)).fetchone()
    return row["grade"] if row else None


def manual_map(conn, kind, item_ids):
    """{(item_id, student_id): оценка} для нескольких ДЗ или уроков сразу."""
    if not item_ids:
        return {}
    marks = ",".join("?" * len(item_ids))
    return {(r["item_id"], r["student_id"]): r["grade"] for r in conn.execute(
        f"SELECT item_id, student_id, grade FROM grades WHERE kind = ? AND item_id IN ({marks})", (kind, *item_ids))}


def set_grade(teacher_row, kind, item_id, student_id, grade):
    """Учитель ставит оценку (2–5) или убирает её (None) — тогда снова действует автоматическая."""
    if kind not in KINDS:
        raise AccountError("Неизвестный вид работы.")
    table = "homework" if kind == "hw" else "lessons"
    with connect() as conn:
        item = conn.execute(f"SELECT * FROM {table} WHERE id = ?", (item_id,)).fetchone()
        if item is None or not accounts.teaches(teacher_row["id"], item["cls"]):
            raise AccountError("Работа не найдена среди ваших классов.")
        st = conn.execute("SELECT * FROM users WHERE id = ? AND role = ?", (student_id, STUDENT)).fetchone()
        if st is None or st["cls"] != item["cls"] or (kind == "hw" and item["student_id"] not in (None, student_id)):
            raise AccountError("Этот ученик не получал эту работу.")
        if grade in (None, "", 0):
            conn.execute("DELETE FROM grades WHERE kind = ? AND item_id = ? AND student_id = ?", (kind, item_id, student_id))
            return None
        try:
            grade = int(grade)
        except (TypeError, ValueError):
            raise AccountError("Оценка — от 2 до 5.")
        if grade not in (2, 3, 4, 5):
            raise AccountError("Оценка — от 2 до 5.")
        conn.execute("INSERT INTO grades VALUES (?, ?, ?, ?, ?, ?) ON CONFLICT(kind, item_id, student_id) DO UPDATE SET "
                     "grade = excluded.grade, set_by = excluded.set_by, at = excluded.at",
                     (kind, item_id, student_id, grade, teacher_row["id"], now_iso()))
    return grade


# ---------- Итоговая оценка за работу ----------

def resolve(manual_grade, pct, finished, sc):
    """{"grade": 2–5 или None, "manual": поставил ли учитель сам}."""
    if manual_grade:
        return {"grade": manual_grade, "manual": True}
    if finished and pct is not None:
        return {"grade": from_percent(pct, sc), "manual": False}
    return {"grade": None, "manual": False}


def homework_grade(score, limit, pending, overdue, manual_grade, sc, finished=False, returned=0):
    """score из limit — набранные баллы (wallet.homework_score).
    Оценка появляется, когда ученик завершил ДЗ и учитель проверил всё (или когда прошёл срок)."""
    ready = limit > 0 and pending == 0 and (score >= limit or overdue or (finished and not returned))
    return resolve(manual_grade, round(score / limit * 100) if limit else None, ready, sc)


def lesson_grade(status, manual_grade, sc):
    """status — как в lessons._status: answered, points, max, total, done, pending. Процент — доля набранных баллов.
    Пока развёрнутый ответ ждёт учителя (pending), оценки нет."""
    if not status["total"]:
        return resolve(manual_grade, None, False, sc)
    pct = round(status["points"] / status["max"] * 100) if status["max"] else round(status["answered"] / status["total"] * 100)
    return resolve(manual_grade, pct, status["done"] and not status["pending"], sc)


def average(grades):
    marks = [g for g in grades if g]
    return round(sum(marks) / len(marks), 2) if marks else None
