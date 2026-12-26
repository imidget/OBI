"""Проверка гибких ДЗ: развёрнутые ответы, ссылка, редактирование, ДЗ ученику. python test_homework.py"""

import os
import tempfile

os.environ["DB_FILE"] = os.path.join(tempfile.mkdtemp(), "test.db")
os.environ["TEACHER_INVITE_CODE"] = "code-1"
os.environ["OPERATOR_PASSWORD"] = "test-password-123"
os.environ["PHOTO_DIR"] = tempfile.mkdtemp()

import server  # noqa: E402
from testkit import hand_in  # noqa: E402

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


teacher, other, ilya, anya = client("10.4.0.1"), client("10.4.0.2"), client("10.4.0.3"), client("10.4.0.4")
teacher.post("/api/register", json={"role": "teacher", "subjects": "Математика", "surname": "Иванова", "name": "Мария", "patronymic": "Петровна", "pw": "x" * 12, "code": "code-1"})
other.post("/api/register", json={"role": "teacher", "subjects": "Математика", "surname": "Ли", "name": "Анна", "pw": "y" * 12, "code": "code-1"})
teacher.post("/api/classes", json={"cls": "10А"})
ilya_id = ilya.post("/api/register", json={"role": "student", "surname": "Петров", "name": "Илья", "cls": "10А", "pw": "pass123"}).get_json()["user"]["id"]
anya.post("/api/register", json={"role": "student", "surname": "Смирнова", "name": "Аня", "cls": "10А", "pw": "pass123"})

# создание со ссылкой и развёрнутым ответом
check("ссылка не https — отклонена", teacher.post("/api/homework", json={"cls": "10А", "title": "x", "text": "y", "link": "http://a.ru"}).status_code == 400)
r = teacher.post("/api/homework", json={"cls": "10А", "title": "Сочинение", "due": "2099-12-31", "link": "https://fipi.ru/doc",
                                         "tasks": [{"q": "Опишите, где в жизни встречаются проценты", "type": "text"},
                                                   {"q": "50% от 80?", "a": "40", "s": ""}]})
check("ДЗ с развёрнутым ответом создано", r.get_json()["ok"], r.get_json())
hw = ilya.get("/api/homework").get_json()["homework"][0]
hw_id = hw["id"]
check("ученик видит ссылку и тип задания", hw["link"] == "https://fipi.ru/doc" and hw["tasks"][0]["type"] == "text" and hw["tasks"][1]["type"] == "number", hw)
check("автопроверка для развёрнутого ответа не работает", ilya.post("/api/homework/check", json={"hw_id": hw_id, "idx": 0, "answer": "x"}).status_code == 400)
r = hand_in(ilya, hw_id, "В магазине на скидках.", "41")
check("развёрнутый ответ отправлен", r["sent"] == 1 and r["done"] == 0, r)
t = ilya.get("/api/homework").get_json()["homework"][0]["tasks"][0]
check("у ученика статус «на проверке»", t["status"] == "pending" and t["answer"] == "В магазине на скидках." and not t["solved"], t)
pend = teacher.get("/api/submissions?cls=10А").get_json()["items"]
check("учитель видит ответ на проверке", len(pend) == 1 and pend[0]["student"] == "Петров Илья" and "скидках" in pend[0]["answer"], pend)
check("чужой учитель ответы не видит", other.get("/api/submissions?cls=10А").status_code == 403)
check("на главной учителя — счётчик проверки", teacher.get("/api/dashboard").get_json()["pending"] == 1)
check("вернуть без комментария нельзя", teacher.post("/api/submissions/review", json={"student_id": ilya_id, "hw_id": hw_id, "idx": 0, "accept": False}).status_code == 400)
teacher.post("/api/submissions/review", json={"student_id": ilya_id, "hw_id": hw_id, "idx": 0, "accept": False, "comment": "Добавьте ещё пример"})
t = ilya.get("/api/homework").get_json()["homework"][0]["tasks"][0]
check("ученик видит возврат с комментарием", t["status"] == "returned" and t["comment"] == "Добавьте ещё пример", t)
check("пустой ответ не отправляется", ilya.post("/api/homework/submit", json={"hw_id": hw_id, "idx": 0, "answer": " "}).status_code == 400)
ilya.post("/api/homework/submit", json={"hw_id": hw_id, "idx": 0, "answer": "В магазине и в банке."})
r = teacher.post("/api/submissions/review", json={"student_id": ilya_id, "hw_id": hw_id, "idx": 0, "accept": True}).get_json()
check("учитель принял: +3 балла (максимум не указан — 3)", r["ok"] and r["awarded"] == 3, r)
me = ilya.get("/api/me").get_json()["user"]
t = ilya.get("/api/homework").get_json()["homework"][0]["tasks"][0]
check("задание решено, баллы начислены", t["solved"] and t["status"] == "accepted" and me["pts"] == 3, (t, me["pts"]))
check("повторная проверка невозможна", teacher.post("/api/submissions/review", json={"student_id": ilya_id, "hw_id": hw_id, "idx": 0, "accept": True}).status_code == 400)
check("принятый ответ не переотправить", ilya.post("/api/homework/submit", json={"hw_id": hw_id, "idx": 0, "answer": "ещё"}).status_code == 400)
check("в истории баллов — «проверил учитель»", "проверил учитель" in ilya.get("/api/points/history").get_json()["history"][0]["reason"])

# редактирование
r = teacher.post(f"/api/homework/{hw_id}/edit", json={"title": "Сочинение (исправлено)", "text": "Новое описание", "due": "2099-12-30", "link": ""})
check("учитель исправил ДЗ", r.get_json()["ok"])
hw = ilya.get("/api/homework").get_json()["homework"][0]
check("ученик видит исправленное ДЗ", hw["title"] == "Сочинение (исправлено)" and hw["due"] == "2099-12-30" and hw["link"] is None and len(hw["tasks"]) == 2, hw)
check("чужой учитель не исправляет", other.post(f"/api/homework/{hw_id}/edit", json={"title": "x"}).status_code == 403)

# ДЗ отдельному ученику
r = teacher.post("/api/homework", json={"cls": "10А", "title": "Для Ильи", "text": "Доделать", "student_id": ilya_id})
check("ДЗ отдельному ученику", r.get_json()["ok"], r.get_json())
check("ученик видит своё личное ДЗ", any(h["title"] == "Для Ильи" and h["personal"] for h in ilya.get("/api/homework").get_json()["homework"]))
check("одноклассница его не видит", not any(h["title"] == "Для Ильи" for h in anya.get("/api/homework").get_json()["homework"]))
th = [h for h in teacher.get("/api/homework?cls=10А").get_json()["homework"] if h["title"] == "Для Ильи"][0]
check("учитель видит, кому выдано", th["for_student"]["name"] == "Петров Илья", th)
check("ДЗ ученику другого класса — нельзя", teacher.post("/api/homework", json={"cls": "10А", "title": "x", "text": "y", "student_id": 999}).status_code == 400)

print(f"\nИтого: {passed} PASS, {failed} FAIL")
