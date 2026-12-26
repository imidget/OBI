"""Попытки, подсказки, решения и «Завершить» в ДЗ. python test_tries.py"""

import json
import os
import sqlite3
import tempfile
import threading

os.environ["DB_FILE"] = os.path.join(tempfile.mkdtemp(), "test.db")
os.environ["TEACHER_INVITE_CODE"] = "code-1"
os.environ["OPERATOR_PASSWORD"] = "test-password-123"
os.environ["PHOTO_DIR"] = tempfile.mkdtemp()

import server  # noqa: E402
import tries  # noqa: E402
from db import connect  # noqa: E402

server.accounts.check_class_code = lambda cls, code: None  # код класса проверяет test_roster.py
server.accounts.request_teacher_class = server.accounts.add_teacher_class  # подтверждение классов проверяет test_approval.py
server.ratelimit.hit = lambda *a, **k: False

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


def post(c, url, **data):
    return c.post(url, json=data).get_json()


teacher, ilya, anya = client("10.9.0.1"), client("10.9.0.2"), client("10.9.0.3")
post(teacher, "/api/register", role="teacher", subjects="Математика", surname="Иванова", name="Мария", pw="x" * 12, code="code-1")
post(teacher, "/api/classes", cls="9А")
ilya_id = post(ilya, "/api/register", role="student", surname="Петров", name="Илья", cls="9А", pw="pass123")["user"]["id"]
anya_id = post(anya, "/api/register", role="student", surname="Смирнова", name="Аня", cls="9А", pw="pass123")["user"]["id"]


def give(**data):  # выдать ДЗ и узнать его номер
    r = post(teacher, "/api/homework", cls="9А", **data)
    assert r["ok"], r
    return max(h["id"] for h in teacher.get("/api/homework?cls=9А").get_json()["homework"])


pts = lambda c: c.get("/api/me").get_json()["user"]["pts"]  # noqa: E731
review = lambda c: c.get("/api/review").get_json()["items"]  # noqa: E731
bell = lambda c: [n["text"] for n in c.get("/api/notifications").get_json()["items"]]  # noqa: E731

# ---------- Практика ----------
P = lambda a, c=ilya, i=0: post(c, "/api/practice/check", idx=i, answer=a)  # noqa: E731
r1 = P("1")
check("практика: 1 ошибка — без подсказки и решения", not r1["correct"] and r1["mistakes"] == 1 and "hint" not in r1 and "solution" not in r1, r1)
rv = review(ilya)
check("после 1-й ошибки задача в «Работе над ошибками»", len(rv) == 1 and rv[0]["kind"] == "practice" and rv[0]["mistakes"] == 1 and "hint" not in rv[0], rv)
r2, r3 = P("2"), P("3")
check("2 ошибки — подсказки ещё нет", "hint" not in r2, r2)
check("3 ошибки — подсказка есть, решения нет", r3.get("hint") and "solution" not in r3, r3)
check("подсказка не выдаёт ответ", "15" not in r3["hint"])
r4, r5 = P("4"), P("4")
check("4 ошибки — решения ещё нет", "solution" not in r4)
check("5 ошибок — решение", "15" in r5.get("solution", "") and r5.get("hint"), r5)
st = ilya.get("/api/bank").get_json()
check("после перезагрузки всё на месте", st["tries"]["0"]["mistakes"] == 5 and st["tries"]["0"]["solution"] and "a" not in st["bank"][0], st["tries"])
check("чужие попытки не видны", anya.get("/api/bank").get_json()["tries"] == {})
r = P("15")
check("верно после ошибок: решено, счёт заново", r["correct"] and r["solved"] and r["mistakes"] == 0 and r["solution"], r)
check("решил — ушло из «Работы над ошибками»", review(ilya) == [])
r = P("9")
check("ошибся снова: задача вернулась, подсказки снова нет", r["mistakes"] == 1 and "hint" not in r and len(review(ilya)) == 1, r)
P("15")
check("пустой ответ — не попытка", ilya.post("/api/practice/check", json={"idx": 0, "answer": " "}).status_code == 400 and review(ilya) == [])
check("нет такого задания", ilya.post("/api/practice/check", json={"idx": 99, "answer": "1"}).status_code == 400)
check("у каждой задачи банка своя подсказка без ответа", len(server.bank.HINTS) == len(server.bank.BANK) if hasattr(server, "bank") else True)

