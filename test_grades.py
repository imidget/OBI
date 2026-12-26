"""Проверка оценок 2–5: python test_grades.py (на временной базе)."""

import io
import os
import tempfile
from datetime import datetime, timedelta

os.environ["DB_FILE"] = os.path.join(tempfile.mkdtemp(), "test.db")
os.environ["TEACHER_INVITE_CODE"] = "code-1"
os.environ["OPERATOR_PASSWORD"] = "test-password-123"
os.environ["PHOTO_DIR"] = tempfile.mkdtemp()

import server  # noqa: E402
from testkit import hand_in, save  # noqa: E402
import grading  # noqa: E402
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


teacher, other, ilya, anya, mom = (client(f"10.13.0.{i}") for i in range(1, 6))
teacher.post("/api/register", json={"role": "teacher", "subjects": "Алгебра", "surname": "Иванова", "name": "Мария", "pw": "x" * 12, "code": "code-1"})
other.post("/api/register", json={"role": "teacher", "subjects": "Физика", "surname": "Ли", "name": "Анна", "pw": "y" * 12, "code": "code-1"})
teacher.post("/api/classes", json={"cls": "9А"})
other.post("/api/classes", json={"cls": "11В"})
ilya.post("/api/register", json={"role": "student", "surname": "Петров", "name": "Илья", "cls": "9А", "pw": "pass123"})
anya.post("/api/register", json={"role": "student", "surname": "Агапова", "name": "Аня", "cls": "9А", "pw": "pass123"})
ilya_id = ilya.get("/api/me").get_json()["user"]["id"]
anya_id = anya.get("/api/me").get_json()["user"]["id"]
today = datetime.now(MOSCOW).date()
D = lambda n: (today + timedelta(days=n)).isoformat()
T = lambda n: [{"q": str(i), "a": str(i)} for i in range(n)]

# ---------- Пороги ----------
check("по умолчанию: 5 — от 85%, 4 — от 65%, 3 — от 45%", [grading.from_percent(p) for p in (100, 85, 84, 65, 64, 45, 44, 0)] == [5, 5, 4, 4, 3, 3, 2, 2])
s = teacher.get("/api/grades/scale").get_json()
check("учитель видит свои пороги", s["scale"] == {"t5": 85, "t4": 65, "t3": 45})
check("пороги не по убыванию — отказ", teacher.post("/api/grades/scale", json={"t5": 60, "t4": 70, "t3": 40}).status_code == 400)
check("пороги вне 1–100 — отказ", teacher.post("/api/grades/scale", json={"t5": 120, "t4": 70, "t3": 40}).status_code == 400)
check("ученик пороги не меняет", ilya.post("/api/grades/scale", json={"t5": 90, "t4": 70, "t3": 50}).status_code == 403)

# ---------- Автоматическая оценка за ДЗ ----------
teacher.post("/api/homework", json={"cls": "9А", "title": "Готово", "due": D(5), "tasks": T(4)})
teacher.post("/api/homework", json={"cls": "9А", "title": "Просрочено", "due": D(5), "tasks": T(4)})
teacher.post("/api/homework", json={"cls": "9А", "title": "Идёт", "due": D(5), "tasks": T(4)})
teacher.post("/api/homework", json={"cls": "9А", "title": "Эссе", "due": D(-1), "tasks": [{"q": "Опишите", "type": "text"}]})
teacher.post("/api/homework", json={"cls": "9А", "title": "Прочитать", "due": D(-1), "text": "Параграф 5"})
hw = {h["title"]: h["id"] for h in ilya.get("/api/homework").get_json()["homework"]}
hand_in(ilya, hw["Готово"], "0", "1", "2", "3")
hand_in(ilya, hw["Просрочено"], "0", "1", "2", "не знаю")
teacher.post(f"/api/homework/{hw['Просрочено']}/edit", json={"due": D(-2)})  # Илья сдал вовремя, потом срок прошёл
save(ilya, hw["Идёт"], 0, "0")
hand_in(ilya, hw["Эссе"], "Текст")
g = {h["title"]: h for h in ilya.get("/api/homework").get_json()["homework"]}
check("всё сделано — 5", g["Готово"]["grade"] == 5 and not g["Готово"]["grade_manual"], g["Готово"])
check("срок прошёл, сделано 3 из 4 (75%) — 4", g["Просрочено"]["grade"] == 4, g["Просрочено"])
check("срок не прошёл и не доделано — оценки ещё нет", g["Идёт"]["grade"] is None)
check("ответ ждёт проверки — оценки ещё нет", g["Эссе"]["grade"] is None)
check("ДЗ без заданий — автоматической оценки нет", g["Прочитать"]["grade"] is None)
ga = {h["title"]: h for h in anya.get("/api/homework").get_json()["homework"]}
check("Аня ничего не сдала, срок прошёл — 2", ga["Просрочено"]["grade"] == 2)

