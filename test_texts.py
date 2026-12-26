"""Проверка: длинные тексты сохраняются, числа в разной записи засчитываются, время — московское.
python test_texts.py"""

import json
import os
import tempfile
import time

os.environ["TZ"] = "UTC"   # как на многих серверах: часы компьютера отстают от Москвы на 3 часа
if hasattr(time, "tzset"):
    time.tzset()
tmp = tempfile.mkdtemp()
os.environ["DB_FILE"] = os.path.join(tmp, "test.db")
os.environ["TEACHER_INVITE_CODE"] = "code-1"
os.environ["OPERATOR_PASSWORD"] = "test-password-123"
os.environ["PHOTO_DIR"] = tmp

from datetime import datetime  # noqa: E402

import answers  # noqa: E402
import clock  # noqa: E402
import journal  # noqa: E402
import server  # noqa: E402
from testkit import save  # noqa: E402
from db import connect  # noqa: E402

server.accounts.check_class_code = lambda cls, code: None  # код класса проверяет test_roster.py
server.accounts.request_teacher_class = server.accounts.add_teacher_class  # подтверждение классов проверяет test_approval.py

journal.LOG_FILE = os.path.join(tmp, "journal.jsonl")
passed = failed = 0


def check(name, ok, detail=""):
    global passed, failed
    ok = bool(ok)
    passed += ok
    failed += not ok
    print("PASS" if ok else "FAIL", name, "" if ok else f"\n     {detail}")


def send(c, path, data):
    """Как браузер: русские буквы идут как есть, по два байта."""
    return c.post(path, data=json.dumps(data, ensure_ascii=False).encode(), content_type="application/json")


# 1. Одно и то же число в разной записи
YES = [("0,50", "0,5"), (".5", "0,5"), ("0.5", "0,5"), ("−3", "-3"), ("– 3", "-3"), ("-3", "−3"), ("1 000", "1000"),
       ("1\u00a0000", "1000"), ("1000,0", "1000"), ("+12", "12"), ("12 500,5", "12500.5"), (" 15 ", "15"), ("-0", "0"),
       ("Париж", "париж"), ("1; 2", "1;2"), ("−1/2", "-1/2")]
NO = [("0,05", "0,5"), ("3", "-3"), ("100", "1000"), ("1 2", "12"), ("12", "1 2"), ("2/4", "1/2"), ("", "0"), (None, "0"), ("5", ""),
      ("1 0000", "10000"), ("nan", "nan0"), ("1e3", "1000"), ("0,5000001", "0,5"), ("007", "7")]
for given, right in YES:
    check(f"верно: {given!r} при ответе {right!r}", answers.same(given, right))
for given, right in NO:
    check(f"неверно: {given!r} при ответе {right!r}", not answers.same(given, right))

teacher, ilya = server.app.test_client(), server.app.test_client()
teacher.post("/api/register", json={"role": "teacher", "subjects": "Математика", "surname": "Иванова", "name": "Мария", "pw": "x" * 12, "code": "code-1"})
teacher.post("/api/classes", json={"cls": "10А"})
ilya.post("/api/register", json={"role": "student", "surname": "Петров", "name": "Илья", "cls": "10А", "pw": "pass123"})
teacher_id = teacher.get("/api/me").get_json()["user"]["id"]

teacher.post("/api/homework", json={"cls": "10А", "title": "Числа", "tasks": [{"q": "1/2?", "a": "0,5"}, {"q": "Сочинение", "type": "text"}]})
hw = ilya.get("/api/homework").get_json()["homework"][0]["id"]
check("практика: 15,0 засчитано", ilya.post("/api/practice/check", json={"idx": 0, "answer": "15,0"}).get_json().get("correct"))
r = teacher.post("/api/lessons", json={"cls": "10А", "title": "Минус", "questions": [{"type": "number", "q": "2 − 5?", "a": "−3"}, {"type": "text", "q": "Почему?"}]}).get_json()
check("урок: учитель может вписать ответ с длинным минусом", r["ok"], r)
r2 = ilya.post(f"/api/lessons/{r['id']}/answer", json={"idx": 0, "answer": "- 3"}).get_json()
check("урок: «- 3» засчитано", r2.get("correct"), r2)

