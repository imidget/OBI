"""Проверка: класс учителю подтверждает администратор, менять и удалять можно только свои задания. python test_approval.py"""

import os
import re
import tempfile

os.environ["DB_FILE"] = os.path.join(tempfile.mkdtemp(), "test.db")
os.environ["TEACHER_INVITE_CODE"] = "code-1"
os.environ["OPERATOR_PASSWORD"] = "test-password-123"
os.environ["ADMIN_PASSWORD"] = "admin-password-long-1"

import server  # noqa: E402

server.accounts.check_class_code = lambda cls, code: None  # код класса проверяет test_roster.py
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


def token(c):
    return re.search(r'name="csrf" value="([^"]+)"', c.get("/admin").get_data(as_text=True)).group(1)


def act(action, teacher_id, cls, c=None):
    c = c or admin
    return c.post("/admin/class", data={"csrf": token(c), "action": action, "teacher_id": teacher_id, "cls": cls}).get_data(as_text=True)


maria, anna, ilya, admin = client("10.21.0.1"), client("10.21.0.2"), client("10.21.0.3"), client("10.21.0.4")
maria_id = maria.post("/api/register", json={"role": "teacher", "subjects": "Алгебра", "surname": "Иванова", "name": "Мария", "pw": "x" * 12, "code": "code-1"}).get_json()["user"]["id"]
anna_id = anna.post("/api/register", json={"role": "teacher", "subjects": "Физика", "surname": "Ли", "name": "Анна", "pw": "y" * 12, "code": "code-1"}).get_json()["user"]["id"]
ilya_id = ilya.post("/api/register", json={"role": "student", "surname": "Петров", "name": "Илья", "cls": "9А", "pw": "pass123"}).get_json()["user"]["id"]

# 1. Заявка
r = maria.post("/api/classes", json={"cls": "9 а"}).get_json()
check("класс ждёт подтверждения", r["ok"] and r["classes"] == [] and r["pending"] == ["9А"], r)
maria.post("/api/classes", json={"cls": "9А"})
check("вторая такая же заявка не появляется", maria.get("/api/classes").get_json()["pending"] == ["9А"])
check("неверный класс — ошибка", maria.post("/api/classes", json={"cls": "15Я"}).status_code == 400)
check("учеников не видно", maria.get("/api/students").get_json()["students"] == [])
check("кода класса не видно", maria.get("/api/class-code?cls=9А").status_code == 403)
check("рейтинга не видно", maria.get("/api/rating?cls=9А").status_code == 403)
check("пароль ученику не сбросить", maria.post(f"/api/students/{ilya_id}/reset-password", json={}).status_code == 403)
check("ДЗ не выдать", maria.post("/api/homework", json={"cls": "9А", "title": "x", "text": "y"}).status_code == 403)
check("ученик не видит такого учителя", ilya.get("/api/my-teachers").get_json()["teachers"] == [])

# 2. Администратор
check("без входа в админку подтвердить нельзя", admin.post("/admin/class", data={"csrf": token(admin), "action": "approve", "teacher_id": maria_id, "cls": "9А"}).status_code == 302
      and maria.get("/api/classes").get_json()["classes"] == [])
admin.post("/admin/login", data={"password": "admin-password-long-1", "csrf": token(admin)})
page = admin.get("/admin").get_data(as_text=True)
check("администратор видит заявку", 'id="requests"' in page and "Иванова Мария" in page and "учеников: 1" in page)
check("без защитного токена — нельзя", admin.post("/admin/class", data={"action": "approve", "teacher_id": maria_id, "cls": "9А"}).status_code == 400)
check("подтверждено", "Готово: Иванова Мария ведёт 9А" in act("approve", maria_id, "9А"))
r = maria.get("/api/classes").get_json()
check("класс появился у учителя", r["classes"] == ["9А"] and r["pending"] == [], r)
check("ученики видны", [s["surname"] for s in maria.get("/api/students").get_json()["students"]] == ["Петров"])
check("пришло уведомление", "Класс 9А подтверждён" in str(maria.get("/api/notifications").get_json()))
check("заявок больше нет", 'id="requests"' not in admin.get("/admin").get_data(as_text=True))
check("подтвердить то, чего не просили, нельзя", "заявки уже нет" in act("approve", anna_id, "9А") and anna.get("/api/classes").get_json()["classes"] == [])
anna.post("/api/classes", json={"cls": "9А"})
check("отклонено", "Заявка отклонена" in act("reject", anna_id, "9А") and anna.get("/api/classes").get_json() == {"ok": True, "classes": [], "pending": []})
check("учитель узнал об отказе", "не подтвердил класс 9А" in str(anna.get("/api/notifications").get_json()))
anna.post("/api/classes", json={"cls": "9Б"})
check("учитель отменяет заявку сам", anna.delete("/api/classes", json={"cls": "9Б"}).get_json()["ok"] and anna.get("/api/classes").get_json()["pending"] == [])
anna.post("/api/classes", json={"cls": "9А"})
act("approve", anna_id, "9А")

