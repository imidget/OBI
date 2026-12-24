"""Проверка журнала успеваемости и выгрузки в Excel: python test_gradebook.py (на временной базе)."""

import io
import os
import tempfile
from datetime import datetime, timedelta

os.environ["DB_FILE"] = os.path.join(tempfile.mkdtemp(), "test.db")
os.environ["TEACHER_INVITE_CODE"] = "code-1"
os.environ["OPERATOR_PASSWORD"] = "test-password-123"
os.environ["PHOTO_DIR"] = tempfile.mkdtemp()

import server  # noqa: E402
from accounts import MOSCOW  # noqa: E402
from db import connect  # noqa: E402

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


teacher, other, ilya, anya = client("10.6.0.1"), client("10.6.0.2"), client("10.6.0.3"), client("10.6.0.4")
teacher.post("/api/register", json={"role": "teacher", "subjects": "Математика", "surname": "Иванова", "name": "Мария", "patronymic": "Петровна", "pw": "x" * 12, "code": "code-1"})
other.post("/api/register", json={"role": "teacher", "subjects": "Математика", "surname": "Ли", "name": "Анна", "pw": "y" * 12, "code": "code-1"})
teacher.post("/api/classes", json={"cls": "10А"})
ilya.post("/api/register", json={"role": "student", "surname": "Петров", "name": "Илья", "cls": "10А", "pw": "pass123"})
anya.post("/api/register", json={"role": "student", "surname": "Агапова", "name": "Аня", "cls": "10А", "pw": "pass123"})
ilya_id = ilya.get("/api/me").get_json()["user"]["id"]

today = datetime.now(MOSCOW).date()
D = lambda n: (today + timedelta(days=n)).isoformat()

T4 = [{"q": "1", "a": "1"}, {"q": "2", "a": "2"}, {"q": "3", "a": "3"}, {"q": "4", "a": "4"}]
teacher.post("/api/homework", json={"cls": "10А", "title": "Дроби", "due": D(3), "tasks": T4})
teacher.post("/api/homework", json={"cls": "10А", "title": "Старое", "due": D(-2), "tasks": T4[:2]})
teacher.post("/api/homework", json={"cls": "10А", "title": "Давнее", "due": D(-90), "tasks": T4[:1]})
teacher.post("/api/homework", json={"cls": "10А", "title": "Лично Илье", "due": D(5), "student_id": ilya_id, "tasks": T4[:2]})
teacher.post("/api/homework", json={"cls": "10А", "title": "Без заданий", "due": D(1), "text": "Прочитать параграф"})
teacher.post("/api/homework", json={"cls": "10А", "title": "Эссе", "due": D(4), "tasks": [{"q": "Напишите", "type": "text"}]})
hw = {h["title"]: h["id"] for h in teacher.get("/api/homework?cls=10А").get_json()["homework"]}

for i in range(3):
    ilya.post("/api/homework/check", json={"hw_id": hw["Дроби"], "idx": i, "answer": str(i + 1)})
for i in range(4):
    anya.post("/api/homework/check", json={"hw_id": hw["Дроби"], "idx": i, "answer": str(i + 1)})
anya.post("/api/homework/check", json={"hw_id": hw["Старое"], "idx": 0, "answer": "1"})  # после срока — опоздание
ilya.post("/api/homework/submit", json={"hw_id": hw["Эссе"], "idx": 0, "answer": "Текст"})

lid = teacher.post("/api/lessons", json={"cls": "10А", "title": "Урок про проценты", "day": D(0), "questions": [
    {"type": "number", "q": "5+5", "a": "10"}, {"type": "number", "q": "2*3", "a": "6"}, {"type": "text", "q": "Почему?"}]}).get_json()["id"]
ilya.post(f"/api/lessons/{lid}/answer", json={"idx": 0, "answer": "10"})
ilya.post(f"/api/lessons/{lid}/answer", json={"idx": 1, "answer": "7"})

