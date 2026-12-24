"""Проверка календаря сроков: python test_calendar.py (на временной базе)."""

import os
import tempfile
from datetime import datetime, timedelta

os.environ["DB_FILE"] = os.path.join(tempfile.mkdtemp(), "test.db")
os.environ["TEACHER_INVITE_CODE"] = "code-1"
os.environ["OPERATOR_PASSWORD"] = "test-password-123"
os.environ["PHOTO_DIR"] = tempfile.mkdtemp()
os.environ["TELEGRAM_BOT_TOKEN"] = ""

import server  # noqa: E402
import calendar_page  # noqa: E402
import parents  # noqa: E402
from accounts import MOSCOW  # noqa: E402

server.accounts.check_class_code = lambda cls, code: None  # код класса проверяет test_roster.py
server.accounts.request_teacher_class = server.accounts.add_teacher_class  # подтверждение классов проверяет test_approval.py

passed = failed = 0


def check(name, ok, detail=""):
    global passed, failed
    ok = bool(ok)
    passed += ok
    failed += not ok
    print("PASS" if ok else "FAIL", name, "" if ok else f"\n     {detail}")


def client(ip):
    c = server.app.test_client()
    c.environ_base["REMOTE_ADDR"] = ip
    return c


def cal(c, **q):
    return c.get("/api/calendar", query_string=q).get_json()


teacher, other, ilya, anya, mom, mom2, stranger = (client(f"10.16.0.{i}") for i in range(1, 8))
teacher.post("/api/register", json={"role": "teacher", "subjects": "Алгебра", "surname": "Иванова", "name": "Мария", "pw": "x" * 12, "code": "code-1"})
other.post("/api/register", json={"role": "teacher", "subjects": "Физика", "surname": "Ли", "name": "Анна", "pw": "y" * 12, "code": "code-1"})
teacher.post("/api/classes", json={"cls": "9А"})
teacher.post("/api/classes", json={"cls": "9Б"})
other.post("/api/classes", json={"cls": "10В"})
ilya.post("/api/register", json={"role": "student", "surname": "Петров", "name": "Илья", "cls": "9А", "pw": "pass123"})
anya.post("/api/register", json={"role": "student", "surname": "Агапова", "name": "Аня", "cls": "9Б", "pw": "pass123"})
ilya_id = ilya.get("/api/me").get_json()["user"]["id"]
today = datetime.now(MOSCOW).date()
D = lambda n: (today + timedelta(days=n)).isoformat()  # noqa: E731
month = today.isoformat()[:7]

teacher.post("/api/homework", json={"cls": "9А", "title": "Дроби", "due": D(2), "tasks": [{"q": "1+1", "a": "2"}, {"q": "2+2", "a": "4"}]})
teacher.post("/api/homework", json={"cls": "9А", "title": "Старое", "due": D(-3), "tasks": [{"q": "3+3", "a": "6"}]})
teacher.post("/api/homework", json={"cls": "9А", "title": "Без срока", "tasks": [{"q": "4+4", "a": "8"}]})
teacher.post("/api/homework", json={"cls": "9Б", "title": "Углы", "due": D(1), "tasks": [{"q": "5+5", "a": "10"}]})
teacher.post("/api/homework", json={"cls": "9А", "title": "Далеко", "due": D(45), "tasks": [{"q": "6+6", "a": "12"}]})
teacher.post("/api/lessons", json={"cls": "9А", "title": "Проценты", "day": D(0), "questions": [{"type": "number", "q": "1", "a": "1"}]})
hws = {h["title"]: h["id"] for h in ilya.get("/api/homework").get_json()["homework"]}
ilya.post("/api/homework/check", json={"hw_id": hws["Дроби"], "idx": 0, "answer": "2"})


def events(r):
    return [e for day in r["days"].values() for e in day]


# ---------- Ученик ----------
r = cal(ilya)
check("по умолчанию — текущий месяц, сегодняшняя дата", r["ok"] and r["month"] == month and r["today"] == today.isoformat(), r)
ev = {e["title"]: e for e in events(r) if e["kind"] == "hw"}
in_month = lambda n: D(n)[:7] == month  # noqa: E731
check("ДЗ стоит на дне срока", (not in_month(2)) or r["days"][D(2)][0]["title"] == "Дроби", r["days"])
check("ДЗ без срока в календаре нет", "Без срока" not in ev)
check("ДЗ другого класса не видно", "Углы" not in ev)
if in_month(2):
    check("у ДЗ — сколько решено", ev["Дроби"]["solved"] == 1 and ev["Дроби"]["total"] == 2, ev["Дроби"])
if in_month(-3):
    check("прошедший срок с несделанным — «просрочено»", ev["Старое"]["status"] == "missed", ev["Старое"])
lesson_days = [d for d, es in r["days"].items() if any(e["kind"] == "lesson" for e in es)]
check("урок стоит на своём дне", lesson_days == [today.isoformat()], lesson_days)
check("в один день урок раньше ДЗ", all(es[0]["kind"] == "lesson" for es in r["days"].values() if any(e["kind"] == "lesson" for e in es)))

