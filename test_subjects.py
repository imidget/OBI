"""Проверка предметов учителя: python test_subjects.py (на временной базе)."""

import os
import tempfile

os.environ["DB_FILE"] = os.path.join(tempfile.mkdtemp(), "test.db")
os.environ["TEACHER_INVITE_CODE"] = "code-1"
os.environ["OPERATOR_PASSWORD"] = "test-password-123"
os.environ["PHOTO_DIR"] = tempfile.mkdtemp()

import server  # noqa: E402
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


T = {"role": "teacher", "pw": "x" * 12, "code": "code-1"}
one, multi, custom, old, student = (client(f"10.11.0.{i}") for i in range(1, 6))

# ---------- Регистрация ----------
check("подсказки предметов доступны без входа", "Алгебра" in client("10.11.0.9").get("/api/subjects").get_json()["subjects"])
r = one.post("/api/register", json={**T, "surname": "Иванова", "name": "Мария"}).get_json()
check("без предмета учитель не регистрируется", not r["ok"] and "предмет" in r["error"], r)
r = one.post("/api/register", json={**T, "surname": "Иванова", "name": "Мария", "subjects": "  алгебра "}).get_json()
check("предмет из списка приводится к виду из списка", r["ok"] and r["user"]["subjects"] == ["Алгебра"], r)
r = multi.post("/api/register", json={**T, "surname": "Ли", "name": "Анна", "subjects": "Алгебра, геометрия, алгебра"}).get_json()
check("несколько предметов, повтор убран", r["user"]["subjects"] == ["Алгебра", "Геометрия"], r)
r = custom.post("/api/register", json={**T, "surname": "Орлов", "name": "Пётр", "subjects": "шахматы и логика"}).get_json()
check("свой предмет, которого нет в списке", r["user"]["subjects"] == ["Шахматы и логика"], r)
check("предмет с <тегами> отклонён", client("10.11.0.8").post("/api/register", json={**T, "surname": "Злой", "name": "Хакер", "subjects": "<b>x</b>"}).status_code == 400)
check("больше 6 предметов — нельзя", client("10.11.0.7").post("/api/register", json={**T, "surname": "Много", "name": "Предметов", "subjects": "a1,a2,a3,a4,a5,a6,a7"}).status_code == 400)

# старый учитель, зарегистрированный до появления предметов
old.post("/api/register", json={**T, "surname": "Старый", "name": "Учитель", "subjects": "Физика"})
with connect() as conn:
    conn.execute("UPDATE users SET subjects = NULL WHERE surname = 'Старый'")
check("у старого учителя предметов нет — пустой список", old.get("/api/me").get_json()["user"]["subjects"] == [])

for c in (one, multi, custom, old):
    c.post("/api/classes", json={"cls": "9А"})
student.post("/api/register", json={"role": "student", "surname": "Петров", "name": "Илья", "cls": "9А", "pw": "pass123"})

# ---------- Предмет у ДЗ ----------
HW = {"cls": "9А", "text": "Решите"}
check("один предмет — подставляется сам", one.post("/api/homework", json={**HW, "title": "Дроби"}).get_json()["ok"])
r = multi.post("/api/homework", json={**HW, "title": "Треугольники"}).get_json()
check("несколько предметов — нужно выбрать", not r["ok"] and "предмет" in r["error"], r)
check("выбран свой предмет", multi.post("/api/homework", json={**HW, "title": "Треугольники", "subject": "геометрия"}).get_json()["ok"])
check("чужой предмет — нельзя", multi.post("/api/homework", json={**HW, "title": "x", "subject": "Химия"}).status_code == 400)
check("старый учитель без предметов выдаёт ДЗ", old.post("/api/homework", json={**HW, "title": "Сила тока"}).get_json()["ok"])
custom.post("/api/homework", json={**HW, "title": "Мат в два хода"})
hw = {h["title"]: h for h in student.get("/api/homework").get_json()["homework"]}
check("ученик видит предмет и учителя", hw["Дроби"]["subject"] == "Алгебра" and hw["Дроби"]["teacher"] == "Иванова Мария"
      and hw["Треугольники"]["subject"] == "Геометрия" and hw["Мат в два хода"]["subject"] == "Шахматы и логика", hw)
check("ДЗ без предмета — пустой предмет", hw["Сила тока"]["subject"] == "")
check("в дедлайнах на главной есть предмет", any(d["subject"] == "Алгебра" for d in student.get("/api/dashboard").get_json()["deadlines"]))
tl = student.get("/api/chat/teachers").get_json()["teachers"]
check("в чате у учителей видны предметы", any(t["subjects"] == ["Алгебра", "Геометрия"] for t in tl), tl)

