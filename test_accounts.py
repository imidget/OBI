"""Проверка аккаунтов, ДЗ и баллов на сервере: python test_accounts.py

Работает на отдельной временной базе, настоящие аккаунты не трогает.
"""

import os
import tempfile

os.environ["DB_FILE"] = os.path.join(tempfile.mkdtemp(), "test.db")
os.environ["TEACHER_INVITE_CODE"] = "test-invite-42"
os.environ["OPERATOR_PASSWORD"] = "test-password-123"
os.environ["PHOTO_DIR"] = tempfile.mkdtemp()  # фото из теста — во временную папку

from datetime import datetime  # noqa: E402

import accounts  # noqa: E402
import server  # noqa: E402
from testkit import hand_in, save  # noqa: E402
from tickets import list_tickets  # noqa: E402

server.accounts.check_class_code = lambda cls, code: None  # код класса проверяет test_roster.py
server.accounts.request_teacher_class = server.accounts.add_teacher_class  # подтверждение классов проверяет test_approval.py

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
T_DATA = {"role": "teacher", "subjects": "Математика", "surname": "Иванова", "name": "Мария", "patronymic": "Петровна", "pw": "teacher-pass-1"}
r = teacher.post("/api/register", json=T_DATA)
check("учитель без кода не регистрируется", r.status_code == 400 and "код" in r.get_json()["error"], r.get_json())
r = teacher.post("/api/register", json={**T_DATA, "code": "test-invite-42"})
t_user = r.get_json().get("user", {})
check("учитель регистрируется по ФИО с кодом",
      r.get_json()["ok"] and t_user.get("patronymic") == "Петровна" and "login" not in t_user, r.get_json())
r = new_client("10.1.0.4").post("/api/register", json={"role": "teacher", "subjects": "Математика", "surname": "Ли", "name": "Анна", "patronymic": "",
                                                      "pw": "teacher-pass-2", "code": "test-invite-42"})
check("учитель без отчества тоже регистрируется", r.get_json()["ok"], r.get_json())
r = new_client("10.1.0.5").post("/api/register", json={"role": "teacher", "subjects": "Математика", "surname": "Иванова", "name": "Мария",
                                                      "patronymic": "Петровна", "pw": "x" * 12, "code": "test-invite-42"})
check("второй учитель с тем же ФИО не создаётся", r.status_code == 400, r.get_json())
t2 = new_client("10.1.0.6")
r = t2.post("/api/login", json={"role": "teacher", "subjects": "Математика", "surname": "иванова ", "name": "МАРИЯ", "patronymic": "петровна", "pw": "teacher-pass-1"})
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
check("ответов и решений у ученика нет", "40" not in str(hw[0]["tasks"]) and "Половина" not in str(hw), hw)
hw_id = hw[0]["id"]

# 6. Проверка ответа и баллы — на сервере
r = save(student, hw_id, 0, "41")
check("ответ сохранён, верно ли — не сказано", r["ok"] and "correct" not in r and "40" not in str(r), r)
r = hand_in(student, hw_id, "40", "31")
check("завершил: 1 из 2 верно — +3 балла из 6", r["done"] == 1 and r["awarded"] == 3 and r["max"] == 6, r)
r = student.post("/api/homework/finish", json={"hw_id": hw_id})
check("повторно баллы не начисляются", r.status_code == 400 and student.get("/api/me").get_json()["user"]["pts"] == 3, r.get_json())
check("баллы видны в профиле", student.get("/api/me").get_json()["user"]["pts"] == 3)
hw = student.get("/api/homework").get_json()["homework"]
check("решённое задание отмечено", hw[0]["tasks"][0]["solved"] and not hw[0]["tasks"][1]["solved"], hw)

# 7. Чужой класс
teacher.post("/api/classes", json={"cls": "11Б"})
teacher.post("/api/homework", json={"cls": "11Б", "title": "Для 11Б", "text": "x"})
hw_11b = teacher.get("/api/homework?cls=11Б").get_json()["homework"][0]["id"]
r = student.post("/api/homework/save", json={"hw_id": hw_11b, "idx": 0, "answer": "1"})
check("задание чужого класса недоступно", r.status_code == 400, r.get_json())

