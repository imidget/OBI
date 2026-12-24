"""Проверка уведомлений на сайте (колокольчик): python test_bell.py (на временной базе)."""

import os
import tempfile
from datetime import datetime, timedelta

os.environ["DB_FILE"] = os.path.join(tempfile.mkdtemp(), "test.db")
os.environ["TEACHER_INVITE_CODE"] = "code-1"
os.environ["OPERATOR_PASSWORD"] = "test-password-123"
os.environ["PHOTO_DIR"] = tempfile.mkdtemp()
os.environ["TELEGRAM_BOT_TOKEN"] = ""

import server  # noqa: E402
import bell  # noqa: E402
import parents  # noqa: E402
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


def items(c):
    return c.get("/api/notifications").get_json()["items"]


def count(c):
    return c.get("/api/notifications/count").get_json()["unread"]


teacher, physics, ilya, anya, mom, stranger = (client(f"10.15.0.{i}") for i in range(1, 7))
teacher.post("/api/register", json={"role": "teacher", "subjects": "Алгебра", "surname": "Иванова", "name": "Мария", "patronymic": "Петровна", "pw": "x" * 12, "code": "code-1"})
physics.post("/api/register", json={"role": "teacher", "subjects": "Физика", "surname": "Ли", "name": "Анна", "pw": "y" * 12, "code": "code-1"})
teacher.post("/api/classes", json={"cls": "9А"})
teacher.post("/api/classes", json={"cls": "9Б"})
physics.post("/api/classes", json={"cls": "9А"})
ilya.post("/api/register", json={"role": "student", "surname": "Петров", "name": "Илья", "cls": "9А", "pw": "pass123"})
anya.post("/api/register", json={"role": "student", "surname": "Агапова", "name": "Аня", "cls": "9Б", "pw": "pass123"})
ilya_id = ilya.get("/api/me").get_json()["user"]["id"]
teacher_id = teacher.get("/api/me").get_json()["user"]["id"]
code = parents.new_code({"id": ilya_id})["code"]
mom.post("/api/register", json={"role": "parent", "surname": "Петрова", "name": "Ольга", "pw": "mama-pass-1", "code": code})
today = datetime.now(MOSCOW).date()
D = lambda n: (today + timedelta(days=n)).isoformat()  # noqa: E731

# ---------- Пусто ----------
check("сначала уведомлений нет", count(ilya) == 0 and items(ilya) == [])
check("без входа — нельзя", stranger.get("/api/notifications").status_code == 401)

# ---------- Новое ДЗ ----------
teacher.post("/api/homework", json={"cls": "9А", "title": "Дроби", "due": D(5), "tasks": [{"q": "1+1", "a": "2"}, {"q": "Объясните", "type": "text"}]})
hw = ilya.get("/api/homework").get_json()["homework"][0]["id"]
it = items(ilya)
check("ученику пришло «Новое ДЗ» с предметом и сроком", len(it) == 1 and "Новое домашнее задание по предмету «Алгебра»: «Дроби»" in it[0]["text"]
      and "Сдать до" in it[0]["text"], it)
check("уведомление ведёт в задание", it[0]["target"] == {"go": "homework", "hw": hw}, it)
check("ученику другого класса — нет", count(anya) == 0)
check("родителю о новом ДЗ не приходит (только оценки)", count(mom) == 0)
teacher.post(f"/api/homework/{hw}/copy", json={"cls": "9Б"})
check("копия ДЗ в другой класс — уведомление ученикам того класса", count(anya) == 1 and "«Дроби»" in items(anya)[0]["text"])

# ---------- Личное ДЗ ----------
teacher.post("/api/homework", json={"cls": "9Б", "title": "Лично", "tasks": [{"q": "2+2", "a": "4"}],
                                    "student_id": anya.get("/api/me").get_json()["user"]["id"]})
check("личное ДЗ — только этому ученику", count(anya) == 2 and count(ilya) == 1)

# ---------- Новый урок ----------
r = teacher.post("/api/lessons", json={"cls": "9А", "title": "Проценты", "questions": [{"type": "number", "q": "1", "a": "1"}]}).get_json()
it = items(ilya)
check("ученику — «Новый урок»", it[0]["text"].startswith("Новый урок") and it[0]["target"] == {"go": "lesson", "lesson": r["id"]}, it[0])