# ---------- Смена предметов в профиле ----------
check("ученик не меняет предметы", student.post("/api/profile/subjects", json={"subjects": ["x"]}).status_code == 403)
check("пустой список — нельзя", old.post("/api/profile/subjects", json={"subjects": []}).status_code == 400)
r = old.post("/api/profile/subjects", json={"subjects": ["Физика", "астрономия"]}).get_json()
check("учитель указал предметы в профиле", r["ok"] and r["subjects"] == ["Физика", "Астрономия"], r)
check("теперь у ДЗ нужно выбрать из своих", old.post("/api/homework", json={**HW, "title": "y", "subject": "Физика"}).get_json()["ok"])

# ---------- Уроки и теория по предметам ----------
L = {"cls": "9А", "title": "Урок", "questions": [{"type": "number", "q": "1+1", "a": "2"}]}
check("урок: у учителя с одним предметом — подставляется сам", one.post("/api/lessons", json=L).get_json()["ok"])
r = multi.post("/api/lessons", json=L).get_json()
check("урок: несколько предметов — нужно выбрать", not r["ok"] and "предмет" in r["error"], r)
lid = multi.post("/api/lessons", json={**L, "title": "Треугольники", "subject": "Геометрия"}).get_json()["id"]
check("урок: чужой предмет — нельзя", multi.post("/api/lessons", json={**L, "subject": "Химия"}).status_code == 400)
ls = {l["title"]: l for l in student.get("/api/lessons").get_json()["lessons"]}
check("ученик видит предмет урока", ls["Урок"]["subject"] == "Алгебра" and ls["Треугольники"]["subject"] == "Геометрия", ls)
check("в уроке целиком тоже есть предмет", student.get(f"/api/lessons/{lid}").get_json()["lesson"]["subject"] == "Геометрия")
multi.post("/api/classes", json={"cls": "9Б"})
new = multi.post(f"/api/lessons/{lid}/copy", json={"cls": "9Б"}).get_json()["id"]
check("копия урока сохраняет предмет", multi.get(f"/api/lessons/{new}").get_json()["lesson"]["subject"] == "Геометрия")

r = multi.post("/api/topics", json={"cls": "9А", "title": "Дроби"}).get_json()
check("тема: несколько предметов — нужно выбрать", not r["ok"], r)
a1 = multi.post("/api/topics", json={"cls": "9А", "title": "Дроби", "subject": "Алгебра"}).get_json()["id"]
g1 = multi.post("/api/topics", json={"cls": "9А", "title": "Углы", "subject": "Геометрия"}).get_json()["id"]
a2 = multi.post("/api/topics", json={"cls": "9А", "title": "Степени", "subject": "Алгебра"}).get_json()["id"]
tp = {t["id"]: t for t in multi.get("/api/topics?cls=9А").get_json()["topics"]}
check("у каждого предмета своя нумерация тем", tp[a1]["position"] == 1 and tp[a2]["position"] == 2 and tp[g1]["position"] == 1, tp)
multi.post(f"/api/topics/{g1}/move", json={"dir": "down"})
tp = {t["id"]: t for t in multi.get("/api/topics?cls=9А").get_json()["topics"]}
check("тема двигается только внутри своего предмета", tp[g1]["position"] == 1 and tp[a1]["position"] == 1)
multi.post(f"/api/topics/{a2}/move", json={"dir": "up"})
tp = {t["id"]: t for t in multi.get("/api/topics?cls=9А").get_json()["topics"]}
check("внутри предмета порядок меняется", tp[a2]["position"] == 1 and tp[a1]["position"] == 2)
st = [t["subject"] for t in student.get("/api/topics").get_json()["topics"]]
check("ученик видит предмет темы", set(st) == {"Алгебра", "Геометрия"}, st)
r = multi.post("/api/topics/copy", json={"from_cls": "9А", "to_cls": "9Б"}).get_json()
t9b = multi.get("/api/topics?cls=9Б").get_json()["topics"]
check("копия тем сохраняет предметы и порядок", r["copied"] == 3 and [(t["subject"], t["title"]) for t in t9b]
      == [("Алгебра", "Степени"), ("Алгебра", "Дроби"), ("Геометрия", "Углы")], t9b)
multi.post("/api/topics", json={"cls": "9Б", "title": "Новая", "subject": "Геометрия"})
r = multi.post("/api/topics/copy", json={"from_cls": "9А", "to_cls": "9Б"}).get_json()
check("повтор той же темы того же предмета пропускается", r["copied"] == 0 and r["skipped"] == 3, r)

print(f"\nИтого: {passed} PASS, {failed} FAIL")
