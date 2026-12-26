"""Раздел «Календарь»: сроки домашних заданий и уроки на месяц.

- Ученик видит свои ДЗ на день сдачи (с личным сроком, если учитель продлил) и уроки
  на их день. У каждого ДЗ — сколько решено, сделано ли, просрочено ли.
- Родитель видит то же самое для своего ребёнка (только чтение).
- Учитель видит ДЗ и уроки своих классов (все или один класс): сколько учеников сделали
  и сколько ответов ждут проверки.
Отдельно — файл .ics с ближайшими сроками, чтобы добавить их в календарь телефона.
"""

import json
from datetime import date, datetime, timedelta, timezone

import accounts
import checking
from accounts import AccountError, MOSCOW, STUDENT, TEACHER
from db import connect

ICS_DAYS = 60  # в файл для телефона — сроки на два месяца вперёд


def _today():
    return datetime.now(MOSCOW).date()


def _month(text):
    """'2026-12' → (первый день, первый день следующего месяца). Пусто — текущий месяц."""
    try:
        first = date.fromisoformat(f"{text}-01") if text else _today().replace(day=1)
    except ValueError:
        raise AccountError("Неверный месяц.") from None
    if not 2000 <= first.year <= 2100:
        raise AccountError("Неверный месяц.")
    nxt = (first.replace(day=28) + timedelta(days=4)).replace(day=1)
    return first, nxt


def _in(day, first, nxt):
    try:
        return first <= date.fromisoformat(day[:10]) < nxt
    except (TypeError, ValueError):
        return False


def _student_events(student, first, nxt):
    today = _today()
    events = []
    with connect() as conn:
        rows = conn.execute("SELECT * FROM homework WHERE cls = ? AND (student_id IS NULL OR student_id = ?)",
                            (student["cls"], student["id"])).fetchall()
        for hw in rows:
            due, _ = accounts.personal_due(conn, hw, student["id"])
            if not due or not _in(due, first, nxt):
                continue
            st = checking._student_state(conn, hw, student["id"], json.loads(hw["tasks"]), today)
            events.append({"kind": "hw", "id": hw["id"], "day": due, "title": hw["title"], "subject": hw["subject"] or "",
                           "solved": st["done"], "answered": st["answered"], "finished": st["finished"], "total": st["total"], "pending": st["pending"], "status": st["status"],
                           "extended": st["extended"], "personal": hw["student_id"] is not None, "grade": st["grade"]})
        for ls in conn.execute("SELECT id, title, subject, day, created FROM lessons WHERE cls = ?", (student["cls"],)):
            day = ls["day"] or ls["created"][:10]
            if _in(day, first, nxt):
                events.append({"kind": "lesson", "id": ls["id"], "day": day, "title": ls["title"], "subject": ls["subject"] or ""})
    return events


def _teacher_events(teacher, cls, first, nxt):
    classes = accounts.teacher_classes(teacher["id"])
    if cls:
        if not accounts.teaches(teacher["id"], cls):
            raise AccountError("Этот класс не закреплён за вами.")
        classes = [accounts.normalize_class(cls)]
    if not classes:
        return []
    today = _today()
    marks = ",".join("?" * len(classes))
    events = []
    with connect() as conn:
        for hw in conn.execute(f"SELECT * FROM homework WHERE cls IN ({marks}) AND due IS NOT NULL", tuple(classes)).fetchall():
            if not _in(hw["due"], first, nxt):
                continue
            tasks = json.loads(hw["tasks"])
            states = [checking._student_state(conn, hw, s["id"], tasks, today) for s in checking._students_for(conn, hw)]
            who = None
            if hw["student_id"]:
                st = accounts.get_user(hw["student_id"])
                who = f"{st['surname']} {st['name']}" if st else "?"
            events.append({"kind": "hw", "id": hw["id"], "day": hw["due"], "title": hw["title"], "subject": hw["subject"] or "",
                           "cls": hw["cls"], "students": len(states), "for_student": who,
                           "done": sum(1 for x in states if x["status"] in ("done", "done_late")),
                           "pending": sum(x["pending"] for x in states), "mine": hw["created_by"] == teacher["id"]})
        for ls in conn.execute(f"SELECT id, title, subject, day, created, cls FROM lessons WHERE cls IN ({marks})", tuple(classes)):
            day = ls["day"] or ls["created"][:10]
            if _in(day, first, nxt):
                events.append({"kind": "lesson", "id": ls["id"], "day": day, "title": ls["title"],
                               "subject": ls["subject"] or "", "cls": ls["cls"]})
    return events