# ---------- Ответ на проверку ----------
ilya.post("/api/homework/submit", json={"hw_id": hw, "idx": 1, "answer": "Потому что так"})
t = items(teacher)
check("учителю — «Ответ на проверку» с учеником и заданием", t and "Ответ на проверку: Петров Илья, 9А — «Дроби»" in t[0]["text"], t)
check("уведомление ведёт в работу ученика в «Проверке»",
      t[0]["target"] == {"go": "checking", "hw": hw, "student": ilya_id, "cls": "9А", "subject": "Алгебра"}, t[0])
check("учителю физики ответ по алгебре не приходит", count(physics) == 0)
ilya.post("/api/homework/submit", json={"hw_id": hw, "idx": 1, "answer": "Исправил"})
check("повторные ответы не копятся: одно уведомление на задание", count(teacher) == 1)
oleg = client("10.15.0.9")
oleg.post("/api/register", json={"role": "student", "surname": "Сидоров", "name": "Олег", "cls": "9А", "pw": "pass123"})
oleg.post("/api/homework/submit", json={"hw_id": hw, "idx": 1, "answer": "Мой ответ"})
t = items(teacher)
check("ответили двое — одно уведомление «ждут 2 учеников» и ссылка на список класса",
      len(t) == 1 and "ждут 2 учеников, последний: Сидоров Олег" in t[0]["text"] and "student" not in t[0]["target"], t)

# ---------- Проверка учителем ----------
teacher.post("/api/submissions/review", json={"student_id": ilya_id, "hw_id": hw, "idx": 1, "accept": False, "comment": "Подробнее"})
it = items(ilya)
check("ученику — «вернули на доработку»", "вернули на доработку: «Дроби», задание 2" in it[0]["text"], it[0])
ilya.post("/api/homework/submit", json={"hw_id": hw, "idx": 1, "answer": "Подробно"})
teacher.post("/api/submissions/review", json={"student_id": ilya_id, "hw_id": hw, "idx": 1, "accept": True, "comment": ""})
it = items(ilya)
check("ученику — «принял ответ» и баллы", "Учитель принял ответ: «Дроби», задание 2." in it[0]["text"] and "балл" in it[0]["text"], it[0])

# ---------- Оценки ----------
teacher.post("/api/grades", json={"kind": "hw", "item_id": hw, "student_id": ilya_id, "grade": 5})
it = items(ilya)
check("ученику — «Оценка 5 за ДЗ»", it[0]["text"] == "Оценка 5 за ДЗ «Дроби».", it[0])
pm = items(mom)
check("родителю — оценка ребёнка", len(pm) == 1 and pm[0]["text"] == "Петров Илья: оценка 5 за ДЗ «Дроби».", pm)
teacher.post("/api/grades", json={"kind": "hw", "item_id": hw, "student_id": ilya_id, "grade": 4})
check("исправленная оценка заменяет непрочитанную, а не копится",
      [x["text"] for x in items(ilya)].count("Оценка 4 за ДЗ «Дроби».") == 1 and not any("Оценка 5" in x["text"] for x in items(ilya)))
n = count(ilya)
teacher.post("/api/grades", json={"kind": "hw", "item_id": hw, "student_id": ilya_id, "grade": None})
check("«Авто» (убрать оценку) — без уведомления", count(ilya) == n)
check("родитель может читать и отмечать свои уведомления",
      mom.post("/api/notifications/read", json={"all": True}).get_json()["ok"] and count(mom) == 0)

# ---------- Чат ----------
ilya.post("/api/messages", json={"teacher_id": teacher_id, "text": "Здравствуйте!"})
ilya.post("/api/messages", json={"teacher_id": teacher_id, "text": "Можно вопрос?"})
msg = [x for x in items(teacher) if x["icon"] == "💬"]
check("учителю — одно уведомление о сообщениях ученика", len(msg) == 1 and "Петров Илья, 9А" in msg[0]["text"]
      and msg[0]["target"]["go"] == "chat" and msg[0]["target"]["student"] == ilya_id, msg)
