"""Проверка страницы родителя: python test_parents.py (на временной базе)."""

import os
import tempfile
from datetime import timedelta

os.environ["DB_FILE"] = os.path.join(tempfile.mkdtemp(), "test.db")
os.environ["TEACHER_INVITE_CODE"] = "code-1"
os.environ["OPERATOR_PASSWORD"] = "test-password-123"
os.environ["PHOTO_DIR"] = tempfile.mkdtemp()

import server  # noqa: E402
import parents  # noqa: E402
from accounts import MOSCOW  # noqa: E402
from datetime import datetime  # noqa: E402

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


teacher, ilya, anya, mom, dad, stranger = (client(f"10.9.0.{i}") for i in range(1, 7))
teacher.post("/api/register", json={"role": "teacher", "subjects": "Математика", "surname": "Иванова", "name": "Мария", "patronymic": "Петровна", "pw": "x" * 12, "code": "code-1"})
teacher.post("/api/classes", json={"cls": "9А"})
ilya.post("/api/register", json={"role": "student", "surname": "Петров", "name": "Илья", "cls": "9А", "pw": "pass123"})
anya.post("/api/register", json={"role": "student", "surname": "Смирнова", "name": "Аня", "cls": "9А", "pw": "pass123"})
ilya_id = ilya.get("/api/me").get_json()["user"]["id"]
anya_id = anya.get("/api/me").get_json()["user"]["id"]
today = datetime.now(MOSCOW).date()
D = lambda n: (today + timedelta(days=n)).isoformat()
teacher.post("/api/homework", json={"cls": "9А", "title": "Дроби", "due": D(3), "tasks": [{"q": "1", "a": "1"}, {"q": "2", "a": "2"}]})
teacher.post("/api/homework", json={"cls": "9А", "title": "Старое", "due": D(-3), "tasks": [{"q": "1", "a": "1"}]})
teacher.post("/api/homework", json={"cls": "9А", "title": "Сочинение", "due": D(5), "tasks": [{"q": "Опишите", "type": "text"}]})
hw = {h["title"]: h["id"] for h in ilya.get("/api/homework").get_json()["homework"]}
ilya.post("/api/homework/check", json={"hw_id": hw["Дроби"], "idx": 0, "answer": "1"})
ilya.post("/api/homework/submit", json={"hw_id": hw["Сочинение"], "idx": 0, "answer": "Секретный текст ученика"})
ilya.post("/api/messages", json={"teacher_id": teacher.get("/api/me").get_json()["user"]["id"], "text": "Личное сообщение учителю"})
lid = teacher.post("/api/lessons", json={"cls": "9А", "title": "Проценты", "day": D(0), "questions": [{"type": "number", "q": "10% от 50", "a": "5"}]}).get_json()["id"]
ilya.post(f"/api/lessons/{lid}/answer", json={"idx": 0, "answer": "5"})

# ---------- Код от ребёнка ----------
check("код получает только ученик", teacher.post("/api/parent-code", json={}).status_code == 403)
c = ilya.post("/api/parent-code", json={}).get_json()
check("ученик получил код вида XXXX-XXXX", c["ok"] and len(c["code"]) == 9 and c["code"][4] == "-", c)
check("без кода родитель не зарегистрируется", "Код не подошёл" in mom.post("/api/register", json={"role": "parent", "surname": "Петрова", "name": "Ольга", "pw": "mama-pass-1"}).get_json()["error"])
check("неверный код — отказ", mom.post("/api/register", json={"role": "parent", "surname": "Петрова", "name": "Ольга", "pw": "mama-pass-1", "code": "AAAA-AAAA"}).status_code == 400)
check("короткий пароль — отказ", mom.post("/api/register", json={"role": "parent", "surname": "Петрова", "name": "Ольга", "pw": "123", "code": c["code"]}).status_code == 400)
r = mom.post("/api/register", json={"role": "parent", "surname": "Петрова", "name": "Ольга", "patronymic": "Ивановна", "pw": "mama-pass-1", "code": c["code"].lower().replace("-", " ")}).get_json()
check("родитель зарегистрировался по коду (регистр и дефис не важны)", r["ok"] and r["user"]["role"] == "parent", r)
check("код одноразовый", dad.post("/api/register", json={"role": "parent", "surname": "Петров", "name": "Иван", "pw": "papa-pass-1", "code": c["code"]}).status_code == 400)
check("ученик видит, кто привязан", [p["name"] for p in ilya.get("/api/parents").get_json()["parents"]] == ["Петрова Ольга Ивановна"])
check("родитель входит по ФИО и паролю", client("10.9.0.20").post("/api/login", json={"role": "parent", "surname": "Петрова", "name": "Ольга", "patronymic": "Ивановна", "pw": "mama-pass-1"}).status_code == 200)