# ---------- Доступ ----------
check("ученик журнал не видит", ilya.get("/api/gradebook?cls=10А").status_code == 403)
check("чужой учитель журнал класса не видит", other.get("/api/gradebook?cls=10А").status_code == 400)
check("неверная дата — ошибка", teacher.get("/api/gradebook?cls=10А&from=вчера").status_code == 400)
check("начало позже конца — ошибка", teacher.get(f"/api/gradebook?cls=10А&from={D(5)}&to={D(0)}").status_code == 400)

# ---------- Данные ----------
g = teacher.get(f"/api/gradebook?cls=10А&from={D(-30)}&to={D(30)}").get_json()
titles = [c["title"] for c in g["columns"]]
check("в период попали нужные ДЗ и урок, по датам", titles == ["Старое", "Урок про проценты", "Без заданий", "Дроби", "Эссе", "Лично Илье"], titles)
check("ДЗ за пределами периода не попало", "Давнее" not in titles)
check("ученики по алфавиту", [r["student"] for r in g["rows"]] == ["Агапова Аня", "Петров Илья"])
col = {t: i for i, t in enumerate(titles)}
anya_r, ilya_r = g["rows"]
c = ilya_r["cells"][col["Дроби"]]
check("Илья: Дроби 3 из 4 = 75%", c["done"] == 3 and c["total"] == 4 and c["pct"] == 75 and not c["late"] and not c["missed"], c)
check("Аня: Дроби 100%", anya_r["cells"][col["Дроби"]]["pct"] == 100)
c = anya_r["cells"][col["Старое"]]
check("Аня: старое ДЗ — с опозданием и не до конца", c["late"] and c["missed"] and c["pct"] == 50, c)
check("Илья: старое ДЗ не сдано", ilya_r["cells"][col["Старое"]]["missed"] and ilya_r["cells"][col["Старое"]]["pct"] == 0)
check("личное ДЗ у других — «—»", anya_r["cells"][col["Лично Илье"]] is None and ilya_r["cells"][col["Лично Илье"]]["pct"] == 0)
check("ДЗ без заданий — «—»", anya_r["cells"][col["Без заданий"]] is None)
c = ilya_r["cells"][col["Эссе"]]
check("развёрнутый ответ на проверке: в процент не входит, но виден", c["pct"] == 0 and c["pending"] == 1, c)
c = ilya_r["cells"][col["Урок про проценты"]]
check("урок: 1 верный из 2 проверяемых = 50%", c["done"] == 1 and c["total"] == 2 and c["pct"] == 50 and not c["absent"], c)
check("Аня на уроке не отвечала", anya_r["cells"][col["Урок про проценты"]]["absent"])
# Илья: Старое 0/2 + урок 1/2 + Дроби 3/4 + Эссе 0/1 + Лично 0/2 = 4/11
check("итог ученика — всё сделанное / все задания", ilya_r["total_pct"] == round(4 / 11 * 100), ilya_r["total_pct"])
check("среднее по столбцу", g["averages"][col["Дроби"]] == round((75 + 100) / 2), g["averages"])
teacher.post("/api/submissions/review", json={"student_id": ilya_id, "hw_id": hw["Эссе"], "idx": 0, "accept": True})
g2 = teacher.get(f"/api/gradebook?cls=10А&from={D(-30)}&to={D(30)}").get_json()
check("после принятия ответ засчитан", g2["rows"][1]["cells"][col["Эссе"]]["pct"] == 100)
g3 = teacher.get("/api/gradebook?cls=10А").get_json()
check("по умолчанию — последние 30 дней до сегодня", g3["from"] == D(-30) and g3["to"] == D(0) and "Дроби" not in [c["title"] for c in g3["columns"]], g3["columns"])