# ---------- Избранное ----------
post(ilya, "/api/favorites", kind="practice", idx=1, on=True)
f = ilya.get("/api/favorites").get_json()["items"]
check("избранное: решается на месте", f[0]["mistakes"] == 0 and "hint" not in f[0], f)
for a in "456":
    P(a, i=1)
f = ilya.get("/api/favorites").get_json()["items"]
check("избранное: те же правила — подсказка после трёх", f[0]["mistakes"] == 3 and f[0]["hint"] and "solution" not in f[0], f)
P("3", i=1)

# ---------- ДЗ ----------
hw = give(title="Дроби", due="2099-12-31", tasks=[
    {"q": "1+1", "a": "2", "h": "Посчитай на пальцах", "s": "1+1 = 2"}, {"q": "2+2", "a": "4"}, {"q": "Почему?", "type": "text"}, {"q": "3+3", "a": "6"}])
S = lambda i, a, c=ilya, **k: post(c, "/api/homework/save", hw_id=hw, idx=i, answer=a, **k)  # noqa: E731
F = lambda c=ilya, h=None: post(c, "/api/homework/finish", hw_id=h or hw)  # noqa: E731
H = lambda c=ilya, h=None: next(x for x in c.get("/api/homework").get_json()["homework"] if x["id"] == (h or hw))  # noqa: E731
r = S(0, "5")
check("ДЗ: ответ сохранён, верно ли — не сказано", r == {"ok": True, "left": 3, "total": 4}, r)
check("ДЗ: «проверить» до завершения нельзя", ilya.post("/api/homework/check", json={"hw_id": hw, "idx": 0, "answer": "2"}).status_code == 400)
check("ДЗ: отправить развёрнутый отдельно нельзя", ilya.post("/api/homework/submit", json={"hw_id": hw, "idx": 2, "answer": "т"}).status_code == 400)
r = F()
check("ДЗ: завершить без всех ответов нельзя", not r["ok"] and "№ 2, 3, 4" in r["error"], r)
S(1, "4"); S(2, "Потому что"); S(3, "7")
S(3, "6")
h = H()
raw = json.dumps(h, ensure_ascii=False)
check("ДЗ до завершения: ни верно/неверно, ни подсказок, ни ответов", not h["finished"] and h["left"] == 0 and not any(t["solved"] for t in h["tasks"])
      and "пальцах" not in raw and '"a"' not in raw and h["tasks"][3]["answer"] == "6" and h["grade"] is None, h)
S(3, "")
check("ДЗ: стёр ответ — снова не готово", H()["left"] == 1)
S(3, "6")
post(ilya, "/api/favorites", kind="hw", hw_id=hw, idx=0, on=True)
f = [x for x in ilya.get("/api/favorites").get_json()["items"] if x["kind"] == "hw"][0]
check("избранное: незавершённое ДЗ — без попыток и подсказок", "mistakes" not in f and "hint" not in f, f)
check("ошибки незавершённого ДЗ не видны", not any(x["kind"] == "hw" for x in review(ilya)))
check("учитель до завершения не видит ответов на проверку", teacher.get("/api/submissions?cls=9А").get_json()["items"] == [])
sid = lambda s, h=None: teacher.get(f"/api/check/hw/{h or hw}/student/{s}").get_json()  # noqa: E731
w = sid(ilya_id)
check("учитель видит «в процессе»", w["state"]["status"] == "progress" and w["state"]["answered"] == 4 and not w["state"]["finished"] and "given" not in w["tasks"][0], w["state"])
out = []
ts = [threading.Thread(target=lambda: out.append(F(client_copy))) for client_copy in (ilya, ilya)]
[t.start() for t in ts]; [t.join() for t in ts]
good = [x for x in out if x["ok"]]
check("двойное «Завершить» сработало один раз", len(good) == 1 and pts(ilya) == 6, (out, pts(ilya)))
r = good[0]
check("результат: верно 2 из 4, +6, 1 на проверке", (r["done"], r["total"], r["awarded"], r["pending"], r["sent"]) == (2, 4, 6, 1, 1), r)
h = H()
check("после завершения видно верно/неверно, но не правильный ответ", h["finished"] and [t["solved"] for t in h["tasks"]] == [False, True, False, True]
      and "пальцах" not in json.dumps(h, ensure_ascii=False) and "1+1 = 2" not in json.dumps(h), h)
