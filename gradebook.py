"""Журнал успеваемости для учителя: ученики класса × домашние задания и уроки за период.

Что попадает в период:
- домашнее задание — по сроку сдачи (если срока нет — по дню, когда выдано);
- урок — по дате урока (если даты нет — по дню создания).

Ячейка — сколько процентов заданий сделано:
- ДЗ: решённые задания + принятые учителем развёрнутые ответы. Ответы «на проверке» показываются
  отдельно и в процент не входят, пока учитель их не примет. «Опоздал» — хотя бы одно задание
  сдано после срока (за него меньше баллов). «Не сдано» — срок прошёл, а задание не сделано.
- Урок: верные ответы из проверяемых автоматически; если в уроке только развёрнутые ответы —
  процент отвеченных.
Личное ДЗ другого ученика и ДЗ без заданий (только описание) — «—», в итог не входят.
Итог ученика — общий процент: всё сделанное / все задания за период.

Выгрузка в Excel — функция xlsx(): цветные ячейки, легенда, закреплённая шапка.
"""

import io
import json
import re
from datetime import date, datetime, timedelta

import accounts
import grading
import lessons
import wallet
from accounts import AccountError, MOSCOW, STUDENT
from db import connect

MAX_DAYS = 400


def _period(date_from, date_to):
    try:
        d1 = date.fromisoformat(date_from) if date_from else None
        d2 = date.fromisoformat(date_to) if date_to else None
    except ValueError:
        raise AccountError("Неверная дата периода.")
    today = datetime.now(MOSCOW).date()
    d2 = d2 or today
    d1 = d1 or (d2 - timedelta(days=30))
    if d1 > d2:
        raise AccountError("Начало периода позже конца.")
    if (d2 - d1).days > MAX_DAYS:
        raise AccountError("Период не больше 400 дней.")
    return d1, d2


NO_SUBJECT = "__none__"   # фильтр «Без предмета»: ДЗ и уроки, выданные до появления предметов


def build(teacher_row, cls, date_from=None, date_to=None, subject=None):
    """subject: пусто — все предметы, NO_SUBJECT — без предмета, иначе — один предмет."""
    if not accounts.teaches(teacher_row["id"], cls or ""):
        raise AccountError("Этот класс не закреплён за вами.")
    return _compute(accounts.normalize_class(cls), *_period(date_from, date_to), subject=subject or None)


def for_student(student_row, date_from=None, date_to=None):
    """Строка журнала одного ученика (для страницы родителя): итог и проценты по заданиям."""
    data = _compute(student_row["cls"], *_period(date_from, date_to))
    row = next((r for r in data["rows"] if r["id"] == student_row["id"]), None)
    if row is None:
        return {"total_pct": None, "avg_grade": None, "items": []}
    items = [{"kind": c["kind"], "title": c["title"], "day": c["day"], **cell}
             for c, cell in zip(data["columns"], row["cells"]) if cell is not None]
    return {"total_pct": row["total_pct"], "avg_grade": row["avg_grade"], "items": items}


