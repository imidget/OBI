"""Проверка настроек и напоминаний: python test_reminders.py (на временной базе, Telegram подменён)."""

import os
import tempfile
from datetime import datetime, timedelta

os.environ["DB_FILE"] = os.path.join(tempfile.mkdtemp(), "test.db")
os.environ["TEACHER_INVITE_CODE"] = "code-1"
os.environ["OPERATOR_PASSWORD"] = "test-password-123"
os.environ["PHOTO_DIR"] = tempfile.mkdtemp()

import server  # noqa: E402
import notify  # noqa: E402
import reminders  # noqa: E402
from accounts import MOSCOW  # noqa: E402

passed = failed = 0


def check(name, ok, detail=""):
    global passed, failed
    ok = bool(ok)
    passed += ok
    failed += not ok
    print("PASS" if ok else "FAIL", name, "" if ok else f"\n     {detail}")


sent = []        # (chat_id, текст) — всё, что ушло бы в Telegram
replies = []     # ответы бота при подключении
reminders._deliver = lambda chat, text, background=True: sent.append((chat, text))
reminders._send = lambda chat, text: replies.append((chat, text))


def client(ip):
    c = server.app.test_client()
    c.environ_base["REMOTE_ADDR"] = ip
    return c


teacher, student, student2 = client("10.5.0.1"), client("10.5.0.2"), client("10.5.0.3")
teacher.post("/api/register", json={"role": "teacher", "surname": "Иванова", "name": "Мария", "patronymic": "Петровна", "pw": "x" * 12, "code": "code-1"})
teacher.post("/api/classes", json={"cls": "10А"})
student.post("/api/register", json={"role": "student", "surname": "Петров", "name": "Илья", "cls": "10А", "pw": "pass123"})
student2.post("/api/register", json={"role": "student", "surname": "Смирнова", "name": "Аня", "cls": "10А", "pw": "pass123"})
tid = teacher.get("/api/me").get_json()["user"]["id"]
sid = student.get("/api/me").get_json()["user"]["id"]

# ---------- Настройки ----------
s = student.get("/api/settings").get_json()["settings"]
check("у ученика свои настройки по умолчанию", s["theme"] == "light" and s["remind_deadline"] and s["remind_new_hw"] and "tg_messages" not in s, s)
s = teacher.get("/api/settings").get_json()["settings"]
check("у учителя — свои", s["tg_messages"] and s["tg_submissions"] and "remind_deadline" not in s, s)
r = student.post("/api/settings", json={"theme": "dark", "remind_new_hw": False, "is_admin": True, "remind_deadline": "да"}).get_json()["settings"]
check("тема и флаг сохранены, лишнее и неверное отброшено", r["theme"] == "dark" and r["remind_new_hw"] is False and r["remind_deadline"] is True and "is_admin" not in r, r)
check("настройки живут на сервере (новый вход — та же тема)", client("10.5.0.9").post("/api/login", json={"role": "student", "surname": "Петров", "name": "Илья", "cls": "10А", "pw": "pass123"}).status_code == 200
      and student.get("/api/settings").get_json()["settings"]["theme"] == "dark")
check("без входа настройки не отдаются", client("10.5.0.8").get("/api/settings").status_code == 401)

# ---------- Подключение Telegram ----------
notify.TOKEN = ""
check("без токена подключить нельзя — понятная ошибка", "не настроен" in student.post("/api/settings/telegram", json={}).get_json()["error"])
check("без токена Telegram отмечен недоступным", student.get("/api/settings").get_json()["settings"]["telegram"] == {"available": False, "linked": False})
notify.TOKEN = "test-token"
reminders._bot_name = "vektor_test_bot"


def link(c, chat_id):
    url = c.post("/api/settings/telegram", json={}).get_json()["url"]
    code = url.split("start=")[1]
    return reminders.handle_update({"message": {"chat": {"id": chat_id, "type": "private"}, "text": f"/start {code}"}}), url


uid, url = link(student, 111)
check("ссылка ведёт на бота с кодом", url.startswith("https://t.me/vektor_test_bot?start="), url)
check("бот привязал чат к ученику", uid == sid and student.get("/api/settings").get_json()["settings"]["telegram"]["linked"])
check("бот ответил «Готово»", replies and "Готово" in replies[-1][1])
code = student.post("/api/settings/telegram", json={}).get_json()["url"].split("start=")[1]
check("чужой чат с групповым типом не привязывается", reminders.handle_update({"message": {"chat": {"id": 5, "type": "group"}, "text": f"/start {code}"}}) is None)
check("неверный код не привязывает", reminders.handle_update({"message": {"chat": {"id": 6, "type": "private"}, "text": "/start AAAAAAAAAAAA"}}) is None and "устарела" in replies[-1][1])
check("код одноразовый", reminders.handle_update({"message": {"chat": {"id": 7, "type": "private"}, "text": f"/start {code}"}}) == sid
      and reminders.handle_update({"message": {"chat": {"id": 8, "type": "private"}, "text": f"/start {code}"}}) is None)
link(student, 111)  # вернём чат 111
link(student2, 222)
link(teacher, 333)