# 3. Чужие задания, уроки и темы
maria.post("/api/homework", json={"cls": "9А", "title": "Дроби", "tasks": [{"q": "2+2?", "a": "4"}, {"q": "Почему?", "type": "text"}]})
hw = maria.get("/api/homework?cls=9А").get_json()["homework"][0]["id"]
lesson = maria.post("/api/lessons", json={"cls": "9А", "title": "Урок", "questions": [{"type": "text", "q": "?"}]}).get_json()["id"]
topic = maria.post("/api/topics", json={"cls": "9А", "title": "Тема"}).get_json()["id"]
r = anna.delete(f"/api/homework/{hw}", json={})
check("чужое ДЗ не удалить, в ошибке — кто автор", r.status_code == 403 and "Иванова Мария" in r.get_json()["error"], r.get_json())
check("чужое ДЗ не изменить", anna.post(f"/api/homework/{hw}/edit", json={"title": "x"}).status_code == 403)
check("чужой урок не удалить", anna.delete(f"/api/lessons/{lesson}", json={}).status_code == 404 and len(maria.get("/api/lessons?cls=9А").get_json()["lessons"]) == 1)
check("чужую тему не изменить", anna.post(f"/api/topics/{topic}", json={"summary": "x"}).status_code == 400)
check("чужую тему не удалить", anna.delete(f"/api/topics/{topic}", json={}).status_code == 404)
flags = lambda c: [c.get(f"/api/check/hw/{hw}").get_json()["hw"]["can_edit"], c.get("/api/lessons?cls=9А").get_json()["lessons"][0]["can_edit"],  # noqa: E731
                   c.get("/api/topics?cls=9А").get_json()["topics"][0]["can_edit"]]
check("странице сообщается, что своё, а что чужое", flags(maria) == [True] * 3 and flags(anna) == [False] * 3, (flags(maria), flags(anna)))
check("ученику эта пометка не нужна", "can_edit" not in str(ilya.get("/api/topics").get_json()) + str(ilya.get("/api/lessons").get_json()))
ilya.post("/api/homework/submit", json={"hw_id": hw, "idx": 1, "answer": "Потому"})
check("проверить ответ может любой учитель класса", anna.post("/api/submissions/review", json={"student_id": ilya_id, "hw_id": hw, "idx": 1, "accept": True}).get_json()["ok"])
check("автор меняет своё", maria.post(f"/api/homework/{hw}/edit", json={"title": "Дроби 2"}).get_json()["ok"] and maria.post(f"/api/topics/{topic}", json={"summary": "x"}).get_json()["ok"])

# 4. Администратор убрал класс: задания не остаются без хозяина
check("администратор убирает класс", "больше не ведёт 9А" in act("remove", maria_id, "9А") and maria.get("/api/classes").get_json()["classes"] == [])
check("учитель об этом узнал", "убрал у вас класс 9А" in str(maria.get("/api/notifications").get_json()))
check("бывший автор задание не трогает", maria.delete(f"/api/homework/{hw}", json={}).status_code == 403)
check("оставшийся учитель может им управлять", flags(anna) == [True] * 3 and anna.delete(f"/api/homework/{hw}", json={}).get_json()["ok"])
maria.post("/api/classes", json={"cls": "9А"})
import admin as admin_module  # noqa: E402
admin_module.delete_user(maria_id)
check("удалили учителя — заявка тоже удалена", 'id="requests"' not in admin.get("/admin").get_data(as_text=True))
check("тема удалённого автора доступна учителю класса", anna.delete(f"/api/topics/{topic}", json={}).get_json()["ok"])

print(f"\nИтого: {passed} PASS, {failed} FAIL")
raise SystemExit(1 if failed else 0)
