"""Проверка аккаунтов, ДЗ и баллов на сервере: python test_accounts.py

Работает на отдельной временной базе, настоящие аккаунты не трогает.
"""

import os
import tempfile

os.environ["DB_FILE"] = os.path.join(tempfile.mkdtemp(), "test.db")
os.environ["TEACHER_INVITE_CODE"] = "test-invite-42"
os.environ["OPERATOR_PASSWORD"] = "test-password-123"

from datetime import datetime  # noqa: E402

import accounts  # noqa: E402
import server  # noqa: E402
from tickets import list_tickets  # noqa: E402

passed = failed = 0


def check(name, ok, detail=""):
    global passed, failed
    passed += ok
    failed += not ok
    print("PASS" if ok else "FAIL", name, "" if ok else f"\n     {detail}")


def new_client(ip):
    c = server.app.test_client()
    c.environ_base["REMOTE_ADDR"] = ip
    return c


teacher = new_client("10.1.0.1")
student = new_client("10.1.0.2")
other = new_client("10.1.0.3")

# 1. Регистрация учителя только с кодом
T_DATA = {"role": "teacher", "surname": "Иванова", "name": "Мария", "patronymic": "Петровна", "pw": "teacher-pass-1"}
r = teacher.post("/api/register", json=T_DATA)
check("учитель без кода не регистрируется", r.status_code == 400 and "код" in r.get_json()["error"], r.get_json())
r = teacher.post("/api/register", json={**T_DATA, "code": "test-invite-42"})
t_user = r.get_json().get("user", {})
check("учитель регистрируется по ФИО с кодом",
      r.get_json()["ok"] and t_user.get("patronymic") == "Петровна" and "login" not in t_user, r.get_json())
r = new_client("10.1.0.4").post("/api/register", json={"role": "teacher", "surname": "Ли", "name": "Анна", "patronymic": "",
                                                      "pw": "teacher-pass-2", "code": "test-invite-42"})
check("учитель без отчества тоже регистрируется", r.get_json()["ok"], r.get_json())
r = new_client("10.1.0.5").post("/api/register", json={"role": "teacher", "surname": "Иванова", "name": "Мария",
                                                      "patronymic": "Петровна", "pw": "x" * 12, "code": "test-invite-42"})
check("второй учитель с тем же ФИО не создаётся", r.status_code == 400, r.get_json())
t2 = new_client("10.1.0.6")
r = t2.post("/api/login", json={"role": "teacher", "surname": "иванова ", "name": "МАРИЯ", "patronymic": "петровна", "pw": "teacher-pass-1"})
check("учитель входит по ФИО без учёта регистра", r.get_json()["ok"], r.get_json())

# 2. Ученик
r = student.post("/api/register", json={"role": "student", "surname": "Петров", "name": "Илья", "cls": "10 a", "pw": "123"})
check("короткий пароль отклонён", r.status_code == 400, r.get_json())
r = student.post("/api/register", json={"role": "student", "surname": "Петров", "name": "Илья", "cls": "10 a", "pw": "ilya-2010"})
user = r.get_json().get("user", {})
check("ученик зарегистрирован, класс «10 a» → «10А»", user.get("cls") == "10А", r.get_json())
check("хэша пароля нет в ответе", "pw_hash" not in str(r.get_json()))
r = other.post("/api/register", json={"role": "student", "surname": "петров", "name": "ИЛЬЯ", "cls": "10А", "pw": "другой-пароль"})
check("повторная регистрация того же ученика запрещена", r.status_code == 400, r.get_json())
r = other.post("/api/register", json={"role": "student", "surname": "Смирнова", "name": "Аня", "cls": "10А", "pw": "anya-2010"})
check("второй ученик того же класса", r.get_json()["ok"], r.get_json())

with accounts.connect() as conn:
    stored = conn.execute("SELECT pw_hash FROM users WHERE surname = 'Петров'").fetchone()["pw_hash"]
check("пароль хранится только в виде хэша", stored.startswith("scrypt:") and "ilya-2010" not in stored, stored[:20])

# 3. Права
r = student.post("/api/homework", json={"cls": "10А", "title": "Взлом", "text": "x"})
check("ученик не может выдать ДЗ", r.status_code == 403, r.status_code)
check("без входа ДЗ не видно", new_client("10.1.0.9").get("/api/homework").status_code == 401)
r = student.post("/api/homework/check", data="hw_id=1", content_type="application/x-www-form-urlencoded")
check("не-JSON запрос отклонён (защита от подделки запросов)", r.status_code == 415, r.status_code)