def _compute(cls, d1, d2, subject=None):
    today = datetime.now(MOSCOW).date()
    in_period = lambda day: d1.isoformat() <= day <= d2.isoformat()
    wanted = (lambda s: True) if subject is None else (lambda s: (s or "") == ("" if subject == NO_SUBJECT else subject))

    with connect() as conn:
        students = conn.execute("SELECT id, surname, name FROM users WHERE role = ? AND cls = ?", (STUDENT, cls)).fetchall()
        students = sorted(students, key=lambda s: (s["surname"].lower(), s["name"].lower()))
        all_hw = conn.execute("SELECT * FROM homework WHERE cls = ?", (cls,)).fetchall()
        all_lessons = conn.execute("SELECT * FROM lessons WHERE cls = ?", (cls,)).fetchall()
        # какие предметы вообще есть в классе — для выбора в журнале
        present = {r["subject"] or "" for r in list(all_hw) + list(all_lessons)}
        subjects = sorted(s for s in present if s) + ([NO_SUBJECT] if "" in present else [])
        hws = [h for h in all_hw if in_period(h["due"] or h["created"][:10]) and wanted(h["subject"])]
        lessons_ = [l for l in all_lessons if in_period(l["day"] or l["created"][:10]) and wanted(l["subject"])]

        columns = []
        for h in hws:
            columns.append({"kind": "hw", "id": h["id"], "title": h["title"], "subject": h["subject"] or "", "day": h["due"] or h["created"][:10],
                            "due": h["due"], "personal": bool(h["student_id"]), "tasks": len(json.loads(h["tasks"]))})
        for l in lessons_:
            columns.append({"kind": "lesson", "id": l["id"], "title": l["title"], "subject": l["subject"] or "",
                            "day": l["day"] or l["created"][:10]})
        columns.sort(key=lambda c: (c["day"], c["kind"], c["id"]))

        solved = {}
        for r in conn.execute("SELECT s.user_id, s.hw_id, s.idx, s.pts, s.max_pts FROM solved s JOIN users u ON u.id = s.user_id WHERE u.cls = ?", (cls,)):
            solved.setdefault((r["user_id"], r["hw_id"]), {})[r["idx"]] = (r["pts"], r["max_pts"])
        pending = {}
        for r in conn.execute("SELECT user_id, hw_id FROM submissions WHERE status = 'pending'"):
            pending[(r["user_id"], r["hw_id"])] = pending.get((r["user_id"], r["hw_id"]), 0) + 1
        returned = {}
        for r in conn.execute("SELECT user_id, hw_id FROM submissions WHERE status = 'returned'"):
            returned[(r["user_id"], r["hw_id"])] = returned.get((r["user_id"], r["hw_id"]), 0) + 1
        finished = {(r["user_id"], r["hw_id"]): r["at"] for r in conn.execute("SELECT * FROM hw_finished")}
        lesson_ans = {}
        for r in conn.execute("SELECT user_id, lesson_id, idx, correct, mistakes, pts FROM lesson_answers"):
            lesson_ans.setdefault((r["user_id"], r["lesson_id"]), []).append(r)
        hw_rows = {h["id"]: h for h in hws}
        lesson_rows = {l["id"]: l for l in lessons_}
        lesson_qs = {l["id"]: [{**q, "type": q.get("type") or "choice"} for q in json.loads(l["questions"])] for l in lessons_}
        # оценки: ручные — из базы, автоматические — по порогам учителя, выдавшего работу
        manual_hw = grading.manual_map(conn, "hw", list(hw_rows))
        manual_ls = grading.manual_map(conn, "lesson", list(lesson_rows))
        scales = {}
        sc_of = lambda tid: scales.setdefault(tid, grading.scale(tid))  # noqa: E731

        rows = []
        for s in students:
            cells, got, need = [], 0, 0
            for c in columns:
                if c["kind"] == "hw":
                    h = hw_rows[c["id"]]
                    if h["student_id"] and h["student_id"] != s["id"]:
                        cells.append(None)
                        continue
                    mg = manual_hw.get((c["id"], s["id"]))
                    if c["tasks"] == 0:  # ДЗ без заданий: только ручная оценка, если учитель её поставил
                        cells.append({"done": 0, "total": 0, "pct": None, "grade": mg, "manual": True} if mg else None)
                        continue
                    pts = solved.get((s["id"], c["id"]), {})
                    score, limit = wallet.homework_score(json.loads(h["tasks"]), pts)
                    done, total = min(len(pts), c["tasks"]), c["tasks"]
                    due, _ = accounts.personal_due(conn, h, s["id"])
                    at = finished.get((s["id"], c["id"]))
                    cell = {"done": done, "total": total, "points": score, "max": limit, "pct": round(score / limit * 100),
                            "late": any(m is None and p < 10 for p, m in pts.values()) or bool(due and (at or "")[:10] > due),
                            "pending": pending.get((s["id"], c["id"]), 0),
                            "missed": bool(due) and date.fromisoformat(due) < today and done < total and not at}
                    cell.update(grading.homework_grade(score, limit, cell["pending"], bool(due) and date.fromisoformat(due) < today,
                                                       mg, sc_of(h["created_by"]), bool(at), returned.get((s["id"], c["id"]), 0)))
                else:
                    qs = lesson_qs[c["id"]]
                    tried = lesson_ans.get((s["id"], c["id"]), [])
                    answers = [a for a in tried if a["idx"] < len(qs) and lessons.closed(a, qs[a["idx"]])]
                    graded = [i for i, q in enumerate(qs) if q["type"] != "text"]
                    # урок считается по баллам: 3 за задачу с первого раза, 2 или 1 — после ошибок; развёрнутый ответ — сколько поставил учитель
                    got_pts, max_pts = sum(lessons.points(a, qs[a["idx"]]) for a in answers), lessons.max_points(qs)
                    waiting = sum(lessons.waits(a, qs[a["idx"]]) for a in answers)
                    if graded:
                        done, total = sum(a["correct"] for a in answers if a["idx"] in graded), len(graded)
                    else:
                        done, total = len(answers), len(qs)
                    if not total:
                        cells.append(None)
                        continue
                    cell = {"done": done, "total": total, "pct": round(got_pts / max_pts * 100) if max_pts else round(done / total * 100),
                            "points": got_pts, "max": max_pts, "pending": waiting, "answered": len(answers), "questions": len(qs), "absent": not tried}
                    status = {"answered": len(answers), "total": len(qs), "points": got_pts, "max": max_pts, "pending": waiting, "done": len(answers) >= len(qs)}
                    cell.update(grading.lesson_grade(status, manual_ls.get((c["id"], s["id"])), sc_of(lesson_rows[c["id"]]["created_by"])))
                # итог — набранные баллы от возможных; старый урок без баллов весит как обычные задачи
                got += cell["points"] if cell["max"] else cell["done"] * wallet.TASK_POINTS
                need += cell["max"] or cell["total"] * wallet.TASK_POINTS
                cells.append(cell)
            rows.append({"id": s["id"], "student": f"{s['surname']} {s['name']}", "cells": cells,
                         "total_pct": round(got / need * 100) if need else None,
                         "avg_grade": grading.average(c.get("grade") for c in cells if c)})

    averages = []
    for i in range(len(columns)):
        vals = [r["cells"][i]["pct"] for r in rows if r["cells"][i] is not None and r["cells"][i]["pct"] is not None]
        averages.append(round(sum(vals) / len(vals)) if vals else None)
    totals = [r["total_pct"] for r in rows if r["total_pct"] is not None]
    return {"cls": cls, "from": d1.isoformat(), "to": d2.isoformat(), "subject": subject or "", "subjects": subjects,
            "columns": columns, "rows": rows,
            "averages": averages, "class_pct": round(sum(totals) / len(totals)) if totals else None,
            "class_grade": grading.average(r["avg_grade"] for r in rows)}