# 8. Сроки и баллы
from zoneinfo import ZoneInfo  # noqa: E402
msk = ZoneInfo("Europe/Moscow")
check("сдал в срок → 3 из 3, 50 из 50", accounts.points_for(50, "2026-12-22", datetime(2026, 12, 22, 23, 0, tzinfo=msk)) == 50 and accounts.points_for(3, "2026-12-22", datetime(2026, 12, 22, 23, 0, tzinfo=msk)) == 3)
check("опоздал на 12 часов → половина, 2 из 3", accounts.points_for(3, "2026-12-22", datetime(2026, 12, 23, 12, 0, tzinfo=msk)) == 2)
check("опоздал больше чем на 24 часа → 0", accounts.points_for(3, "2026-12-22", datetime(2026, 12, 24, 1, 0, tzinfo=msk)) == 0)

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
check("практика: неверный — без ответа, решения и подсказки", r["correct"] is False and "15" not in str(r) and "hint" not in r, r)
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

# 14. Чат с преподавателем: отдельная переписка с каждым учителем
ilya_id = student.get("/api/me").get_json()["user"]["id"]
maria_id = teacher.get("/api/me").get_json()["user"]["id"]
tl = student.get("/api/chat/teachers").get_json()["teachers"]
check("ученик видит список своих учителей", [t["name"] for t in tl] == ["Мария Петровна"] and tl[0]["id"] == maria_id, tl)
r = student.post("/api/messages", json={"text": "Не понимаю задачу про проценты"})
check("без выбора учителя сообщение не уходит", r.status_code == 400, r.get_json())
r = student.post("/api/messages", json={"teacher_id": maria_id, "text": "Не понимаю задачу про проценты"})
check("ученик пишет выбранному учителю", r.get_json()["ok"], r.get_json())
check("пустое сообщение не уходит", student.post("/api/messages", json={"teacher_id": maria_id, "text": "  "}).status_code == 400)
check("у учителя 1 непрочитанное", teacher.get("/api/messages/unread").get_json()["unread"] == 1)
cl = teacher.get("/api/chat/classes").get_json()["classes"]
check("учитель: классы с непрочитанными", {"cls": "10А", "unread": 1} in cl, cl)
st = teacher.get("/api/chat/students?cls=10А").get_json()["students"]
check("учитель: ученики класса, сверху — с новым сообщением", st[0]["student"] == "Петров Илья" and st[0]["unread"] == 1 and len(st) == 2, st)
m = teacher.get(f"/api/messages?student={ilya_id}").get_json()["messages"]
check("учитель читает сообщение", m[-1]["text"] == "Не понимаю задачу про проценты" and not m[-1]["mine"], m)
check("после чтения непрочитанных нет", teacher.get("/api/messages/unread").get_json()["unread"] == 0)
teacher.post("/api/messages", json={"student_id": ilya_id, "text": "Разберём завтра на уроке"})
check("у ученика 1 непрочитанный ответ", student.get("/api/messages/unread").get_json()["unread"] == 1)
check("и он виден у нужного учителя в списке", student.get("/api/chat/teachers").get_json()["teachers"][0]["unread"] == 1)
m = student.get(f"/api/messages?teacher={maria_id}").get_json()["messages"]
check("ученик видит ответ и имя-отчество учителя", m[-1]["from"] == "Мария Петровна" and not m[-1]["mine"], m[-1])
last = m[-1]["id"]
check("новых после последнего нет", student.get(f"/api/messages?teacher={maria_id}&after={last}").get_json()["messages"] == [])
check("ученик не видит переписку другого ученика",
      "Не понимаю" not in str(phone.get(f"/api/messages?teacher={maria_id}").get_json()) and phone.get("/api/me").get_json()["user"] is not None)
check("ученику выбор класса недоступен", student.get("/api/chat/classes").status_code == 403)
r = teacher.post("/api/messages", json={"student_id": t_id, "text": "Коллеге"})
check("учитель не пишет учителю", r.status_code == 400, r.get_json())
r = student.post("/api/messages", json={"teacher_id": t_id, "text": "Здравствуйте"})
check("ученик не пишет учителю, который не ведёт его класс", r.status_code == 400, r.get_json())
codes = [student.post("/api/messages", json={"teacher_id": maria_id, "text": f"спам {i}"}).status_code for i in range(21)]
check("не больше 20 сообщений в минуту", 429 in codes, codes[-3:])