# 4. Классы учителя и ДЗ
r = teacher.post("/api/homework", json={"cls": "10А", "title": "Рано", "text": "x"})
check("без закреплённого класса ДЗ не выдать", r.status_code == 403, r.get_json())
r = teacher.post("/api/classes", json={"cls": "10 a"}).get_json()
check("учитель добавляет класс «10 a» → 10А", r["ok"] and r["classes"] == ["10А"], r)
check("неверный класс не добавляется", teacher.post("/api/classes", json={"cls": "15Z"}).status_code == 400)
check("ученик не может добавлять классы", student.post("/api/classes", json={"cls": "10А"}).status_code == 403)
r = teacher.post("/api/homework", json={
    "cls": "10А", "title": "Проценты", "text": "Решите задачи", "due": "2099-12-31",
    "tasks": [{"q": "50% от 80?", "a": "40", "s": "Половина от 80. Ответ 40."},
              {"q": "0,3 в процентах?", "a": "30", "s": "Умножаем на 100."}]})
check("учитель выдаёт ДЗ", r.get_json()["ok"], r.get_json())
hw_teacher = teacher.get("/api/homework?cls=10А").get_json()["homework"]
check("учитель видит ответы", hw_teacher[0]["tasks"][0]["a"] == "40", hw_teacher)

# 5. Ученик видит ДЗ без ответов
hw = student.get("/api/homework").get_json()["homework"]
check("ученик видит ДЗ своего класса", len(hw) == 1 and hw[0]["title"] == "Проценты", hw)
check("ответов и решений у ученика нет", "40" not in str(hw) and "Половина" not in str(hw), hw)
hw_id = hw[0]["id"]

# 6. Проверка ответа и баллы — на сервере
r = student.post("/api/homework/check", json={"hw_id": hw_id, "idx": 0, "answer": "41"}).get_json()
check("неверный ответ — подсказка без ответа", r["correct"] is False and "40" not in str(r), r)
r = student.post("/api/homework/check", json={"hw_id": hw_id, "idx": 0, "answer": "40"}).get_json()
check("верный ответ — +10 баллов", r["correct"] and r["awarded"] == 10 and r["pts"] == 10, r)
r = student.post("/api/homework/check", json={"hw_id": hw_id, "idx": 0, "answer": "40"}).get_json()
check("повторно баллы не начисляются", r["already"] and r["awarded"] == 0 and r["pts"] == 10, r)
check("баллы видны в профиле", student.get("/api/me").get_json()["user"]["pts"] == 10)
hw = student.get("/api/homework").get_json()["homework"]
check("решённое задание отмечено", hw[0]["tasks"][0]["solved"] and not hw[0]["tasks"][1]["solved"], hw)

# 7. Чужой класс
teacher.post("/api/classes", json={"cls": "11Б"})
teacher.post("/api/homework", json={"cls": "11Б", "title": "Для 11Б", "text": "x"})
hw_11b = teacher.get("/api/homework?cls=11Б").get_json()["homework"][0]["id"]
r = student.post("/api/homework/check", json={"hw_id": hw_11b, "idx": 0, "answer": "1"})
check("задание чужого класса недоступно", r.status_code == 400, r.get_json())

# 8. Сроки и баллы
from zoneinfo import ZoneInfo  # noqa: E402
msk = ZoneInfo("Europe/Moscow")
check("сдал в срок → 10", accounts.points_for("2026-12-22", datetime(2026, 12, 22, 23, 0, tzinfo=msk)) == 10)
check("опоздал на 12 часов → 5", accounts.points_for("2026-12-22", datetime(2026, 12, 23, 12, 0, tzinfo=msk)) == 5)
check("опоздал больше чем на 24 часа → 0", accounts.points_for("2026-12-22", datetime(2026, 12, 24, 1, 0, tzinfo=msk)) == 0)

# 9. Рейтинг и прогресс
rt = student.get("/api/rating?cls=11Б").get_json()
check("ученик видит рейтинг только своего класса", rt["cls"] == "10А" and rt["rating"][0]["surname"] == "Петров", rt)
pr = teacher.get("/api/progress?cls=10А").get_json()["students"]
check("учитель видит, кто что решил", any(s["surname"] == "Петров" and s["done"] == [f"{hw_id}_0"] for s in pr), pr)
check("ученику прогресс класса недоступен", student.get("/api/progress?cls=10А").status_code == 403)