# ---------- Новое ДЗ ----------
tomorrow = (datetime.now(MOSCOW).date() + timedelta(days=1)).isoformat()
sent.clear()
student.post("/api/settings", json={"remind_new_hw": True})
teacher.post("/api/homework", json={"cls": "10А", "title": "Проценты", "due": tomorrow, "tasks": [{"q": "2+2", "a": "4"}, {"q": "3+3", "a": "6"}]})
check("о новом ДЗ узнали оба ученика", sorted(c for c, _ in sent) == ["111", "222"] and "Проценты" in sent[0][1], sent)
sent.clear()
student2.post("/api/settings", json={"remind_new_hw": False})
teacher.post("/api/homework", json={"cls": "10А", "title": "Лично Илье", "student_id": sid, "text": "Доделай"})
check("личное ДЗ — только этому ученику", [c for c, _ in sent] == ["111"], sent)
sent.clear()
teacher.post("/api/homework", json={"cls": "10А", "title": "Ещё", "text": "x"})
check("кто выключил «новое ДЗ» — не получает", [c for c, _ in sent] == ["111"], sent)

# ---------- Напоминание о сроке ----------
hw = [h for h in student.get("/api/homework").get_json()["homework"] if h["title"] == "Проценты"][0]
student.post("/api/homework/check", json={"hw_id": hw["id"], "idx": 0, "answer": "4"})
student2.post("/api/homework/check", json={"hw_id": hw["id"], "idx": 0, "answer": "4"})
student2.post("/api/homework/check", json={"hw_id": hw["id"], "idx": 1, "answer": "6"})
day = datetime.now(MOSCOW).replace(hour=10)
sent.clear()
check("утром напоминаний ещё нет", reminders.due_reminders(day) == 0 and not sent)
evening = day.replace(hour=17)
n = reminders.due_reminders(evening)
check("вечером накануне — только тому, кто не доделал", n == 1 and sent[0][0] == "111" and "Осталось заданий: 1" in sent[0][1], sent)
check("второй раз не напоминает", reminders.due_reminders(evening) == 0)
student.post("/api/settings", json={"remind_deadline": False})
d = student.get("/api/dashboard").get_json()
check("выключил напоминания — на главной их нет", d.get("reminders") == [], d.get("reminders"))
student.post("/api/settings", json={"remind_deadline": True})
d = student.get("/api/dashboard").get_json()
check("на главной ученика — напоминание «завтра»", any(r["title"] == "Проценты" and r["when"] == "завтра" and r["left"] == 1 for r in d["reminders"]), d.get("reminders"))
check("у сделавшего напоминания нет", not any(r["title"] == "Проценты" for r in student2.get("/api/dashboard").get_json()["reminders"]))

# ---------- Учителю ----------
sent.clear()
student.post("/api/messages", json={"teacher_id": tid, "text": "Здравствуйте, у меня вопрос"})
check("учителю пришло уведомление о сообщении — без текста", len(sent) == 1 and sent[0][0] == "333" and "Петров Илья" in sent[0][1] and "вопрос" not in sent[0][1], sent)
student.post("/api/messages", json={"teacher_id": tid, "text": "И ещё"})
check("второе сообщение подряд не дублирует уведомление", len(sent) == 1)
teacher.post("/api/messages", json={"student_id": sid, "text": "Слушаю"})
check("ответ учителя ученику в Telegram не уходит", len(sent) == 1)
sent.clear()
teacher.post("/api/homework", json={"cls": "10А", "title": "Сочинение", "tasks": [{"q": "Опишите", "type": "text"}]})
sent.clear()
hw2 = [h for h in student.get("/api/homework").get_json()["homework"] if h["title"] == "Сочинение"][0]
student.post("/api/homework/submit", json={"hw_id": hw2["id"], "idx": 0, "answer": "Мой ответ"})
check("учителю — что пришёл ответ на проверку", [c for c, _ in sent] == ["333"] and "Сочинение" in sent[0][1] and "Мой ответ" not in sent[0][1], sent)
sent.clear()
teacher.post("/api/settings", json={"tg_messages": False})
student2.post("/api/messages", json={"teacher_id": tid, "text": "Добрый день"})
check("учитель выключил сообщения — не приходит", sent == [], sent)

# ---------- Отключение ----------
student.delete("/api/settings/telegram", json={})
check("ученик отключил Telegram", not student.get("/api/settings").get_json()["settings"]["telegram"]["linked"])
sent.clear()
teacher.post("/api/homework", json={"cls": "10А", "title": "После отключения", "text": "x"})
check("после отключения не приходит", "111" not in [c for c, _ in sent], sent)

# ---------- Сбой уведомления не ломает действие ----------
orig = reminders.new_homework
reminders.new_homework = lambda *a, **k: 1 / 0
r = teacher.post("/api/homework", json={"cls": "10А", "title": "Сбой", "text": "x"}).get_json()
check("ошибка в уведомлении не мешает выдать ДЗ", r["ok"])
reminders.new_homework = orig

print(f"\nИтого: {passed} PASS, {failed} FAIL")
