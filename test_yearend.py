"""Проверка перевода классов в новый учебный год: python test_yearend.py (на временной базе)."""

import os
import re
import tempfile

TMP = tempfile.mkdtemp()
os.environ.update(DB_FILE=os.path.join(TMP, "test.db"), TEACHER_INVITE_CODE="code-1", OPERATOR_PASSWORD="test-password-123",
                  ADMIN_PASSWORD="admin-pass-123456", PHOTO_DIR=os.path.join(TMP, "photos"), IMAGE_DIR=os.path.join(TMP, "images"),
                  BACKUP_DIR=os.path.join(TMP, "backups"), BACKUP_AUTO="0")

import server  # noqa: E402
import backup  # noqa: E402
import journal  # noqa: E402
import parents  # noqa: E402
import yearend  # noqa: E402
from datetime import datetime  # noqa: E402
from accounts import MOSCOW  # noqa: E402

server.accounts.check_class_code = lambda cls, code: None  # код класса проверяет test_roster.py
server.accounts.request_teacher_class = server.accounts.add_teacher_class  # подтверждение классов проверяет test_approval.py

journal.LOG_FILE = os.path.join(TMP, "journal.jsonl")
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


def login_student(surname, name, cls):
    return client("10.14.1.1").post("/api/login", json={"role": "student", "surname": surname, "name": name, "cls": cls, "pw": "pass123"}).status_code


t1, t2, ilya, oleg, masha, mom = (client(f"10.14.0.{i}") for i in range(1, 7))
t1.post("/api/register", json={"role": "teacher", "subjects": "Алгебра", "surname": "Иванова", "name": "Мария", "pw": "x" * 12, "code": "code-1"})
t2.post("/api/register", json={"role": "teacher", "subjects": "Физика", "surname": "Ли", "name": "Анна", "pw": "y" * 12, "code": "code-1"})
for c in ("9А", "10А"):
    t1.post("/api/classes", json={"cls": c})
t2.post("/api/classes", json={"cls": "11А"})
ilya.post("/api/register", json={"role": "student", "surname": "Петров", "name": "Илья", "cls": "9А", "pw": "pass123"})
oleg.post("/api/register", json={"role": "student", "surname": "Сидоров", "name": "Олег", "cls": "10А", "pw": "pass123"})
masha.post("/api/register", json={"role": "student", "surname": "Орлова", "name": "Маша", "cls": "11А", "pw": "pass123"})
ilya_id = ilya.get("/api/me").get_json()["user"]["id"]
t1.post("/api/homework", json={"cls": "9А", "title": "Дроби", "tasks": [{"q": "1+1", "a": "2"}]})
t1.post("/api/lessons", json={"cls": "9А", "title": "Проценты", "questions": [{"type": "number", "q": "1", "a": "1"}]})
t1.post("/api/topics", json={"cls": "9А", "title": "Степени"})
hw = ilya.get("/api/homework").get_json()["homework"][0]["id"]
ilya.post("/api/homework/check", json={"hw_id": hw, "idx": 0, "answer": "2"})
code = parents.new_code({"id": ilya_id})["code"]
mom.post("/api/register", json={"role": "parent", "surname": "Петрова", "name": "Ольга", "pw": "mama-pass-1", "code": code})

# ---------- План ----------
check("учебный год по дате: июнь 2027 → 2026/27, декабрь 2026 → 2026/27",
      yearend.year_label(datetime(2027, 6, 1, tzinfo=MOSCOW)) == "2026/27" and yearend.year_label(datetime(2026, 12, 1, tzinfo=MOSCOW)) == "2026/27")
p = yearend.plan()
check("план: от старших к младшим, 11-й — выпуск", [(x["from"], x["to"]) for x in p] == [("11А", None), ("10А", "11А"), ("9А", "10А")], p)
check("в плане видно, сколько учеников и что уйдёт в архив", p[2]["students"] == 1 and p[2]["homework"] == 1 and p[2]["lessons"] == 1)