# 10. Вход и выход
student.post("/api/logout", json={})
check("после выхода — не вошёл", student.get("/api/me").get_json()["user"] is None)
r = student.post("/api/login", json={"role": "student", "surname": "петров ", "name": "илья", "cls": "10а", "pw": "ilya-2010"})
check("вход без учёта регистра и пробелов", r.get_json()["ok"], r.get_json())
attacker = new_client("10.1.0.66")
codes = [attacker.post("/api/login", json={"role": "student", "surname": "Петров", "name": "Илья", "cls": "10А",
                                           "pw": f"guess{i}"}).status_code for i in range(9)]
check("подбор пароля: после 8 ошибок вход в аккаунт закрыт", codes[:8] == [401] * 8 and codes[8] == 429, codes)

# 11. Бот знает, кто пишет
student.post("/api/chat", json={"message": "меня травят одноклассники", "session_id": "anon-session-1"})
t = list_tickets()[0]
check("в обращении видно, кто написал", t["author"] == "Петров Илья, 10А", t)
anon = new_client("10.1.0.77")
anon.post("/api/chat", json={"message": "меня травят одноклассники", "session_id": "anon-session-2"})
check("без входа — аноним", list_tickets()[0]["author"] is None, list_tickets()[0])

# 12. Банк заданий и практика
b_student = student.get("/api/bank").get_json()["bank"]
b_teacher = teacher.get("/api/bank").get_json()["bank"]
check("ученик получает банк без ответов", b_student and all("a" not in t and "s" not in t for t in b_student), b_student[:1])
check("учитель получает банк с ответами", all("a" in t for t in b_teacher))
r = student.post("/api/practice/check", json={"idx": 0, "answer": "15"}).get_json()
check("практика: верный ответ проверяет сервер", r["correct"] is True, r)
r = student.post("/api/practice/check", json={"idx": 0, "answer": "16"}).get_json()
check("практика: неверный — подсказка без ответа", r["correct"] is False and "15" not in str(r), r)
check("без входа банк закрыт", new_client("10.1.0.99").get("/api/bank").status_code == 401)

# 13. Пароли: сброс учителем, обязательная смена, смена в профиле
phone = new_client("10.1.0.20")  # «второе устройство» ученика
phone.post("/api/login", json={"role": "student", "surname": "Смирнова", "name": "Аня", "cls": "10А", "pw": "anya-2010"})
check("на втором устройстве вошла", phone.get("/api/me").get_json()["user"] is not None)
anya_id = [x for x in teacher.get("/api/students").get_json()["students"] if x["surname"] == "Смирнова"][0]["id"]
r = student.post(f"/api/students/{anya_id}/reset-password", json={})
check("ученик не может сбросить пароль другому", r.status_code == 403, r.status_code)
temp = teacher.post(f"/api/students/{anya_id}/reset-password", json={}).get_json()["temp_password"]
check("учитель получает временный пароль", len(temp) == 14 and temp.count("-") == 2, temp)
check("после сброса старые входы не действуют", phone.get("/api/me").get_json()["user"] is None)
r = phone.post("/api/login", json={"role": "student", "surname": "Смирнова", "name": "Аня", "cls": "10А", "pw": "anya-2010"})
check("старый пароль больше не подходит", r.status_code == 401)
r = phone.post("/api/login", json={"role": "student", "surname": "Смирнова", "name": "Аня", "cls": "10А", "pw": temp}).get_json()
check("вход по временному паролю → нужно сменить", r["ok"] and r["user"]["must_change"], r)
check("пока не сменила — ДЗ недоступно", phone.get("/api/homework").status_code == 403)
r = phone.post("/api/password", json={"new": "123"})
check("короткий новый пароль отклонён", r.status_code == 400, r.get_json())
r = phone.post("/api/password", json={"new": "anya-new-2026"}).get_json()
check("новый пароль сохранён без старого", r["ok"] and not r["user"]["must_change"], r)
check("после смены всё доступно", phone.get("/api/homework").status_code == 200)
r = phone.post("/api/password", json={"old": "неверный", "new": "anya-new-2027"})
check("смена в профиле требует текущий пароль", r.status_code == 400 and "Текущий" in r.get_json()["error"], r.get_json())
r = phone.post("/api/password", json={"old": "anya-new-2026", "new": "anya-new-2027"}).get_json()
check("смена в профиле с верным текущим паролем", r["ok"], r)
check("это устройство осталось в аккаунте", phone.get("/api/me").get_json()["user"] is not None)
with accounts.connect() as conn:
    t_id = conn.execute("SELECT id FROM users WHERE role='teacher' AND surname='Ли'").fetchone()["id"]
check("учителю нельзя сбросить пароль через раздел учеников", teacher.post(f"/api/students/{t_id}/reset-password", json={}).status_code == 403)

