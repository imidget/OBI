"""Проверка: чужие ошибки с паролем не закрывают вход хозяину аккаунта и всей школе. python test_login.py"""

import os
import tempfile

os.environ["DB_FILE"] = os.path.join(tempfile.mkdtemp(), "test.db")
os.environ["TEACHER_INVITE_CODE"] = "code-1"
os.environ["OPERATOR_PASSWORD"] = "test-password-123"
os.environ["PRODUCTION"] = "0"

import platform_api  # noqa: E402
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


def clear():
    with connect() as conn:
        conn.execute("DELETE FROM hits")


MARIA = {"role": "teacher", "surname": "Иванова", "name": "Мария", "patronymic": "Петровна", "pw": "x" * 12}
ILYA = {"role": "student", "surname": "Петров", "name": "Илья", "cls": "9А", "pw": "pass123"}


def login(c, who, pw=None):
    return c.post("/api/login", json={**who, **({"pw": pw} if pw else {})}).status_code


SCHOOL = "10.30.0.1"      # у всей школы один адрес
maria, ilya = client(SCHOOL), client(SCHOOL)
maria.post("/api/register", json={**MARIA, "subjects": "Алгебра", "code": "code-1"})
maria.post("/api/classes", json={"cls": "9А"})
ilya_id = ilya.post("/api/register", json=ILYA).get_json()["user"]["id"]

# 1. Шутник из той же школы ошибается 8 раз
joker = client(SCHOOL)
codes = [login(joker, MARIA, "неверный") for _ in range(9)]
check("после 8 ошибок шутнику вход закрыт", codes == [401] * 8 + [429], codes)
maria.post("/api/logout", json={})
check("учитель на своём компьютере входит", login(maria, MARIA) == 200)
check("и ученик со своего устройства входит", login(ilya, ILYA) == 200)
check("с другого адреса вход тоже открыт", login(client("10.30.0.2"), MARIA) == 200)
check("с нового устройства из этой же школы — надо подождать", login(client(SCHOOL), MARIA) == 429)
r = client(SCHOOL).post("/api/login", json=MARIA).get_json()["error"]
check("учителю советуют администратора, а не учителя", "администратора" in r, r)

# 2. Много ошибок со школьного адреса: вход другим не закрывается
clear()
for i in range(60):   # 60 учеников опечатались по разу
    login(client(SCHOOL), {**ILYA, "surname": "Опечатка" + "абвгдежзик"[i % 10] + "лмнопр"[i // 10]}, "неверный")
check("60 чужих опечаток в школе — новый ученик входит", login(client(SCHOOL), ILYA) == 200)
for i in range(40):
    login(client(SCHOOL), {**ILYA, "surname": "Перебор" + "абвгдежзик"[i % 10] + "лмно"[i // 10]}, "неверный")
check("100 ошибок с адреса — новым устройствам закрыто", login(client(SCHOOL), ILYA) == 429)
check("а знакомым устройствам — открыто", login(ilya, ILYA) == 200 and login(maria, MARIA) == 200)

# 3. Подбор с разных адресов
clear()
codes = [login(client(f"10.31.{i // 7}.1"), MARIA, "неверный") for i in range(42)]   # по 7 ошибок с адреса
check("подбор с разных адресов останавливается на 40-й ошибке", codes[:40] == [401] * 40 and codes[40] == 429, codes)
check("новое устройство ждёт", login(client("10.32.0.1"), MARIA) == 429)
check("хозяин на знакомом устройстве входит", login(maria, MARIA) == 200)

# 4. Знакомое устройство — не лазейка
clear()
codes = [login(maria, MARIA, "неверный") for _ in range(9)]
check("на знакомом устройстве тоже только 8 ошибок", codes == [401] * 8 + [429], codes)
check("другому аккаунту на нём это не мешает", login(maria, ILYA) == 200)
clear()
stranger = client("10.33.0.1")
login(stranger, ILYA)     # вошёл в свой аккаунт
[login(stranger, MARIA, "неверный") for _ in range(8)]
check("вход в свой аккаунт не делает устройство знакомым для чужого", login(stranger, MARIA) == 429)
fake = client("10.33.0.2")
fake.set_cookie(platform_api.DEVICE_COOKIE, "eyJkIjoiMSIsInUiOlsxXX0.fake.signature")
[login(fake, MARIA, "неверный") for _ in range(8)]
check("поддельная отметка устройства не действует и ничего не ломает", login(fake, MARIA) == 429)
only_cookie = client("10.33.0.3")
only_cookie.set_cookie(platform_api.DEVICE_COOKIE, maria.get_cookie(platform_api.DEVICE_COOKIE).value)
check("сама отметка без пароля не впускает", only_cookie.get("/api/homework?cls=9А").status_code == 401)
header = client("10.33.0.4").post("/api/login", json=ILYA).headers.getlist("Set-Cookie")
header = next(h for h in header if h.startswith(platform_api.DEVICE_COOKIE))
check("отметка недоступна скриптам и чужим сайтам", "HttpOnly" in header and "SameSite=Lax" in header, header)

# 5. Удачный вход и сброс пароля
clear()
forgot = client("10.34.0.1")
[login(forgot, ILYA, "неверный") for _ in range(7)]
check("7 ошибок, потом верный пароль — вход открыт", login(forgot, ILYA) == 200)
forgot = client("10.34.0.2")
[login(forgot, ILYA, "неверный") for _ in range(8)]
check("ученик забыл пароль: вход закрыт", login(forgot, ILYA) == 429)
login(maria, MARIA)
temp = maria.post(f"/api/students/{ilya_id}/reset-password", json={}).get_json()["temp_password"]
check("учитель сбросил пароль — можно войти сразу, не ждать 15 минут", login(forgot, ILYA, temp) == 200)
nobody = {**ILYA, "surname": "Никто"}
codes = [login(client("10.35.0.1"), nobody, "неверный") for _ in range(9)]
check("несуществующий аккаунт ведёт себя так же — не подсказывает, кто зарегистрирован", codes == [401] * 8 + [429], codes)

print(f"\nИтого: {passed} PASS, {failed} FAIL")
raise SystemExit(1 if failed else 0)
