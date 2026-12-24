"""Проверка админки /admin: python test_admin.py (на временной базе)."""

import os
import re
import tempfile

os.environ["DB_FILE"] = os.path.join(tempfile.mkdtemp(), "test.db")
os.environ["TEACHER_INVITE_CODE"] = "env-code-1"
os.environ["ADMIN_PASSWORD"] = "admin-password-long-1"
os.environ["OPERATOR_PASSWORD"] = "test-password-123"

import accounts  # noqa: E402
import server  # noqa: E402

server.accounts.check_class_code = lambda cls, code: None  # код класса проверяет test_roster.py

passed = failed = 0


def check(name, ok, detail=""):
    global passed, failed
    passed += ok
    failed += not ok
    print("PASS" if ok else "FAIL", name, "" if ok else f"\n     {detail}")


def token(client, path="/admin"):
    return re.search(r'name="csrf" value="([^"]+)"', client.get(path).get_data(as_text=True)).group(1)


admin = server.app.test_client()
admin.environ_base["REMOTE_ADDR"] = "10.2.0.1"
check("без входа — форма пароля", "Администратор платформы" in admin.get("/admin").get_data(as_text=True))
r = admin.post("/admin/invite", data={"action": "new", "csrf": token(admin)})
check("без входа действия не работают", r.status_code == 302 and accounts.invite_code() == "env-code-1")

bad = server.app.test_client(); bad.environ_base["REMOTE_ADDR"] = "10.2.0.9"
t = token(bad)
codes = [bad.post("/admin/login", data={"password": f"x{i}", "csrf": t}).status_code for i in range(6)]
check("подбор пароля админки закрыт после 5 ошибок", codes[:5] == [401] * 5 and codes[5] == 429, codes)

r = admin.post("/admin/login", data={"password": "admin-password-long-1", "csrf": token(admin)})
check("админ входит", r.status_code == 302)
page = admin.get("/admin").get_data(as_text=True)
check("видна сводка и код из .env", "env-code-1" in page and "из файла .env" in page)

# код приглашения
admin.post("/admin/invite", data={"action": "new", "csrf": token(admin)})
new_code = accounts.invite_code()
check("новый код создан и заменил старый", new_code != "env-code-1" and len(new_code) == 19, new_code)
try:
    accounts.register("teacher", {"subjects": "Математика", "surname": "Старый", "name": "Код", "pw": "x" * 12, "code": "env-code-1"})
    check("старый код больше не подходит", False)
except accounts.AccountError:
    check("старый код больше не подходит", True)
t1 = accounts.register("teacher", {"subjects": "Математика", "surname": "Иванова", "name": "Мария", "patronymic": "Петровна", "pw": "x" * 12, "code": new_code})
check("с новым кодом регистрация работает", t1 is not None)
admin.post("/admin/invite", data={"action": "close", "csrf": token(admin)})
try:
    accounts.register("teacher", {"subjects": "Математика", "surname": "Новый", "name": "Учитель", "pw": "x" * 12, "code": new_code})
    check("регистрация учителей закрыта", False)
except accounts.AccountError as e:
    check("регистрация учителей закрыта", "закрыта" in str(e), str(e))
admin.post("/admin/invite", data={"action": "env", "csrf": token(admin)})
check("вернули код из .env", accounts.invite_code() == "env-code-1")

# учителя и ученики
accounts.add_teacher_class(t1["id"], "10А")
s1 = accounts.register("student", {"surname": "Петров", "name": "Илья", "cls": "10А", "pw": "pass123"})
page = admin.get("/admin").get_data(as_text=True)
check("учитель в списке с классами", "Иванова Мария Петровна" in page and "10А" in page)
page = admin.get("/admin?q=петр").get_data(as_text=True)
check("поиск ученика", "Петров Илья" in page)
r = admin.post("/admin/reset", data={"user_id": t1["id"], "csrf": token(admin)}).get_data(as_text=True)
temp = re.search(r"letter-spacing:.04em\">([a-z0-9-]+)<", r)
check("сброс пароля учителю показывает временный", temp and accounts.get_user(t1["id"])["must_change"] == 1)
r = admin.post("/admin/delete", data={"user_id": s1["id"], "confirm": "", "csrf": token(admin)}).get_data(as_text=True)
check("без слова «удалить» не удаляет", accounts.get_user(s1["id"]) is not None and "впишите" in r)
admin.post("/admin/delete", data={"user_id": s1["id"], "confirm": "удалить", "csrf": token(admin)})
check("ученик удалён", accounts.get_user(s1["id"]) is None)
r = admin.post("/admin/invite", data={"action": "new"})
check("форма без CSRF-токена отклонена", r.status_code == 400)
check("админку нельзя встроить в чужой сайт", admin.get("/admin").headers.get("X-Frame-Options") == "DENY")

print(f"\nИтого: {passed} PASS, {failed} FAIL")