# ---------- Что видит родитель ----------
ch = mom.get("/api/parent/children").get_json()["children"]
check("в списке — свой ребёнок", [(x["name"], x["cls"]) for x in ch] == [("Илья", "9А")], ch)
s = mom.get(f"/api/parent/child/{ilya_id}").get_json()
check("баллы и место в рейтинге", s["ok"] and s["pts"] == 10 and s["place"] == 1 and s["class_size"] == 2, s)
st = {h["title"]: h for h in s["homework"]}
check("ДЗ: в процессе, не сдано в срок, на проверке",
      st["Дроби"]["status"] == "progress" and st["Дроби"]["done"] == 1 and st["Старое"]["status"] == "missed"
      and st["Сочинение"]["pending"] == 1, st)
check("урок: 1 из 1 верно", s["lessons"][0]["score"] == 1 and s["lessons"][0]["done"], s["lessons"])
check("процент за месяц посчитан", s["month_pct"] is not None and s["month_items"], s["month_pct"])
check("история баллов есть", s["history"] and s["history"][0]["delta"] == 10)
check("учителя класса показаны с предметом", s["teachers"] == ["Иванова Мария Петровна — Математика"], s["teachers"])
flat = str(s)
check("тексты ответов и переписка родителю не видны", "Секретный текст" not in flat and "Личное сообщение" not in flat)
check("чужого ребёнка не видно", mom.get(f"/api/parent/child/{anya_id}").status_code == 404)

# ---------- Родителю закрыто остальное ----------
for path in ("/api/dashboard", "/api/homework", "/api/messages/unread", "/api/topics", "/api/lessons", "/api/rating?cls=9А", "/api/points/history"):
    code = mom.get(path).status_code
    check(f"родителю закрыто {path}", code == 403, code)
check("родитель не пишет в чат", mom.post("/api/messages", json={"teacher_id": 1, "text": "x"}).status_code == 403)
check("родитель не отвечает на ДЗ", mom.post("/api/homework/check", json={"hw_id": hw["Дроби"], "idx": 1, "answer": "2"}).status_code == 403)
check("свои настройки родителю доступны", mom.get("/api/settings").get_json()["ok"])
check("учитель не видит страницу родителя", teacher.get(f"/api/parent/child/{ilya_id}").status_code == 403)
check("ученик не видит страницу родителя", ilya.get(f"/api/parent/child/{ilya_id}").status_code == 403)

# ---------- Второй ребёнок и отвязка ----------
c2 = anya.post("/api/parent-code", json={}).get_json()["code"]
check("родитель добавил второго ребёнка", mom.post("/api/parent/link", json={"code": c2}).get_json()["ok"]
      and len(mom.get("/api/parent/children").get_json()["children"]) == 2)
anya.delete(f"/api/parents/{mom.get('/api/me').get_json()['user']['id']}", json={})
check("ребёнок отвязал родителя — тот больше не видит", mom.get(f"/api/parent/child/{anya_id}").status_code == 404
      and len(mom.get("/api/parent/children").get_json()["children"]) == 1)
c3 = ilya.post("/api/parent-code", json={}).get_json()["code"]
c4 = ilya.post("/api/parent-code", json={}).get_json()["code"]
check("новый код отменяет старый", parents.check_code(c4) == ilya_id and dad.post("/api/register", json={"role": "parent", "surname": "Петров", "name": "Иван", "pw": "papa-pass-1", "code": c3}).status_code == 400)
check("перебор кодов ограничен", any(mom.post("/api/parent/link", json={"code": "ZZZZ-ZZZZ"}).status_code == 429 for _ in range(12)))

print(f"\nИтого: {passed} PASS, {failed} FAIL")