# ---------- Ручная оценка ----------
check("ученик оценки не ставит", ilya.post("/api/grades", json={"kind": "hw", "item_id": hw["Идёт"], "student_id": ilya_id, "grade": 5}).status_code == 403)
check("чужой учитель — нельзя", other.post("/api/grades", json={"kind": "hw", "item_id": hw["Идёт"], "student_id": ilya_id, "grade": 5}).status_code == 400)
check("оценка 6 — нельзя", teacher.post("/api/grades", json={"kind": "hw", "item_id": hw["Идёт"], "student_id": ilya_id, "grade": 6}).status_code == 400)
check("оценка ученику из другого класса — нельзя", teacher.post("/api/grades", json={"kind": "hw", "item_id": hw["Идёт"], "student_id": 999, "grade": 4}).status_code == 400)
check("учитель ставит оценку за незаконченное ДЗ", teacher.post("/api/grades", json={"kind": "hw", "item_id": hw["Идёт"], "student_id": ilya_id, "grade": 3}).get_json()["grade"] == 3)
check("и за ДЗ без заданий", teacher.post("/api/grades", json={"kind": "hw", "item_id": hw["Прочитать"], "student_id": ilya_id, "grade": 5}).get_json()["ok"])
teacher.post("/api/grades", json={"kind": "hw", "item_id": hw["Готово"], "student_id": ilya_id, "grade": 4})
g = {h["title"]: h for h in ilya.get("/api/homework").get_json()["homework"]}
check("ручная оценка заменяет автоматическую", g["Готово"]["grade"] == 4 and g["Готово"]["grade_manual"] and g["Идёт"]["grade"] == 3, g["Готово"])
teacher.post("/api/grades", json={"kind": "hw", "item_id": hw["Готово"], "student_id": ilya_id, "grade": None})
check("убрал ручную — снова автоматическая", ilya.get("/api/homework").get_json()["homework"][-1]["grade"] in (None, 5)
      and {h["title"]: h for h in ilya.get("/api/homework").get_json()["homework"]}["Готово"]["grade"] == 5)

# ---------- Пороги учителя меняют автоматическую оценку ----------
teacher.post("/api/grades/scale", json={"t5": 95, "t4": 80, "t3": 50})
g = {h["title"]: h for h in ilya.get("/api/homework").get_json()["homework"]}
check("новые пороги: 75% теперь 3", g["Просрочено"]["grade"] == 3, g["Просрочено"])
teacher.post("/api/grades/scale", json={"t5": 85, "t4": 65, "t3": 45})

# ---------- Урок ----------
lid = teacher.post("/api/lessons", json={"cls": "9А", "title": "Проценты", "questions": [
    {"type": "number", "q": "1", "a": "1"}, {"type": "number", "q": "2", "a": "2"}, {"type": "text", "q": "Почему?"}]}).get_json()["id"]
ilya.post(f"/api/lessons/{lid}/answer", json={"idx": 0, "answer": "1"})
check("урок не пройден до конца — оценки нет", ilya.get("/api/lessons").get_json()["lessons"][0]["grade"] is None)
for _ in range(5):
    ilya.post(f"/api/lessons/{lid}/answer", json={"idx": 1, "answer": "5"})