# 14. Чат с преподавателем
ilya_id = student.get("/api/me").get_json()["user"]["id"]
r = student.post("/api/messages", json={"text": "Не понимаю задачу про проценты"})
check("ученик пишет учителю", r.get_json()["ok"], r.get_json())
check("пустое сообщение не уходит", student.post("/api/messages", json={"text": "  "}).status_code == 400)
check("у учителя 1 непрочитанное", teacher.get("/api/messages/unread").get_json()["unread"] == 1)
th = teacher.get("/api/threads").get_json()["threads"]
check("учитель видит переписку с непрочитанным", th[0]["student"] == "Петров Илья" and th[0]["unread"] == 1, th)
m = teacher.get(f"/api/messages?student={ilya_id}").get_json()["messages"]
check("учитель читает сообщение", m[-1]["text"] == "Не понимаю задачу про проценты" and not m[-1]["mine"], m)
check("после чтения непрочитанных нет", teacher.get("/api/messages/unread").get_json()["unread"] == 0)
teacher.post("/api/messages", json={"student_id": ilya_id, "text": "Разберём завтра на уроке"})
check("у ученика 1 непрочитанный ответ", student.get("/api/messages/unread").get_json()["unread"] == 1)
m = student.get("/api/messages").get_json()["messages"]
check("ученик видит ответ и имя-отчество учителя", m[-1]["from"] == "Мария Петровна" and not m[-1]["mine"], m[-1])
last = m[-1]["id"]
check("новых после последнего нет", student.get(f"/api/messages?after={last}").get_json()["messages"] == [])
check("ученик не видит переписку другого ученика",
      "Не понимаю" not in str(phone.get(f"/api/messages?student={ilya_id}").get_json()) and phone.get("/api/me").get_json()["user"] is not None)
check("ученику список переписок недоступен", student.get("/api/threads").status_code == 403)
r = teacher.post("/api/messages", json={"student_id": t_id, "text": "Коллеге"})
check("учитель не пишет учителю", r.status_code == 400, r.get_json())
r = teacher.post("/api/messages", json={"student_id": t_id, "text": "Коллеге"})
check("учитель не может писать «ученику», который учитель", r.status_code == 400, r.get_json())
codes = [student.post("/api/messages", json={"text": f"спам {i}"}).status_code for i in range(21)]
check("не больше 20 сообщений в минуту", 429 in codes, codes[-3:])

# 15. Ученики распределяются по учителям их классов
li = new_client("10.1.0.30")
li.post("/api/login", json={"role": "teacher", "surname": "Ли", "name": "Анна", "patronymic": "", "pw": "teacher-pass-2"})
check("у нового учителя классов нет", li.get("/api/classes").get_json()["classes"] == [])
check("чужой класс: ДЗ не видно", li.get("/api/homework?cls=10А").status_code == 403)
check("чужой класс: рейтинг не виден", li.get("/api/rating?cls=10А").status_code == 403)
check("чужой класс: прогресс не виден", li.get("/api/progress?cls=10А").status_code == 403)
check("чужие ученики не видны", li.get("/api/students").get_json()["students"] == [])
check("чужие переписки не видны", li.get("/api/threads").get_json()["threads"] == [])
check("чужую переписку не открыть", li.get(f"/api/messages?student={ilya_id}").status_code == 403)
check("чужому ученику не написать", li.post("/api/messages", json={"student_id": ilya_id, "text": "Привет"}).status_code == 400)
check("чужому ученику не сбросить пароль", li.post(f"/api/students/{ilya_id}/reset-password", json={}).status_code == 403)
check("чужое ДЗ не удалить", li.delete(f"/api/homework/{hw_id}", json={}).status_code == 403)
check("ученик видит только учителя своего класса", student.get("/api/my-teachers").get_json()["teachers"] == ["Мария Петровна"])
li.post("/api/classes", json={"cls": "10А"})
check("второй учитель добавил 10А и видит его учеников",
      [x["surname"] for x in li.get("/api/students").get_json()["students"]] == ["Петров", "Смирнова"])
check("и переписку класса", li.get("/api/threads").get_json()["threads"][0]["student"] == "Петров Илья")
check("ученик видит обоих учителей", student.get("/api/my-teachers").get_json()["teachers"] == ["Анна", "Мария Петровна"])
li.delete("/api/classes", json={"cls": "10А"})
check("убрал класс — доступ пропал", li.get("/api/homework?cls=10А").status_code == 403 and li.get("/api/students").get_json()["students"] == [])
check("а ДЗ класса осталось", len(teacher.get("/api/homework?cls=10А").get_json()["homework"]) == 1)

print(f"\nИтого: {passed} PASS, {failed} FAIL")