def _child_of(parent, child_id):
    import parents
    kids = parents.children(parent)
    if not kids:
        raise AccountError("Ребёнок ещё не привязан. Попросите у него код в «Профиле».")
    if child_id:
        return parents._child(parent, int(child_id)), kids
    return accounts.get_user(kids[0]["id"]), kids


def month(user, month_text=None, cls=None, child_id=None):
    first, nxt = _month(month_text)
    result = {"month": first.isoformat()[:7], "today": _today().isoformat()}
    if user["role"] == STUDENT:
        events = _student_events(user, first, nxt)
    elif user["role"] == TEACHER:
        events = _teacher_events(user, cls, first, nxt)
        result.update(classes=accounts.teacher_classes(user["id"]), cls=cls or "")
    else:
        child, kids = _child_of(user, child_id)
        events = _student_events(child, first, nxt)
        result.update(children=kids, child=child["id"])
    order = {"lesson": 0, "hw": 1}
    events.sort(key=lambda e: (e["day"], order[e["kind"]], e.get("cls", ""), e["title"].lower()))
    days = {}
    for e in events:
        days.setdefault(e["day"][:10], []).append(e)
    result["days"] = days
    return result


# ---------- Файл для календаря телефона ----------

def _ics_text(text):
    return str(text).replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace("\n", "\\n")


def ics(user, child_id=None, cls=None):
    """Ближайшие сроки ДЗ в формате .ics (Календарь на iPhone, Google Календарь, Outlook)."""
    today = _today()
    end = today + timedelta(days=ICS_DAYS)
    if user["role"] == STUDENT:
        who = None
        raw = _student_events(user, today, end)
    elif user["role"] == TEACHER:
        who = None
        raw = _teacher_events(user, cls, today, end)
    else:
        child, _ = _child_of(user, child_id)
        who = f"{child['name']}: "
        raw = _student_events(child, today, end)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//Vektor uspeha//Calendar//RU", "CALSCALE:GREGORIAN",
             "X-WR-CALNAME:Вектор успеха — сроки ДЗ"]
    for e in raw:
        if e["kind"] != "hw":
            continue
        if user["role"] != TEACHER and e["status"] in ("done", "done_late"):
            continue  # сделанное в телефон не нужно
        d = date.fromisoformat(e["day"][:10])
        subj = f" ({e['subject']})" if e["subject"] else ""
        cls_part = f" — {e['cls']}" if e.get("cls") else ""
        lines += ["BEGIN:VEVENT", f"UID:vektor-hw-{e['id']}-{user['id']}@vektor", f"DTSTAMP:{stamp}",
                  f"DTSTART;VALUE=DATE:{d:%Y%m%d}", f"DTEND;VALUE=DATE:{d + timedelta(days=1):%Y%m%d}",
                  f"SUMMARY:{_ics_text((who or '') + 'Срок ДЗ «' + e['title'] + '»' + subj + cls_part)}",
                  "BEGIN:VALARM", "TRIGGER:-PT15H", "ACTION:DISPLAY", f"DESCRIPTION:{_ics_text('Завтра срок ДЗ «' + e['title'] + '»')}",
                  "END:VALARM", "END:VEVENT"]
    lines.append("END:VCALENDAR")
    return "".join(_fold(x) + "\r\n" for x in lines)


def _fold(line):
    """Строки .ics не длиннее 75 байт: длинные переносятся (продолжение начинается с пробела)."""
    out, cur = [], ""
    for ch in line:
        if len((cur + ch).encode()) > (75 if not out else 74):
            out.append(cur)
            cur = ""
        cur += ch
    out.append(cur)
    return "\r\n ".join(out)