ilya.post(f"/api/lessons/{lid}/answer", json={"idx": 2, "answer": "Потому что"})
check("развёрнутый ответ не проверен — оценки ещё нет", ilya.get("/api/lessons").get_json()["lessons"][0]["grade"] is None)
teacher.post(f"/api/lessons/{lid}/review", json={"student_id": ilya_id, "idx": 2, "points": 2})
check("урок: 5 баллов из 9 (56%) — 3", ilya.get("/api/lessons").get_json()["lessons"][0]["grade"] == 3)
teacher.post("/api/grades", json={"kind": "lesson", "item_id": lid, "student_id": ilya_id, "grade": 4})
check("ручная оценка за урок (например, за развёрнутый ответ)", ilya.get("/api/lessons").get_json()["lessons"][0]["grade"] == 4)

# ---------- Проверка, журнал, Excel, родитель ----------
st = {x["student"]: x for x in teacher.get(f"/api/check/hw/{hw['Просрочено']}").get_json()["students"]}
check("в «Проверке» видна оценка у каждого ученика", st["Петров Илья"]["grade"] == 4 and st["Агапова Аня"]["grade"] == 2, st)
w = teacher.get(f"/api/check/hw/{hw['Идёт']}/student/{ilya_id}").get_json()
check("в работе ученика — оценка, автоматическая и пороги", w["state"]["grade"] == 3 and w["state"]["manual"] and w["auto_grade"] is None
      and w["scale"] == {"t5": 85, "t4": 65, "t3": 45}, w)
gb = teacher.get(f"/api/gradebook?cls=9А&from={D(-30)}&to={D(30)}").get_json()
row = [r for r in gb["rows"] if r["student"] == "Петров Илья"][0]
cols = [c["title"] for c in gb["columns"]]
check("в журнале у ячейки есть оценка", row["cells"][cols.index("Просрочено")]["grade"] == 4)
check("ДЗ без заданий с оценкой учителя — в журнале", row["cells"][cols.index("Прочитать")]["grade"] == 5 and row["cells"][cols.index("Прочитать")]["pct"] is None)
check("средняя оценка ученика", row["avg_grade"] == round((5 + 4 + 3 + 5 + 4) / 5, 2), row["avg_grade"])
check("средняя оценка класса", gb["class_grade"] is not None)
from openpyxl import load_workbook  # noqa: E402
wb = load_workbook(io.BytesIO(teacher.get(f"/api/gradebook.xlsx?cls=9А&from={D(-30)}&to={D(30)}").data))
check("в Excel есть лист «Оценки»", wb.sheetnames == ["Журнал", "Оценки"], wb.sheetnames)
og = wb["Оценки"]
heads = [og.cell(4, i).value or "" for i in range(1, len(cols) + 3)]
irow = [r for r in range(5, 8) if og.cell(r, 1).value == "Петров Илья"][0]
check("на листе «Оценки» — числа", og.cell(irow, heads.index(next(h for h in heads if "Просрочено" in h)) + 1).value == 4, heads)
check("в главном листе столбец «Средняя оценка»", any(wb["Журнал"].cell(5, i).value == "Средняя оценка" for i in range(1, 20)))
code = parents.new_code({"id": ilya_id})["code"]
mom.post("/api/register", json={"role": "parent", "surname": "Петрова", "name": "Ольга", "pw": "mama-pass-1", "code": code})
p = mom.get(f"/api/parent/child/{ilya_id}").get_json()
check("родитель видит оценки за ДЗ и уроки", {h["title"]: h["grade"] for h in p["homework"]}["Просрочено"] == 4 and p["lessons"][0]["grade"] == 4, p["homework"])
check("родитель видит среднюю оценку за месяц", p["month_grade"] is not None)

print(f"\nИтого: {passed} PASS, {failed} FAIL")