# ---------- Excel ----------

def _fmt(d):
    return date.fromisoformat(d).strftime("%d.%m.%Y")


def xlsx(teacher_row, cls, date_from=None, date_to=None, subject=None):
    """Журнал в формате Excel. Возвращает (байты файла, имя файла)."""
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
    from openpyxl.utils import get_column_letter

    data = build(teacher_row, cls, date_from, date_to, subject)
    subj_title = "" if not data["subject"] else ("без предмета" if data["subject"] == NO_SUBJECT else data["subject"])
    wb = Workbook()
    ws = wb.active
    ws.title = "Журнал"
    teacher = " ".join(filter(None, [teacher_row["surname"], teacher_row["name"], teacher_row["patronymic"]]))

    fill = lambda hex_: PatternFill("solid", fgColor=hex_)
    GREEN, YELLOW, RED, GRAY, HEAD = fill("D9EAD3"), fill("FFF2CC"), fill("F4CCCC"), fill("EEEEEE"), fill("DDE5DC")
    thin = Side(style="thin", color="BBBBBB")
    border = Border(left=thin, right=thin, top=thin, bottom=thin)
    center = Alignment(horizontal="center", vertical="center", wrap_text=True)
    bold = Font(bold=True)

    ws["A1"] = f"Журнал успеваемости — {data['cls']}" + (f", {subj_title}" if subj_title else ", все предметы")
    ws["A1"].font = Font(bold=True, size=14)
    ws["A2"] = f"Период: {_fmt(data['from'])} — {_fmt(data['to'])}"
    ws["A3"] = f"Учитель: {teacher}. Выгружено {datetime.now(MOSCOW).strftime('%d.%m.%Y %H:%M')}"

    head = 5
    cols = data["columns"]
    ws.cell(head, 1, "Ученик")
    for i, c in enumerate(cols, start=2):
        kind = "ДЗ" if c["kind"] == "hw" else "Урок"
        extra = " (личное)" if c.get("personal") else ""
        subj = f" ({c['subject']})" if not data["subject"] and c.get("subject") else ""
        ws.cell(head, i, f"{kind}{extra}{subj}: {c['title']}\n{_fmt(c['day'])}")
    last = len(cols) + 2
    ws.cell(head, last, "Итого")
    ws.cell(head, last + 1, "Средняя оценка")
    for col in range(1, last + 2):
        cell = ws.cell(head, col)
        cell.font, cell.fill, cell.alignment, cell.border = bold, HEAD, center, border
    ws.row_dimensions[head].height = 48

    def paint(cell, pct):
        cell.fill = GREEN if pct >= 80 else YELLOW if pct >= 50 else RED

    for r_i, row in enumerate(data["rows"], start=head + 1):
        name = ws.cell(r_i, 1, row["student"])
        name.border = border
        for c_i, (col, val) in enumerate(zip(cols, row["cells"]), start=2):
            cell = ws.cell(r_i, c_i)
            cell.alignment, cell.border = center, border
            if val is None:
                cell.value, cell.fill = "—", GRAY
                continue
            if val["pct"] is None:  # ДЗ без заданий с оценкой учителя
                cell.value = f"оценка {val['grade']}"
                continue
            cell.value = val["pct"] / 100
            cell.number_format = "0%"
            paint(cell, val["pct"])
            notes = []
            if col["kind"] == "hw":
                if val.get("missed"):
                    notes.append("не сдано в срок")
                if val.get("late"):
                    notes.append("с опозданием")
                if val.get("pending"):
                    notes.append(f"на проверке: {val['pending']}")
            elif val.get("absent"):
                notes.append("не отвечал")
            elif val.get("pending"):
                notes.append(f"на проверке: {val['pending']}")
            if val.get("grade"):
                notes.insert(0, f"оценка {val['grade']}")
            if notes:
                cell.value = f"{val['pct']}% ({', '.join(notes)})"
        tot = ws.cell(r_i, last)
        tot.alignment, tot.border, tot.font = center, border, bold
        if row["total_pct"] is None:
            tot.value = "—"
        else:
            tot.value = row["total_pct"] / 100
            tot.number_format = "0%"
            paint(tot, row["total_pct"])
        g = ws.cell(r_i, last + 1, row["avg_grade"] if row["avg_grade"] is not None else "—")
        g.alignment, g.border, g.font, g.number_format = center, border, bold, "0.00"

    avg_row = head + 1 + len(data["rows"])
    ws.cell(avg_row, 1, "Среднее по классу").font = bold
    ws.cell(avg_row, 1).border = border
    for c_i, avg in enumerate(data["averages"], start=2):
        cell = ws.cell(avg_row, c_i, "—" if avg is None else avg / 100)
        cell.number_format, cell.alignment, cell.border, cell.font = "0%", center, border, bold
    cell = ws.cell(avg_row, last, "—" if data["class_pct"] is None else data["class_pct"] / 100)
    cell.number_format, cell.alignment, cell.border, cell.font = "0%", center, border, bold
    cell = ws.cell(avg_row, last + 1, "—" if data["class_grade"] is None else data["class_grade"])
    cell.number_format, cell.alignment, cell.border, cell.font = "0.00", center, border, bold

    legend = avg_row + 2
    ws.cell(legend, 1, "Обозначения:").font = bold
    for i, (f, text) in enumerate([(GREEN, "80–100% — хорошо"), (YELLOW, "50–79% — средне"), (RED, "меньше 50%"),
                                   (GRAY, "— задание не для этого ученика или без заданий")], start=1):
        ws.cell(legend + i, 1).fill = f
        ws.cell(legend + i, 2, text)
    ws.cell(legend + 6, 1, "ДЗ: процент решённых заданий (развёрнутые ответы — после того, как учитель их принял). "
                           "Урок: процент верных ответов. Итого — все сделанные задания за период / все задания. "
                           "Оценка — поставленная учителем или по порогам; оценки отдельно — на листе «Оценки».")

    ws.column_dimensions["A"].width = 28
    for col in range(2, last + 2):
        ws.column_dimensions[get_column_letter(col)].width = 18
    ws.freeze_panes = ws.cell(head + 1, 2)

    # Лист «Оценки»: только числа 2–5 — удобно переносить в школьный журнал
    wg = wb.create_sheet("Оценки")
    wg["A1"] = ws["A1"].value + " — оценки"
    wg["A1"].font = Font(bold=True, size=14)
    wg["A2"] = ws["A2"].value
    wg.cell(4, 1, "Ученик")
    for i, c in enumerate(cols, start=2):
        wg.cell(4, i, f"{'ДЗ' if c['kind'] == 'hw' else 'Урок'}: {c['title']}\n{_fmt(c['day'])}")
    wg.cell(4, len(cols) + 2, "Средняя")
    for col in range(1, len(cols) + 3):
        cell = wg.cell(4, col)
        cell.font, cell.fill, cell.alignment, cell.border = bold, HEAD, center, border
    wg.row_dimensions[4].height = 48
    for r_i, row in enumerate(data["rows"], start=5):
        wg.cell(r_i, 1, row["student"]).border = border
        for c_i, val in enumerate(row["cells"], start=2):
            cell = wg.cell(r_i, c_i, val["grade"] if val and val.get("grade") else None)
            cell.alignment, cell.border = center, border
            if val and val.get("grade"):
                cell.fill = GREEN if val["grade"] == 5 else YELLOW if val["grade"] == 4 else RED if val["grade"] == 2 else HEAD
        cell = wg.cell(r_i, len(cols) + 2, row["avg_grade"])
        cell.alignment, cell.border, cell.font, cell.number_format = center, border, bold, "0.00"
    wg.cell(len(data["rows"]) + 6, 1, "Пустая клетка — оценки пока нет: работа не закончена или срок ещё не прошёл.")
    wg.column_dimensions["A"].width = 28
    for col in range(2, len(cols) + 3):
        wg.column_dimensions[get_column_letter(col)].width = 16
    wg.freeze_panes = wg.cell(5, 2)

    buf = io.BytesIO()
    wb.save(buf)
    safe = re.sub(r"[^\w-]+", "_", subj_title).strip("_") if subj_title else ""
    name = f"Журнал_{data['cls']}{'_' + safe if safe else ''}_{data['from']}_{data['to']}.xlsx"
    return buf.getvalue(), name