# 2. Длинные тексты: до обещанного предела сохраняются целиком, больше — понятная ошибка
r = send(ilya, "/api/homework/save", {"hw_id": hw, "idx": 1, "answer": "ы" * 10000})
saved = ilya.get("/api/homework").get_json()["homework"][0]["tasks"][1].get("answer", "")
check("сочинение 10 000 символов сохранено целиком", r.status_code == 200 and len(saved) == 10000, (r.status_code, len(saved)))
r = send(ilya, "/api/homework/save", {"hw_id": hw, "idx": 1, "answer": "ы" * 10001})
check("сочинение 10 001 — понятная ошибка", r.status_code == 400 and "10 000" in r.get_json()["error"], r.data)
r = send(ilya, "/api/homework/save", {"hw_id": hw, "idx": 1, "answer": "ы" * 100000})
check("огромный запрос — 413 и текст ошибки для страницы", r.status_code == 413 and r.get_json().get("error") and r.get_json()["ok"] is False, r.data)
save(ilya, hw, 0, "0,50")
r = ilya.post("/api/homework/finish", json={"hw_id": hw}).get_json()
check("ДЗ: 0,50 засчитано, сочинение ушло учителю целиком", r["done"] == 1 and len(teacher.get("/api/submissions?cls=10А").get_json()["items"][0]["answer"]) == 10000, r)
topic = teacher.post("/api/topics", json={"cls": "10А", "title": "Тема"}).get_json()["id"]
r = send(teacher, f"/api/topics/{topic}", {"summary": "ы\n" * 14999 + "ы"})
check("конспект почти 30 000 символов сохранён целиком", r.status_code == 200 and len(r.get_json()["topic"]["summary"]) == 29999, r.status_code)
r = send(teacher, f"/api/topics/{topic}", {"summary": "ы" * 30001})
check("конспект длиннее — ошибка, а не обрезанный конец", r.status_code == 400 and "Конспект" in r.get_json()["error"], r.status_code)
check("прежний конспект остался", len(teacher.get("/api/topics?cls=10А").get_json()["topics"][0]["summary"]) == 29999)
big = [{"type": "choice", "q": "в" * 3000, "options": ["о" * 300] * 6, "correct": 0}] * 30
r = send(teacher, "/api/lessons", {"cls": "10А", "title": "Большой урок", "questions": big})
check("урок из 30 самых длинных заданий создан", r.status_code == 200, r.status_code)
tasks = [{"q": "з" * 2000, "a": "1", "s": "р" * 2000}] * 50
r = send(teacher, "/api/homework", {"cls": "10А", "title": "Большое", "text": "о" * 5000, "tasks": tasks})
check("ДЗ из 50 самых длинных заданий создано", r.status_code == 200, r.status_code)
check("51 задание — ошибка", send(teacher, "/api/homework", {"cls": "10А", "title": "x", "tasks": tasks + tasks[:1]}).status_code == 400)
check("чат бота по-прежнему до 16 КБ", server.app.test_client().post("/api/chat", data="x" * 20000, content_type="application/json").status_code == 413)

# 3. Время — московское, хотя часы компьютера идут по UTC
def is_moscow(iso):
    return abs((datetime.fromisoformat(iso).replace(tzinfo=None) - clock.now()).total_seconds()) < 60


ilya.post("/api/messages", json={"teacher": teacher_id, "text": "Здравствуйте"})
msg = ilya.get(f"/api/messages?teacher={teacher_id}").get_json()["messages"][0]
check("сообщение в чате — московское время", is_moscow(msg["created"]), msg)
check("история баллов — московское время", is_moscow(ilya.get("/api/points/history").get_json()["history"][0]["created"]))
journal.log_event("test0001", "Проверка")
check("журнал — московское время", is_moscow(journal.read_journal()[-1]["timestamp"]))
with connect() as conn:
    for table, col in (("users", "created"), ("homework", "created"), ("lessons", "created"), ("topics", "created"), ("solved", "at"),
                       ("lesson_answers", "at"), ("submissions", "submitted_at"), ("notifications", "at")):
        value = conn.execute(f"SELECT {col} FROM {table} LIMIT 1").fetchone()[0]
        check(f"таблица {table} — московское время", is_moscow(value), value)
root = os.path.dirname(os.path.abspath(__file__))
bad = [f for f in os.listdir(root) if f.endswith(".py") and not f.startswith("test_") and f not in ("generate_journal.py",)
       and "datetime.now()" in open(os.path.join(root, f), encoding="utf-8").read().replace("Обычный datetime.now()", "")]
check("нигде не осталось datetime.now() без пояса", not bad, bad)

print(f"\nИтого: {passed} PASS, {failed} FAIL")
raise SystemExit(1 if failed else 0)