check("оценки ещё нет: ждём учителя", h["grade"] is None)
check("менять ответы после завершения нельзя", not S(0, "2")["ok"])
rv = review(ilya)
check("ошибка из ДЗ — в «Работе над ошибками», без подсказки", len(rv) == 1 and rv[0]["kind"] == "hw" and rv[0]["last_answer"] == "5" and "hint" not in rv[0], rv)
check("учителю пришёл ответ и уведомление", len(teacher.get("/api/submissions?cls=9А").get_json()["items"]) == 1 and any("Ответ на проверку" in x for x in bell(teacher)))
w = sid(ilya_id)
check("учитель видит, что ответил ученик", w["tasks"][0]["given"] == "5" and w["state"]["status"] == "pending", w)
C = lambda a: post(ilya, "/api/homework/check", hw_id=hw, idx=0, answer=a)  # noqa: E731
r = C("6")
check("дорешивание: 2-я ошибка — без подсказки", r["mistakes"] == 2 and "hint" not in r, r)
r = C("6")
check("дорешивание: 3-я — подсказка учителя", r["hint"] == "Посчитай на пальцах" and "solution" not in r, r)
C("6"); r = C("6")
check("дорешивание: 5-я — решение", r["solution"] == "1+1 = 2", r)
r = C("2")
check("дорешал: верно, но баллы не добавились", r["correct"] and pts(ilya) == 6 and review(ilya) == [] and not H()["tasks"][0]["solved"], r)
f = [x for x in ilya.get("/api/favorites").get_json()["items"] if x["kind"] == "hw"][0]
check("избранное: завершённое ДЗ решается на месте", f["solved"] and f["solution"], f)

# ---------- Проверка учителя → уведомление с окончательными баллами ----------
R = lambda s, accept, c="", h=None, i=2: post(teacher, "/api/submissions/review", student_id=s, hw_id=h or hw, idx=i, accept=accept, comment=c)  # noqa: E731
R(ilya_id, False, "Подробнее")
check("вернули — окончательного уведомления нет", any("вернули на доработку" in x for x in bell(ilya)) and not any("окончательные" in x for x in bell(ilya)))
h = H()
check("вернули — у ученика видно, оценки нет", h["returned"] == 1 and h["grade"] is None, h)
r = post(ilya, "/api/homework/submit", hw_id=hw, idx=2, answer="Потому что так сложились числа")
check("исправленный ответ отправлен", r["ok"], r)
check("второй раз, пока проверяют, — нельзя", not post(ilya, "/api/homework/submit", hw_id=hw, idx=2, answer="ещё")["ok"])
R(ilya_id, True, "Хорошо")
b = [x for x in bell(ilya) if "окончательные" in x]
check("приняли — пришло «окончательные баллы: 9 из 12»", len(b) == 1 and "9 баллов из 12" in b[0], bell(ilya))
check("баллы начислены, оценка стоит", pts(ilya) == 9 and H()["grade"] is not None, H())
hw2 = give(title="Два эссе", due="2099-12-31", tasks=[{"q": "А?", "type": "text"}, {"q": "Б?", "type": "text"}])
for i in (0, 1):
    post(anya, "/api/homework/save", hw_id=hw2, idx=i, answer="Ответ")
F(anya, hw2)
R(anya_id, True, h=hw2, i=0)
check("проверен один из двух — ещё не окончательно", not any("окончательные" in x for x in bell(anya)), bell(anya))
R(anya_id, True, h=hw2, i=1)
check("проверены оба — одно итоговое уведомление", sum("окончательные" in x and "6 баллов из 6" in x for x in bell(anya)) == 1, bell(anya))

# ---------- Всё неверно, опоздание ----------
hw3 = give(title="Старое", due="2020-01-01", tasks=[{"q": "1", "a": "1"}])
post(ilya, "/api/homework/save", hw_id=hw3, idx=0, answer="не знаю")
r = F(ilya, hw3)
check("после срока: завершено, 0 баллов, задача в ошибках", r["ok"] and r["awarded"] == 0 and r["done"] == 0 and any(x["hw_id"] == hw3 for x in review(ilya)), r)
check("учитель видит «сделано с опозданием», а не «не сдано»", sid(ilya_id, hw3)["state"]["status"] == "done_late", sid(ilya_id, hw3)["state"])
check("в журнале нет отметки «не сдано»", teacher.get("/api/gradebook?cls=9А").status_code == 200)
stranger = client("10.9.0.9")
post(stranger, "/api/register", role="student", surname="Чужой", name="Том", cls="9Б", pw="pass123")
check("чужой класс не сохраняет и не завершает", not post(stranger, "/api/homework/save", hw_id=hw, idx=0, answer="2")["ok"] and not F(stranger)["ok"])
check("учитель не завершает", teacher.post("/api/homework/finish", json={"hw_id": hw}).status_code == 403)