# 15. Ученики распределяются по учителям их классов
li = new_client("10.1.0.30")
li.post("/api/login", json={"role": "teacher", "subjects": "Математика", "surname": "Ли", "name": "Анна", "patronymic": "", "pw": "teacher-pass-2"})
check("у нового учителя классов нет", li.get("/api/classes").get_json()["classes"] == [])
check("чужой класс: ДЗ не видно", li.get("/api/homework?cls=10А").status_code == 403)
check("чужой класс: рейтинг не виден", li.get("/api/rating?cls=10А").status_code == 403)
check("чужой класс: прогресс не виден", li.get("/api/progress?cls=10А").status_code == 403)
check("чужие ученики не видны", li.get("/api/students").get_json()["students"] == [])
check("чужие классы в чате не видны", li.get("/api/chat/classes").get_json()["classes"] == [] and li.get("/api/chat/students?cls=10А").status_code == 403)
check("чужую переписку не открыть", li.get(f"/api/messages?student={ilya_id}").status_code == 403)
check("чужому ученику не написать", li.post("/api/messages", json={"student_id": ilya_id, "text": "Привет"}).status_code == 400)
check("чужому ученику не сбросить пароль", li.post(f"/api/students/{ilya_id}/reset-password", json={}).status_code == 403)
check("чужое ДЗ не удалить", li.delete(f"/api/homework/{hw_id}", json={}).status_code == 403)
check("ученик видит только учителя своего класса", student.get("/api/my-teachers").get_json()["teachers"] == ["Мария Петровна"])
li.post("/api/classes", json={"cls": "10А"})
check("второй учитель добавил 10А и видит его учеников",
      [x["surname"] for x in li.get("/api/students").get_json()["students"]] == ["Петров", "Смирнова"])
check("но переписку Марии Петровны с учеником не видит",
      li.get(f"/api/messages?student={ilya_id}").get_json()["messages"] == [] and bool(teacher.get(f"/api/messages?student={ilya_id}").get_json()["messages"]))
li_id = li.get("/api/me").get_json()["user"]["id"]
import ratelimit  # noqa: E402
ratelimit.reset(f"msg:{ilya_id}")  # после проверки лимита в разделе 14
student.post("/api/messages", json={"teacher_id": li_id, "text": "Анна, вопрос по истории"})
check("ученик пишет второму учителю — отдельная переписка",
      "истории" in str(li.get(f"/api/messages?student={ilya_id}").get_json()) and "истории" not in str(teacher.get(f"/api/messages?student={ilya_id}").get_json()))
check("ученик видит обоих учителей", student.get("/api/my-teachers").get_json()["teachers"] == ["Анна", "Мария Петровна"])
li.delete("/api/classes", json={"cls": "10А"})
check("убрал класс — доступ пропал", li.get("/api/homework?cls=10А").status_code == 403 and li.get("/api/students").get_json()["students"] == [])
check("а ДЗ класса осталось", len(teacher.get("/api/homework?cls=10А").get_json()["homework"]) == 1)