teacher.get(f"/api/messages?student={ilya_id}")
check("учитель открыл переписку — уведомление прочитано", not any(x["icon"] == "💬" and not x["read"] for x in items(teacher)))
teacher.post("/api/messages", json={"student_id": ilya_id, "text": "Да, конечно"})
msg = [x for x in items(ilya) if x["icon"] == "💬"]
check("ученику — сообщение от учителя с ФИО", msg and msg[0]["text"] == "Новое сообщение от учителя: Иванова Мария Петровна."
      and msg[0]["target"]["teacher"] == teacher_id, msg)
check("в тексте уведомления нет самого сообщения", not any("конечно" in x["text"] for x in items(ilya)))

# ---------- Сроки ----------
teacher.post("/api/homework", json={"cls": "9А", "title": "Завтра", "due": D(1), "tasks": [{"q": "3+3", "a": "6"}]})
teacher.post("/api/homework", json={"cls": "9А", "title": "Сегодня", "due": D(0), "tasks": [{"q": "4+4", "a": "8"}]})
teacher.post("/api/homework", json={"cls": "9А", "title": "Сделано", "due": D(1), "tasks": [{"q": "5+5", "a": "10"}]})
done = next(h["id"] for h in ilya.get("/api/homework").get_json()["homework"] if h["title"] == "Сделано")
ilya.post("/api/homework/check", json={"hw_id": done, "idx": 0, "answer": "10"})
texts = [x["text"] for x in items(ilya)]
check("«Завтра срок» — для несделанного ДЗ", any(t.startswith("Завтра срок сдачи ДЗ «Завтра»") for t in texts), texts)
check("«Сегодня до 23:59» — для ДЗ со сроком сегодня", any(t.startswith("Сегодня до 23:59 срок сдачи ДЗ «Сегодня»") for t in texts))
check("для сделанного ДЗ — напоминания нет", not any("«Сделано»" in t and "срок" in t for t in texts))
count(ilya); items(ilya)
check("напоминание о сроке не повторяется", sum("срок сдачи ДЗ «Завтра»" in x["text"] for x in items(ilya)) == 1)

# ---------- Прочитать ----------
it = items(ilya)
first = it[0]["id"]
ilya.post("/api/notifications/read", json={"ids": [first]})
check("одно уведомление отмечено прочитанным", next(x for x in items(ilya) if x["id"] == first)["read"])
anya_item = items(anya)[0]["id"]
ilya.post("/api/notifications/read", json={"ids": [anya_item]})
check("чужие уведомления отметить нельзя", not next(x for x in items(anya) if x["id"] == anya_item)["read"])
check("неверный запрос — понятная ошибка", ilya.post("/api/notifications/read", json={"ids": ["abc"]}).status_code == 400)
ilya.post("/api/notifications/read", json={"all": True})
check("«Прочитать все» — счётчик 0, список остаётся", count(ilya) == 0 and len(items(ilya)) > 0)
check("POST только JSON (защита от подделки запроса)",
      ilya.post("/api/notifications/read", data={"all": "1"}).status_code in (400, 403, 415))

# ---------- Старые удаляются ----------
with connect() as conn:
    conn.execute("UPDATE notifications SET at = '2000-01-01T00:00:00' WHERE user_id = ?", (ilya_id,))
check("уведомления старше 60 дней удаляются", not any(x["at"].startswith("2000") for x in items(ilya)) and len(items(ilya)) <= 2)

# ---------- Удаление аккаунта ----------
import admin  # noqa: E402
admin.delete_user(ilya_id)
with connect() as conn:
    left = conn.execute("SELECT COUNT(*) FROM notifications WHERE user_id = ?", (ilya_id,)).fetchone()[0]
check("при удалении аккаунта удаляются и его уведомления", left == 0)

# ---------- Сбой уведомления не ломает действие ----------
orig = bell.add
bell.add = lambda *a, **k: 1 / 0
ok = teacher.post("/api/homework", json={"cls": "9Б", "title": "Сбой", "tasks": [{"q": "1", "a": "1"}]}).get_json()["ok"]
bell.add = orig
check("если уведомление не добавилось, ДЗ всё равно выдано", ok and any(h["title"] == "Сбой" for h in anya.get("/api/homework").get_json()["homework"]))

print(f"\nИтого: {passed} PASS, {failed} FAIL")