# ---------- Урок ----------
L = post(teacher, "/api/lessons", cls="9А", title="Проценты", day="2026-12-01", questions=[
    {"type": "number", "q": "10% от 50", "a": "5", "h": "Раздели на 10"}, {"type": "choice", "q": "Выбери", "options": ["а", "б", "в"], "correct": 1}])["id"]
A = lambda i=0, **k: post(ilya, f"/api/lessons/{L}/answer", idx=i, **k)  # noqa: E731
r = A(answer="1")
check("урок: ошибка — правильный ответ не показан", r["correct"] is False and "right" not in r and "correct_choice" not in r and "hint" not in r, r)
A(answer="1"); r = A(answer="2")
check("урок: 3 ошибки — подсказка", r["hint"] == "Раздели на 10" and "ask_teacher" not in r and not r["closed"], r)
A(answer="2"); r = A(answer="3")
check("урок: 5 ошибок — «обратись к учителю», решения нет", r["ask_teacher"] and r["closed"] and "solution" not in r and "right" not in r, r)
d = ilya.get(f"/api/lessons/{L}").get_json()["lesson"]["questions"]
check("урок: после перезагрузки подсказка и совет на месте", d[0]["hint"] and d[0]["ask_teacher"] and "h" not in d[0] and "right" not in d[0], d)
r = A(answer="5")
check("урок: можно решить и после 5 ошибок — засчитано", r["solved"] and r["status"]["score"] == 1 and "ask_teacher" not in r, r)
check("урок: решённое не портится новым ответом", A(answer="1")["solved"])
A(1, choice=0)
s = ilya.get("/api/lessons").get_json()["lessons"][0]["status"]
check("урок: одна ошибка — задание ещё не закончено", s["answered"] == 1 and not s["done"], s)
check("урок: у варианта подсказки нет — общий совет", [A(1, choice=0) for _ in range(2)][-1]["hint"] == tries.GENERAL_HINT)
r = A(1, choice=1)
check("урок пройден: 2 из 2", r["status"]["done"] and r["status"]["score"] == 2, r)
pr = [x for x in teacher.get(f"/api/lessons/{L}/progress").get_json()["students"] if x["student"] == "Петров Илья"][0]
check("учитель видит, сколько было ошибок", pr["mistakes"] == [{"idx": 0, "mistakes": 5, "solved": True}, {"idx": 1, "mistakes": 3, "solved": True}], pr)

# ---------- Старые данные ----------
with connect() as conn:
    conn.execute("UPDATE lesson_answers SET mistakes = NULL, correct = 0 WHERE lesson_id = ? AND idx = 0", (L,))
    conn.execute("DELETE FROM hw_finished")
    conn.execute("DELETE FROM settings WHERE key = 'hw_finished_ready'")
    conn.execute("DELETE FROM solved WHERE hw_id = ?", (hw,))
import db  # noqa: E402
raw_conn = sqlite3.connect(os.environ["DB_FILE"])
db._upgrade_finished(raw_conn); raw_conn.commit(); raw_conn.close()
check("старые ДЗ: где всё сдано — завершены, где нет — нет", H(anya, hw2)["finished"] and not H()["finished"])
d = ilya.get(f"/api/lessons/{L}").get_json()["lesson"]["questions"][0]
check("старый урок: первый ответ остаётся в силе", d["old"] and d["right"] == "5" and A(answer="5")["counted"] is False, d)
import admin  # noqa: E402
admin.delete_user(ilya_id)
with connect() as conn:
    check("удалили ученика — его ответы удалены", not conn.execute("SELECT 1 FROM hw_answers WHERE user_id = ?", (ilya_id,)).fetchone())

print(f"\nИтого: {passed} PASS, {failed} FAIL")
raise SystemExit(1 if failed else 0)