# 16. Подарочки, история баллов, продление, правка баллов
import io  # noqa: E402
from PIL import Image  # noqa: E402
check("ученик не может начислить себе баллы", student.post(f"/api/students/{ilya_id}/points", json={"delta": 500, "reason": "хочу"}).status_code == 403)
r = teacher.post(f"/api/students/{ilya_id}/points", json={"delta": 300, "bonus": 300, "reason": "Олимпиада"})
check("учитель начисляет баллы с причиной", r.get_json()["ok"], r.get_json())
check("без причины нельзя", teacher.post(f"/api/students/{ilya_id}/points", json={"delta": 5, "reason": ""}).status_code == 400)
check("нельзя увести баллы в минус", teacher.post(f"/api/students/{ilya_id}/points", json={"delta": -9999, "reason": "x"}).status_code == 400)
h = student.get("/api/points/history").get_json()["history"]
check("история: начисление учителем с причиной", h[0]["delta"] == 300 and "Олимпиада" in h[0]["reason"] and "Мария" in h[0]["reason"], h[:2])
check("история: баллы за ДЗ тоже там", any("Проценты" in x["reason"] for x in h), h)
g = student.get("/api/gifts").get_json()
check("каталог подарков", [i["code"] for i in g["items"]][:4] == ["smile", "photo", "extension", "course"] and g["bonus"] == 303, g["bonus"])
r = student.post("/api/gifts/buy", json={"code": "smile", "emoji": "🦊"}).get_json()
check("купил смайлик", r["ok"] and r["user"]["emoji"] == "🦊" and r["user"]["bonus"] == 273 and r["user"]["pts"] == 303, r)
check("второй раз смайлик не покупается", student.post("/api/gifts/buy", json={"code": "smile"}).status_code == 400)
check("смайлик можно сменить бесплатно", student.post("/api/profile/emoji", json={"emoji": "🚀"}).get_json()["ok"])
check("смайлик виден в рейтинге", student.get("/api/rating").get_json()["rating"][0]["emoji"] == "🚀")
# фото
buf = io.BytesIO(); Image.new("RGB", (800, 600), (200, 100, 50)).save(buf, "PNG"); png = buf.getvalue()
r = student.post("/api/profile/photo", data={"photo": (io.BytesIO(png), "me.png")}, headers={"X-Vektor": "1"})
check("фото без покупки не загрузить", r.status_code == 400, r.get_json())
student.post("/api/gifts/buy", json={"code": "photo"})
r = student.post("/api/profile/photo", data={"photo": (io.BytesIO(png), "me.png")})
check("фото без защитного заголовка отклонено", r.status_code == 400, r.status_code)
r = student.post("/api/profile/photo", data={"photo": (io.BytesIO(b"not an image"), "x.png")}, headers={"X-Vektor": "1"})
check("не-картинка отклонена", r.status_code == 400, r.get_json())
r = student.post("/api/profile/photo", data={"photo": (io.BytesIO(png), "me.png")}, headers={"X-Vektor": "1"})
check("фото загружено", r.get_json()["ok"], r.get_json())
img = student.get(f"/api/photo/{ilya_id}")
check("фото уменьшено до 256×256 и пересохранено в JPEG", img.status_code == 200 and Image.open(io.BytesIO(img.data)).size == (256, 256) and img.data[:2] == b"\xff\xd8")
check("одноклассница видит фото", phone.get(f"/api/photo/{ilya_id}").status_code == 200)
check("чужой учитель не видит фото", li.get(f"/api/photo/{ilya_id}").status_code == 404)
# продление (завершённое ДЗ продлевать незачем — выдаём новое)
teacher.post("/api/homework", json={"cls": "10А", "title": "Проценты-2", "due": "2099-12-31", "tasks": [{"q": "1", "a": "1"}]})
hw_id = student.get("/api/homework").get_json()["homework"][0]["id"]
ext = student.get("/api/gifts").get_json()["extendable"]
check("ДЗ со сроком можно продлить", [x["id"] for x in ext] == [hw_id], ext)
r = student.post("/api/gifts/buy", json={"code": "extension", "hw_id": hw_id}).get_json()
check("продление куплено: срок +2 дня", r["ok"] and "02.01.2100" in r["message"], r)
hw = student.get("/api/homework").get_json()["homework"]
check("у ученика новый личный срок", hw[0]["due"] == "2100-01-02" and hw[0]["extended"] == "gift", hw[0])
check("у учителя общий срок не изменился", teacher.get("/api/homework?cls=10А").get_json()["homework"][0]["due"] == "2099-12-31")
check("второе продление того же ДЗ нельзя", student.post("/api/gifts/buy", json={"code": "extension", "hw_id": hw_id}).status_code == 400)
# курс и бонус учителя → сообщение учителям
r = teacher.post("/api/bonuses", json={"cls": "10А", "title": "+1 к оценке за четверть", "price": 20}).get_json()
check("учитель добавил бонус классу", r["ok"], r)
check("чужому классу бонус не добавить", li.post("/api/bonuses", json={"cls": "10А", "title": "x", "price": 1}).status_code == 400)
items = student.get("/api/gifts").get_json()["items"]
bonus = [i for i in items if i.get("from_teacher")][0]
r = student.post("/api/gifts/buy", json={"code": "bonus", "bonus_id": bonus["bonus_id"]}).get_json()
check("ученик купил бонус учителя", r["ok"], r)
m = teacher.get(f"/api/messages?student={ilya_id}").get_json()["messages"]
check("учитель получил сообщение о покупке", "+1 к оценке" in m[-1]["text"], m[-1])
p = teacher.get("/api/bonuses?cls=10А").get_json()["purchases"]
check("учитель видит покупки класса", p[0]["title"] == "+1 к оценке за четверть" and p[0]["surname"] == "Петров", p[:1])
pts_now = student.get("/api/me").get_json()["user"]["bonus"]
check("баллы (рейтинг) от покупок не меняются", student.get("/api/me").get_json()["user"]["pts"] == 303)
check("бонусы списаны верно: 303 − 30 − 50 − 80 − 20 = 123", pts_now == 123, pts_now)
check("баланс сходится с историей", [sum(x[k] for x in student.get("/api/points/history").get_json()["history"]) for k in ("delta", "bonus")] == [303, pts_now])
r = student.post("/api/gifts/buy", json={"code": "course"})
check("на курс (150) баллов не хватает", r.status_code == 400 and "Не хватает" in r.get_json()["error"], r.get_json())
# продление учителем
anya = phone.get("/api/me").get_json()["user"]["id"]
r = teacher.post(f"/api/homework/{hw_id}/extend", json={"student_id": anya, "due": "2100-03-01"}).get_json()
check("учитель продлил срок ученице", r["ok"], r)
check("у ученицы личный срок от учителя", phone.get("/api/homework").get_json()["homework"][0]["extended"] == "teacher")
check("чужой учитель не продлевает", li.post(f"/api/homework/{hw_id}/extend", json={"student_id": anya, "due": "2100-03-01"}).status_code == 400)
# лимит 40
import accounts as acc  # noqa: E402
for i in range(38):
    acc.register("student", {"surname": f"Тест{chr(1072 + i % 32)}", "name": f"Ученик{chr(1072 + i // 32)}", "cls": "10А", "pw": "pass123"})
