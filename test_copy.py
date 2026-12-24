"""Проверка копирования тем, уроков и ДЗ между классами: python test_copy.py (на временной базе)."""

import os
import tempfile

os.environ["DB_FILE"] = os.path.join(tempfile.mkdtemp(), "test.db")
os.environ["TEACHER_INVITE_CODE"] = "code-1"
os.environ["OPERATOR_PASSWORD"] = "test-password-123"
os.environ["PHOTO_DIR"] = tempfile.mkdtemp()

import server  # noqa: E402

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


teacher, other, s9a, s9b = client("10.8.0.1"), client("10.8.0.2"), client("10.8.0.3"), client("10.8.0.4")
teacher.post("/api/register", json={"role": "teacher", "subjects": "Математика", "surname": "Иванова", "name": "Мария", "patronymic": "Петровна", "pw": "x" * 12, "code": "code-1"})
other.post("/api/register", json={"role": "teacher", "subjects": "Математика", "surname": "Ли", "name": "Анна", "pw": "y" * 12, "code": "code-1"})
for c in ("9А", "9Б"):
    teacher.post("/api/classes", json={"cls": c})
other.post("/api/classes", json={"cls": "11В"})
s9a.post("/api/register", json={"role": "student", "surname": "Петров", "name": "Илья", "cls": "9А", "pw": "pass123"})
s9b.post("/api/register", json={"role": "student", "surname": "Смирнова", "name": "Аня", "cls": "9Б", "pw": "pass123"})

# ---------- Темы теории ----------
ids = [teacher.post("/api/topics", json={"cls": "9А", "title": t}).get_json()["id"] for t in ("Числа", "Дроби", "Проценты")]
teacher.post(f"/api/topics/{ids[1]}", json={"summary": "# Дроби\n- часть целого", "video": "https://youtu.be/dQw4w9WgXcQ"})
teacher.post("/api/topics", json={"cls": "9Б", "title": "дроби"})  # такая тема в 9Б уже есть
r = teacher.post("/api/topics/copy", json={"from_cls": "9А", "to_cls": "9Б"}).get_json()
check("все темы скопированы, повтор пропущен", r["ok"] and r["copied"] == 2 and r["skipped"] == 1, r)
t9b = s9b.get("/api/topics").get_json()["topics"]
check("в 9Б темы по порядку, старая — первой", [t["title"] for t in t9b] == ["дроби", "Числа", "Проценты"], [t["title"] for t in t9b])
r = teacher.post("/api/topics/copy", json={"from_cls": "9А", "to_cls": "9Б", "ids": [ids[1]]}).get_json()
check("выбранная тема с тем же названием второй раз не копируется", r["copied"] == 0 and r["skipped"] == 1, r)
teacher.post("/api/topics", json={"cls": "9Б", "title": "x"})
teacher.delete(f"/api/topics/{[t for t in teacher.get('/api/topics?cls=9Б').get_json()['topics'] if t['title'] == 'дроби'][0]['id']}", json={})
r = teacher.post("/api/topics/copy", json={"from_cls": "9А", "to_cls": "9Б", "ids": [ids[1]]}).get_json()
check("выбранная тема скопирована", r["copied"] == 1, r)
d = [t for t in s9b.get("/api/topics").get_json()["topics"] if t["title"] == "Дроби"][0]
check("конспект и видео скопированы", d["summary"].startswith("# Дроби") and d["embed"]["kind"] == "iframe", d)
check("в тот же класс копировать нельзя", teacher.post("/api/topics/copy", json={"from_cls": "9А", "to_cls": "9А"}).status_code == 400)
check("в чужой класс копировать нельзя", teacher.post("/api/topics/copy", json={"from_cls": "9А", "to_cls": "11В"}).status_code == 400)
check("из чужого класса копировать нельзя", other.post("/api/topics/copy", json={"from_cls": "9А", "to_cls": "11В"}).status_code == 400)
check("ученик копировать не может", s9a.post("/api/topics/copy", json={"from_cls": "9А", "to_cls": "9Б"}).status_code == 403)

# ---------- Уроки ----------
lid = teacher.post("/api/lessons", json={"cls": "9А", "title": "Проценты", "day": "2026-12-20", "questions": [
    {"type": "choice", "q": "50% от 80?", "options": ["20", "40"], "correct": 1}, {"type": "number", "q": "10% от 50", "a": "5"}]}).get_json()["id"]
s9a.post(f"/api/lessons/{lid}/answer", json={"idx": 0, "choice": 1})
r = teacher.post(f"/api/lessons/{lid}/copy", json={"cls": "9Б"}).get_json()
check("урок скопирован", r["ok"] and r["id"] != lid, r)
new = s9b.get(f"/api/lessons/{r['id']}").get_json()["lesson"]
check("в копии те же задания и дата", new["title"] == "Проценты" and new["day"] == "2026-12-20" and len(new["questions"]) == 2)
check("ответы учеников не копируются", new["status"]["answered"] == 0)
check("ученик 9А копию 9Б не видит", s9a.get(f"/api/lessons/{r['id']}").status_code == 404)
check("урок в тот же класс — нельзя", teacher.post(f"/api/lessons/{lid}/copy", json={"cls": "9А"}).status_code == 400)
check("урок в чужой класс — нельзя", teacher.post(f"/api/lessons/{lid}/copy", json={"cls": "11В"}).status_code == 400)
check("чужой учитель урок не копирует", other.post(f"/api/lessons/{lid}/copy", json={"cls": "11В"}).status_code == 400)

# ---------- ДЗ ----------
teacher.post("/api/homework", json={"cls": "9А", "title": "Дроби ДЗ", "text": "Решите", "due": "2099-01-10",
                                    "tasks": [{"q": "1/2+1/2", "a": "1"}, {"q": "Объясните", "type": "text"}]})
s9a_id = s9a.get("/api/me").get_json()["user"]["id"]
teacher.post("/api/homework", json={"cls": "9А", "title": "Лично Илье", "student_id": s9a_id, "text": "Доделай"})
hws = {h["title"]: h["id"] for h in teacher.get("/api/homework?cls=9А").get_json()["homework"]}
check("ДЗ скопировано", teacher.post(f"/api/homework/{hws['Дроби ДЗ']}/copy", json={"cls": "9Б"}).get_json()["ok"])
h = [x for x in s9b.get("/api/homework").get_json()["homework"] if x["title"] == "Дроби ДЗ"][0]
check("в копии те же задания и срок", h["due"] == "2099-01-10" and [t["type"] for t in h["tasks"]] == ["number", "text"] and not any(t["solved"] for t in h["tasks"]), h)
teacher.post(f"/api/homework/{hws['Лично Илье']}/copy", json={"cls": "9Б"})
h = [x for x in s9b.get("/api/homework").get_json()["homework"] if x["title"] == "Лично Илье"]
check("личное ДЗ копируется всему классу", h and not h[0]["personal"], h)
check("ДЗ в тот же класс — нельзя", teacher.post(f"/api/homework/{hws['Дроби ДЗ']}/copy", json={"cls": "9А"}).status_code == 400)
check("ДЗ в чужой класс — нельзя", teacher.post(f"/api/homework/{hws['Дроби ДЗ']}/copy", json={"cls": "11В"}).status_code == 400)
check("чужое ДЗ не скопировать", other.post(f"/api/homework/{hws['Дроби ДЗ']}/copy", json={"cls": "11В"}).status_code == 400)

print(f"\nИтого: {passed} PASS, {failed} FAIL")