# соседние месяцы
nxt = calendar_page._month(month)[1].isoformat()[:7]
r2 = cal(ilya, month=nxt)
check("следующий месяц открывается", r2["ok"] and r2["month"] == nxt)
all_titles = {e["title"] for e in events(r) + events(r2) + events(cal(ilya, month=calendar_page._month(nxt)[1].isoformat()[:7]))}
check("ДЗ через полтора месяца — в своём месяце", "Далеко" in all_titles)
check("неверный месяц — понятная ошибка", ilya.get("/api/calendar?month=2026-13").status_code == 400
      and ilya.get("/api/calendar?month=abc").status_code == 400)

# продление срока лично ученику — в календаре личный срок
r_ext = teacher.post(f"/api/homework/{hws['Дроби']}/extend", json={"student_id": ilya_id, "due": D(9)}).get_json()
assert r_ext["ok"], r_ext
ev = {e["title"]: e for e in events(cal(ilya)) + events(cal(ilya, month=nxt))}
check("продлённый срок: ДЗ переехало на новый день и помечено", ev["Дроби"]["day"] == D(9) and ev["Дроби"]["extended"], ev["Дроби"])

# ---------- Учитель ----------
r = cal(teacher)
ev = events(r)
check("учитель видит ДЗ всех своих классов", {e["cls"] for e in ev if e["kind"] == "hw" and e["day"][:7] == month} >= ({"9Б"} if in_month(1) else set())
      and r["classes"] == ["9А", "9Б"], r)
if in_month(2):
    dr = next(e for e in ev if e["title"] == "Дроби")
    check("у ДЗ — сколько сделали и сколько в классе", dr["students"] == 1 and dr["done"] == 0, dr)
    check("учитель видит общий срок ДЗ, а не продлённый", dr["day"] == D(2))
r = cal(teacher, cls="9Б")
check("фильтр по классу", all(e["cls"] == "9Б" for e in events(r)) and r["cls"] == "9Б")
check("чужой класс — отказ", teacher.get("/api/calendar?cls=10В").status_code == 400)
check("другой учитель не видит ДЗ чужих классов", not any(e.get("cls") in ("9А", "9Б") for e in events(cal(other))))

# ---------- Родитель ----------
check("родитель регистрируется по коду ребёнка", mom.post("/api/register", json={"role": "parent", "surname": "Петрова", "name": "Ольга", "pw": "mama-pass-1",
      "code": parents.new_code({"id": ilya_id})["code"]}).status_code == 200)
r = cal(mom)
check("родитель видит календарь ребёнка", r["ok"] and r["child"] == ilya_id and len(r["children"]) == 1
      and {e["title"] for e in events(r)} == {e["title"] for e in events(cal(ilya))}, r)
anya_id = anya.get("/api/me").get_json()["user"]["id"]
check("родитель не видит чужого ребёнка", mom.get(f"/api/calendar?child={anya_id}").status_code == 400)

# ---------- Файл для телефона ----------
res = ilya.get("/api/calendar.ics")
text = res.get_data(as_text=True)
check("файл .ics скачивается", res.status_code == 200 and res.mimetype == "text/calendar" and "attachment" in res.headers["Content-Disposition"])
check("в файле — календарь с событиями", text.startswith("BEGIN:VCALENDAR") and text.rstrip().endswith("END:VCALENDAR") and "BEGIN:VEVENT" in text)
check("в файле — будущие сроки, без прошедших", "Дроби" in text and "Старое" not in text and "Далеко" in text)
check("в файле нет уроков", "Проценты" not in text)
check("напоминание накануне", "TRIGGER:-PT15H" in text)
check("строки не длиннее 75 байт", all(len(line.encode()) <= 75 for line in text.split("\r\n")))
check("строки разделены CRLF", "\r\n" in text and "\n" not in text.replace("\r\n", ""))
ilya.post("/api/homework/check", json={"hw_id": hws["Далеко"], "idx": 0, "answer": "12"})
check("сделанное ДЗ в файл не попадает", "Далеко" not in ilya.get("/api/calendar.ics").get_data(as_text=True))
check("родителю — файл ребёнка с его именем", "Илья: Срок ДЗ" in mom.get("/api/calendar.ics").get_data(as_text=True).replace("\r\n ", ""))
check("учителю — файл со сроками его классов", "9Б" in teacher.get("/api/calendar.ics").get_data(as_text=True).replace("\r\n ", ""))
check("без входа — нельзя", stranger.get("/api/calendar").status_code == 401 and stranger.get("/api/calendar.ics").status_code == 401)
check("спецсимволы в названии экранируются", calendar_page._ics_text("a,b;c\\d\ne") == "a\\,b\\;c\\\\d\\ne")

print(f"\nИтого: {passed} PASS, {failed} FAIL")