r = new_client("10.1.0.50").post("/api/register", json={"role": "student", "surname": "Лишний", "name": "Ученик", "cls": "10А", "pw": "pass123"})
check("41-го ученика в класс не записать", r.status_code == 400 and "40" in r.get_json()["error"], r.get_json())

# 17. Бот знает данные ученика и передаёт вопросы учителям класса в чат
r = student.post("/api/chat", json={"message": "сколько у меня баллов?", "session_id": "s-17"}).get_json()
check("бот называет настоящие баллы и место", "303 балл" in r["reply"] and "Подарочков»: 123" in r["reply"] and "место" in r["reply"], r["reply"])
r = student.post("/api/chat", json={"message": "какие у меня дз?", "session_id": "s-17"}).get_json()
check("бот перечисляет ДЗ с личным сроком", "Проценты" in r["reply"] and "02.01.2100" in r["reply"] and "продлено" in r["reply"], r["reply"])
r = new_client("10.1.0.80").post("/api/chat", json={"message": "сколько у меня баллов?", "session_id": "s-18"}).get_json()
check("без входа — только подсказка, где смотреть", "Профил" in r["reply"] and "130" not in r["reply"], r["reply"])
r = student.post("/api/chat", json={"message": "продлите мне дедлайн, я болел", "session_id": "s-17"}).get_json()
check("вопрос «для учителя» ушёл в чат учителей", "Чат с преподавателем" in r["reply"] and r["handed_off"] is False, r)
m = teacher.get(f"/api/messages?student={ilya_id}").get_json()["messages"]
check("учитель видит вопрос в «Чате с учениками»", "продлите мне дедлайн" in m[-1]["text"] and "ботом" in m[-1]["text"], m[-1]["text"])
before = len(list_tickets(1000))
new_client("10.1.0.81").post("/api/chat", json={"message": "продлите мне дедлайн, я болел", "session_id": "s-19"})
check("без входа — как раньше, обращение в панель", len(list_tickets(1000)) == before + 1)
lonely = new_client("10.1.0.82")
lonely.post("/api/register", json={"role": "student", "surname": "Одинокий", "name": "Ученик", "cls": "5Я", "pw": "pass123"})
before = len(list_tickets(1000))
r = lonely.post("/api/chat", json={"message": "продлите мне дедлайн, я болел", "session_id": "s-20"}).get_json()
check("у класса нет учителя — обращение в панель", len(list_tickets(1000)) == before + 1 and r["handed_off"], r)