# ---------- Excel ----------
r = teacher.get(f"/api/gradebook.xlsx?cls=10А&from={D(-30)}&to={D(30)}")
check("Excel скачивается", r.status_code == 200 and r.mimetype.endswith("spreadsheetml.sheet") and "attachment" in r.headers["Content-Disposition"], r.headers)
from openpyxl import load_workbook  # noqa: E402
wb = load_workbook(io.BytesIO(r.data))
ws = wb.active
check("в файле класс и период", "10А" in ws["A1"].value and "Период" in ws["A2"].value)
check("шапка: ученик, задания, итог", ws.cell(5, 1).value == "Ученик" and ws.cell(5, len(titles) + 2).value == "Итого" and "Дроби" in ws.cell(5, col["Дроби"] + 2).value)
check("проценты числами", ws.cell(7, col["Дроби"] + 2).value == 0.75 and ws.cell(7, col["Дроби"] + 2).number_format == "0%")
check("пометка «не сдано в срок»", "не сдано" in str(ws.cell(7, col["Старое"] + 2).value), ws.cell(7, col["Старое"] + 2).value)
check("«—» для личного ДЗ другого ученика", ws.cell(6, col["Лично Илье"] + 2).value == "—")
check("строка среднего по классу", ws.cell(8, 1).value == "Среднее по классу")
check("шапка закреплена", ws.freeze_panes == "B6")
check("ученик Excel не скачает", ilya.get("/api/gradebook.xlsx?cls=10А").status_code == 403)
check("чужой учитель Excel не скачает", other.get("/api/gradebook.xlsx?cls=10А").status_code == 400)

# ---------- Журнал по предмету ----------
phys = client("10.6.0.9")
phys.post("/api/register", json={"role": "teacher", "subjects": "Физика", "surname": "Орлов", "name": "Пётр", "pw": "z" * 12, "code": "code-1"})
phys.post("/api/classes", json={"cls": "10А"})
phys.post("/api/homework", json={"cls": "10А", "title": "Сила тока", "due": D(2), "tasks": T4[:2]})
with connect() as conn:
    conn.execute("UPDATE homework SET subject = NULL WHERE title = 'Без заданий'")  # как будто выдано до предметов
rng = f"&from={D(-30)}&to={D(30)}"
g = teacher.get(f"/api/gradebook?cls=10А{rng}").get_json()
check("предметы класса для выбора", g["subjects"] == ["Математика", "Физика", "__none__"], g["subjects"])
check("без фильтра — все предметы", {"Сила тока", "Дроби"} <= {c["title"] for c in g["columns"]} and g["subject"] == "")
g = teacher.get(f"/api/gradebook?cls=10А&subject=Физика{rng}").get_json()
check("только физика", [c["title"] for c in g["columns"]] == ["Сила тока"] and g["subject"] == "Физика", g["columns"])
check("итог ученика считается по выбранному предмету", g["rows"][1]["total_pct"] == 0, g["rows"])
g = teacher.get(f"/api/gradebook?cls=10А&subject=Математика{rng}").get_json()
check("только математика, без физики и без «без предмета»", "Сила тока" not in [c["title"] for c in g["columns"]] and "Без заданий" not in [c["title"] for c in g["columns"]])
g = teacher.get(f"/api/gradebook?cls=10А&subject=__none__{rng}").get_json()
check("«без предмета» — старые задания", [c["title"] for c in g["columns"]] == ["Без заданий"], g["columns"])
r = teacher.get(f"/api/gradebook.xlsx?cls=10А&subject=Физика{rng}")
wb2 = load_workbook(io.BytesIO(r.data))
from urllib.parse import unquote  # noqa: E402
check("Excel по предмету: в заголовке и имени файла", "Физика" in wb2.active["A1"].value
      and "Физика" in unquote(r.headers["Content-Disposition"]), (wb2.active["A1"].value, r.headers["Content-Disposition"]))
check("Excel по предмету: только его задания", wb2.active.cell(5, 2).value.startswith("ДЗ: Сила тока"), wb2.active.cell(5, 2).value)
r = teacher.get(f"/api/gradebook.xlsx?cls=10А{rng}")
ws3 = load_workbook(io.BytesIO(r.data)).active
heads = [ws3.cell(5, i).value or "" for i in range(2, 12)]
check("Excel по всем предметам: предмет в шапке столбца", any("(Физика)" in h for h in heads) and "все предметы" in ws3["A1"].value, heads)

print(f"\nИтого: {passed} PASS, {failed} FAIL")
