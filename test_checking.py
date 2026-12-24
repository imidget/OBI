"""Проверка раздела учителя «Проверка»: python test_checking.py (на временной базе)."""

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


teacher, other, ilya, anya, boris = (client(f"10.12.0.{i}") for i in range(1, 6))
teacher.post("/api/register", json={"role": "teacher", "subjects": "Алгебра, Геометрия", "surname": "Иванова", "name": "Мария", "pw": "x" * 12, "code": "code-1"})
other.post("/api/register", json={"role": "teacher", "subjects": "Физика", "surname": "Ли", "name": "Анна", "pw": "y" * 12, "code": "code-1"})
for c in ("9А", "9Б"):
    teacher.post("/api/classes", json={"cls": c})
other.post("/api/classes", json={"cls": "11В"})
ilya.post("/api/register", json={"role": "student", "surname": "Петров", "name": "Илья", "cls": "9А", "pw": "pass123"})
anya.post("/api/register", json={"role": "student", "surname": "Агапова", "name": "Аня", "cls": "9А", "pw": "pass123"})
boris.post("/api/register", json={"role": "student", "surname": "Борисов", "name": "Борис", "cls": "9А", "pw": "pass123"})
ilya_id = ilya.get("/api/me").get_json()["user"]["id"]
anya_id = anya.get("/api/me").get_json()["user"]["id"]

today = datetime.now(MOSCOW).date()
D = lambda n: (today + timedelta(days=n)).isoformat()
teacher.post("/api/homework", json={"cls": "9А", "subject": "Алгебра", "title": "Дроби", "due": D(3),
                                    "tasks": [{"q": "1+1", "a": "2"}, {"q": "Объясните", "type": "text"}]})
teacher.post("/api/homework", json={"cls": "9А", "subject": "Алгебра", "title": "Старое", "due": D(-3), "tasks": [{"q": "2+2", "a": "4"}]})
teacher.post("/api/homework", json={"cls": "9А", "subject": "Геометрия", "title": "Углы", "tasks": [{"q": "сумма углов", "a": "180"}]})
teacher.post("/api/homework", json={"cls": "9А", "subject": "Алгебра", "title": "Лично Илье", "student_id": ilya_id, "tasks": [{"q": "3+3", "a": "6"}]})
with connect() as conn:
    conn.execute("UPDATE homework SET subject = NULL WHERE title = 'Углы'")  # как будто выдано до появления предметов
    conn.execute("UPDATE homework SET subject = 'Геометрия' WHERE title = 'Углы'")
hw = {h["title"]: h["id"] for h in teacher.get("/api/homework?cls=9А").get_json()["homework"]}

ilya.post("/api/homework/check", json={"hw_id": hw["Дроби"], "idx": 0, "answer": "2"})
ilya.post("/api/homework/submit", json={"hw_id": hw["Дроби"], "idx": 1, "answer": "Потому что 1+1=2"})
anya.post("/api/homework/check", json={"hw_id": hw["Дроби"], "idx": 0, "answer": "2"})
anya.post("/api/homework/check", json={"hw_id": hw["Старое"], "idx": 0, "answer": "4"})  # после срока

# ---------- Доступ ----------
check("ученик в «Проверку» не попадает", ilya.get("/api/check/overview").status_code == 403)
check("чужой учитель не видит ДЗ класса", other.get("/api/check/homework?cls=9А&subject=Алгебра").status_code == 400)
check("чужой учитель не открывает ДЗ", other.get(f"/api/check/hw/{hw['Дроби']}").status_code == 404)
check("чужой учитель не открывает работу ученика", other.get(f"/api/check/hw/{hw['Дроби']}/student/{ilya_id}").status_code == 404)

# ---------- Шаг 1: предметы, классы, очередь проверки ----------
o = teacher.get("/api/check/overview").get_json()
check("предметы учителя", o["subjects"] == ["Алгебра", "Геометрия"], o["subjects"])
check("классы учителя", o["classes"] == ["9А", "9Б"], o["classes"])
check("в очереди проверки — ответ Ильи", len(o["pending"]) == 1 and o["pending"][0]["student"] == "Петров Илья"
      and o["pending"][0]["subject"] == "Алгебра" and o["pending"][0]["cls"] == "9А", o["pending"])