# ---------- Админка ----------
admin = client("10.14.0.50")
tok = re.search(r'name="csrf" value="([^"]+)"', admin.get("/admin").get_data(as_text=True)).group(1)
admin.post("/admin/login", data={"password": "admin-pass-123456", "csrf": tok})
page = admin.get("/admin").get_data(as_text=True)
tok = re.search(r'name="csrf" value="([^"]+)"', page).group(1)
check("в админке есть блок «Новый учебный год» с планом", "Новый учебный год" in page and "выпуск" in page)
check("без чужого CSRF-токена не перевести", admin.post("/admin/year", data={"confirm": "перевести"}).status_code in (400, 403))
r = admin.post("/admin/year", data={"csrf": tok, "confirm": "да"}).get_data(as_text=True)
check("без слова «перевести» ничего не происходит", "впишите" in r and login_student("Петров", "Илья", "9А") == 200)
check("ученик не может перевести классы", ilya.post("/admin/year", data={"csrf": tok, "confirm": "перевести"}).status_code in (302, 400, 403))
r = admin.post("/admin/year", data={"csrf": tok, "confirm": "перевести"}).get_data(as_text=True)
check("перевод выполнен, в ответе — что куда", "9А → 10А" in r and "11А → выпуск" in r, r[:300])

# ---------- Результат ----------
check("перед переводом сделана резервная копия", any("vektor-" in b["name"] for b in backup.list_backups()))
check("Илья входит уже с 10А", login_student("Петров", "Илья", "10А") == 200)
check("со старым классом — нет", login_student("Петров", "Илья", "9А") != 200)
check("Олег теперь в 11А", login_student("Сидоров", "Олег", "11А") == 200)
check("выпускница войти не может", login_student("Орлова", "Маша", "11А") != 200)
me = ilya.get("/api/me").get_json()["user"]
check("баллы ученика сохранились, класс новый", me["pts"] == 10 and me["cls"] == "10А", me)
check("старые ДЗ ученику не видны (ушли в архив)", ilya.get("/api/homework").get_json()["homework"] == [])
check("старые уроки не видны", ilya.get("/api/lessons").get_json()["lessons"] == [])
new9 = client("10.14.0.60")
new9.post("/api/register", json={"role": "student", "surname": "Новиков", "name": "Ваня", "cls": "9А", "pw": "pass123"})
check("новый 9А не видит прошлогодние ДЗ", new9.get("/api/homework").get_json()["homework"] == [])
check("а «Теория» 9-го класса осталась для нового 9А", [t["title"] for t in new9.get("/api/topics").get_json()["topics"]] == ["Степени"])
check("учитель перешёл вместе с классами", sorted(t1.get("/api/classes").get_json()["classes"]) == ["10А", "11А"],
      t1.get("/api/classes").get_json())
check("у учителя выпускного класса класс снялся", t2.get("/api/classes").get_json()["classes"] == [])
check("в «Проверке» и журнале старых ДЗ нет", t1.get("/api/check/homework?cls=10А&subject=Алгебра").get_json()["homework"] == []
      and t1.get("/api/gradebook?cls=10А").get_json()["columns"] == [])
pc = mom.get("/api/parent/children").get_json()["children"]
check("родитель видит ребёнка уже в 10А", pc and pc[0]["cls"] == "10А", pc)
check("в админке видно выпускников", yearend.alumni_count() == 1 and "Выпускников с отключённым входом" in admin.get("/admin").get_data(as_text=True))

# ---------- Один ученик ----------
r = admin.post("/admin/student-class", data={"csrf": tok, "user_id": ilya_id, "cls": "10б"}).get_data(as_text=True)
check("админ переводит ученика в параллельный класс", "теперь в 10Б" in r and login_student("Петров", "Илья", "10Б") == 200)
check("неверный класс — понятная ошибка", "номер и буква" in admin.post("/admin/student-class", data={"csrf": tok, "user_id": ilya_id, "cls": "abc"}).get_data(as_text=True))
client("10.14.0.70").post("/api/register", json={"role": "student", "surname": "Петров", "name": "Илья", "cls": "10В", "pw": "pass123"})
r = admin.post("/admin/student-class", data={"csrf": tok, "user_id": ilya_id, "cls": "10В"}).get_data(as_text=True)
check("в класс, где уже есть тёзка, — нельзя", "уже есть ученик" in r and login_student("Петров", "Илья", "10Б") == 200)

# ---------- Удаление выпускников ----------
check("без слова «удалить» не удаляет", "впишите" in admin.post("/admin/alumni-delete", data={"csrf": tok, "confirm": ""}).get_data(as_text=True)
      and yearend.alumni_count() == 1)
r = admin.post("/admin/alumni-delete", data={"csrf": tok, "confirm": "удалить"}).get_data(as_text=True)
check("аккаунты выпускников удалены", "Удалено аккаунтов выпускников: 1" in r and yearend.alumni_count() == 0)

print(f"\nИтого: {passed} PASS, {failed} FAIL")