# 18. Работа над ошибками, мотивация, избранное
hw_id = next(h["id"] for h in student.get("/api/homework").get_json()["homework"] if h["title"] == "Проценты")
rv = student.get("/api/review").get_json()["items"]
check("ошибка в ДЗ попала в «Работу над ошибками»", any(x["kind"] == "hw" and x["idx"] == 1 and x["last_answer"] == "31" for x in rv), rv)
student.post("/api/homework/check", json={"hw_id": hw_id, "idx": 1, "answer": "30"})
rv = student.get("/api/review").get_json()["items"]
check("после верного ответа задание пропало из списка", not any(x["kind"] == "hw" and x["idx"] == 1 for x in rv), rv)
student.post("/api/practice/check", json={"idx": 2, "answer": "1"})
rv = student.get("/api/review").get_json()["items"]
check("ошибка в практике тоже там", any(x["kind"] == "practice" and x["idx"] == 2 for x in rv), rv)
student.post("/api/practice/check", json={"idx": 2, "answer": "2040"})
check("исправил в практике — пропало", not any(x["kind"] == "practice" and x["idx"] == 2 for x in student.get("/api/review").get_json()["items"]))
mo = student.get("/api/motivation").get_json()
check("мотивация: серия и цель недели по настоящим ответам", mo["streak"] >= 1 and mo["today_done"] and mo["week_done"] >= 3, mo)
mk = teacher.get("/api/mistakes?cls=10А").get_json()["items"]
check("учитель видит, где класс ошибается", mk and mk[0]["students"] >= 1, mk)
check("чужому учителю ошибки класса не видны", li.get("/api/mistakes?cls=10А").status_code == 403)
student.post("/api/favorites", json={"kind": "practice", "idx": 5, "on": True})
student.post("/api/favorites", json={"kind": "hw", "hw_id": hw_id, "idx": 0, "on": True})
fv = student.get("/api/favorites").get_json()["items"]
check("избранное: задача практики и задание ДЗ", {(f["kind"], f["idx"]) for f in fv} == {("practice", 5), ("hw", 0)}, fv)
check("в избранное нельзя чужое ДЗ", student.post("/api/favorites", json={"kind": "hw", "hw_id": hw_11b, "idx": 0, "on": True}).status_code == 400)
student.post("/api/favorites", json={"kind": "practice", "idx": 5, "on": False})
check("убрал из избранного", len(student.get("/api/favorites").get_json()["items"]) == 1)

# 19. Главная-сводка
d = student.get("/api/dashboard").get_json()
check("сводка ученика: баллы, место, события", bool(d["ok"] and d["pts"] == student.get("/api/me").get_json()["user"]["pts"] and d["place"] and d["events"]), {k: d.get(k) for k in ("pts", "place")})
check("события по времени, новые сверху", [e["at"] for e in d["events"]] == sorted([e["at"] for e in d["events"]], reverse=True), d["events"][:3])
d = teacher.get("/api/dashboard").get_json()
check("сводка учителя: только его классы", {c["cls"] for c in d["classes"]} == set(teacher.get("/api/classes").get_json()["classes"]), d["classes"])
check("сводка учителя: число учеников в классах", any(c["students"] for c in d["classes"]), d["classes"])
check("сводка учителя не отмечает сообщения прочитанными", teacher.get("/api/messages/unread").get_json()["unread"] == d["unread"])
check("сводка без входа закрыта", new_client("10.1.0.99").get("/api/dashboard").status_code == 401)

print(f"\nИтого: {passed} PASS, {failed} FAIL")