# ---------- Шаг 2: ДЗ класса по предмету ----------
lst = teacher.get("/api/check/homework?cls=9А&subject=Алгебра").get_json()["homework"]
by = {h["title"]: h for h in lst}
check("ДЗ по алгебре без геометрии", set(by) == {"Дроби", "Старое", "Лично Илье"}, list(by))
check("сколько сделали и сколько ждёт проверки", by["Дроби"]["students"] == 3 and by["Дроби"]["done"] == 0 and by["Дроби"]["pending"] == 1, by["Дроби"])
check("личное ДЗ — для одного ученика", by["Лично Илье"]["students"] == 1 and by["Лично Илье"]["for_student"] == "Петров Илья")
check("геометрия отдельно", [h["title"] for h in teacher.get("/api/check/homework?cls=9А&subject=Геометрия").get_json()["homework"]] == ["Углы"])

# ---------- Шаг 3: ученики по ДЗ ----------
d = teacher.get(f"/api/check/hw/{hw['Дроби']}").get_json()
st = {s["student"]: s for s in d["students"]}
check("список класса по алфавиту", [s["student"] for s in d["students"]] == ["Агапова Аня", "Борисов Борис", "Петров Илья"])
check("Илья: ответ на проверке", st["Петров Илья"]["status"] == "pending" and st["Петров Илья"]["done"] == 1, st["Петров Илья"])
check("Аня: в процессе 1 из 2", st["Агапова Аня"]["status"] == "progress" and st["Агапова Аня"]["done"] == 1)
check("Борис: не начинал", st["Борисов Борис"]["status"] == "todo")
s2 = {s["student"]: s for s in teacher.get(f"/api/check/hw/{hw['Старое']}").get_json()["students"]}
check("Аня сдала после срока, Илья не сдал", s2["Агапова Аня"]["status"] == "done_late" and s2["Петров Илья"]["status"] == "missed", s2)

# ---------- Шаг 4: работа ученика и проверка ----------
w = teacher.get(f"/api/check/hw/{hw['Дроби']}/student/{ilya_id}").get_json()
check("видно задания с верными ответами", w["tasks"][0]["a"] == "2" and w["tasks"][0]["solved"] and w["tasks"][0]["pts"] == 10)
check("видно развёрнутый ответ", w["tasks"][1]["submission"]["answer"] == "Потому что 1+1=2" and w["tasks"][1]["submission"]["status"] == "pending")
check("переход к соседним ученикам", w["prev"] == teacher.get(f"/api/check/hw/{hw['Дроби']}").get_json()["students"][1]["id"] and w["next"] is None)
check("работу по чужому личному ДЗ не открыть", teacher.get(f"/api/check/hw/{hw['Лично Илье']}/student/{anya_id}").status_code == 404)
r = teacher.post("/api/submissions/review", json={"student_id": ilya_id, "hw_id": hw["Дроби"], "idx": 1, "accept": False, "comment": "Добавь пример"}).get_json()
check("вернул на доработку с комментарием", r["ok"])
w = teacher.get(f"/api/check/hw/{hw['Дроби']}/student/{ilya_id}").get_json()
check("статус «возвращено» и комментарий видны", w["tasks"][1]["submission"]["status"] == "returned" and w["tasks"][1]["submission"]["comment"] == "Добавь пример")
ilya.post("/api/homework/submit", json={"hw_id": hw["Дроби"], "idx": 1, "answer": "Например, 1/2+1/2=1"})
r = teacher.post("/api/submissions/review", json={"student_id": ilya_id, "hw_id": hw["Дроби"], "idx": 1, "accept": True, "comment": "Молодец!"}).get_json()
check("принял с комментарием — баллы начислены", r["ok"] and r.get("awarded", 10) == 10, r)
w = teacher.get(f"/api/check/hw/{hw['Дроби']}/student/{ilya_id}").get_json()
check("теперь всё сделано", w["state"]["status"] == "done" and w["tasks"][1]["submission"]["comment"] == "Молодец!", w["state"])
t = [x for x in ilya.get("/api/homework").get_json()["homework"] if x["title"] == "Дроби"][0]["tasks"][1]
check("ученик видит комментарий учителя", t["comment"] == "Молодец!" and t["status"] == "accepted")
check("очередь проверки пуста", teacher.get("/api/check/overview").get_json()["pending"] == [])

print(f"\nИтого: {passed} PASS, {failed} FAIL")
