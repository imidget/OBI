"""Два счёта: баллы (рейтинг, оценка за урок) и бонусы («Подарочки»). python test_wallet.py"""

import os
import sqlite3
import tempfile
import threading

os.environ["DB_FILE"] = os.path.join(tempfile.mkdtemp(), "test.db")
os.environ["TEACHER_INVITE_CODE"] = "code-1"
os.environ["OPERATOR_PASSWORD"] = "test-password-123"
os.environ["PHOTO_DIR"] = tempfile.mkdtemp()

import server  # noqa: E402
import db  # noqa: E402
import wallet  # noqa: E402
from testkit import hand_in  # noqa: E402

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


teacher, ilya, anya, mom = (client(f"10.8.0.{i}") for i in range(1, 5))
post(teacher, "/api/register", role="teacher", subjects="Математика", surname="Иванова", name="Мария", pw="x" * 12, code="code-1")
post(teacher, "/api/classes", cls="9А")
ilya_id = post(ilya, "/api/register", role="student", surname="Петров", name="Илья", cls="9А", pw="pass123")["user"]["id"]
anya_id = post(anya, "/api/register", role="student", surname="Агапова", name="Аня", cls="9А", pw="pass123")["user"]["id"]
have = lambda c: (lambda u: (u["pts"], u["bonus"]))(c.get("/api/me").get_json()["user"])  # noqa: E731
hist = lambda c: c.get("/api/points/history").get_json()["history"]  # noqa: E731

# ---------- Правило ----------
check("0 ошибок 3+3, 1–2 — 2+2, 3 — 1+1, дальше 1+0", [wallet.lesson_award(n) for n in range(8)]
      == [(3, 3), (2, 2), (2, 2), (1, 1), (1, 0), (1, 0), (1, 0), (1, 0)])


# ---------- Урок ----------
def lesson(title, n):
    return post(teacher, "/api/lessons", cls="9А", title=title, day="2026-12-01",
                questions=[{"type": "number", "q": str(i), "a": "5"} for i in range(n)] + [{"type": "text", "q": "Почему?", "pts": 7}])["id"]


def solve(c, lid, idx, wrong):
    for _ in range(wrong):
        post(c, f"/api/lessons/{lid}/answer", idx=idx, answer="1")
    return post(c, f"/api/lessons/{lid}/answer", idx=idx, answer="5")


L = lesson("Дроби", 6)
expect = (0, 0)
for idx, (wrong, award) in enumerate([(0, (3, 3)), (1, (2, 2)), (2, (2, 2)), (3, (1, 1)), (4, (1, 0)), (7, (1, 0))]):
    r = solve(ilya, L, idx, wrong)
    expect = (expect[0] + award[0], expect[1] + award[1])
    check(f"ошибок {wrong}: +{award[0]} балл., +{award[1]} бонус.", tuple(r["worth"]) == award and have(ilya) == expect, (r, have(ilya), expect))
solve(ilya, L, 0, 0)
check("второй раз за ту же задачу не дают", have(ilya) == expect)
post(ilya, f"/api/lessons/{L}/answer", idx=6, answer="Потому что")
st = ilya.get("/api/lessons").get_json()["lessons"][0]
check("пока учитель не проверил — баллов и оценки нет", have(ilya) == expect and st["grade"] is None and st["status"]["pending"] == 1 and st["status"]["max"] == 25, st)
T = lambda n, c=teacher, idx=6: c.post(f"/api/lessons/{L}/review", json={"student_id": ilya_id, "idx": idx, "points": n})  # noqa: E731
check("учитель видит, что ждёт проверки", teacher.get("/api/lessons?cls=9А").get_json()["lessons"][0]["pending"] == 1)
check("баллы — только целое от 0 до назначенных 7", all(T(n).status_code == 400 for n in (8, -1, 2.5, "5", None, True)))
check("за обычную задачу баллы вручную не ставят, ученик не ставит себе", T(3, idx=0).status_code == 400 and T(7, ilya).status_code == 403)
check("ответа ещё нет — ставить не за что", teacher.post(f"/api/lessons/{L}/review", json={"student_id": anya_id, "idx": 6, "points": 1}).status_code == 400)
base = expect
check("поставил 5 — баллы и бонусы +5, уведомление", T(5).status_code == 200 and have(ilya) == (base[0] + 5, base[1] + 5)
      and any("5 баллов из 7" in n["text"] for n in ilya.get("/api/notifications").get_json()["items"]), have(ilya))
T(5)
check("тот же балл ещё раз — счёт не растёт", have(ilya) == (base[0] + 5, base[1] + 5))
T(2)
expect = (base[0] + 2, base[1] + 2)
check("исправил на 2 — счёт изменился на разницу", have(ilya) == expect, have(ilya))
st = ilya.get("/api/lessons").get_json()["lessons"][0]
check("итог урока: 12 баллов из 25", st["status"]["points"] == 12 and st["status"]["max"] == 25 and st["status"]["score"] == 6 and st["status"]["pending"] == 0, st)
check("оценка за урок — по баллам: 48% → 3", st["grade"] == 3, st)
L2 = lesson("Гонка", 1)
ts = [threading.Thread(target=solve, args=(anya, L2, 0, 0)) for _ in range(6)]
[t.start() for t in ts]; [t.join() for t in ts]
check("шесть ответов одновременно — начислено один раз", have(anya) == (3, 3), have(anya))
d = anya.get(f"/api/lessons/{L}").get_json()["lesson"]["questions"]
check("до ответа видно, сколько дадут; у развёрнутого — нет", d[0]["worth"] == [3, 3] and "worth" not in d[6], d)
g = teacher.get("/api/gradebook?cls=9А&from=2026-11-20&to=2026-12-20").get_json()
c = [r for r in g["rows"] if r["student"] == "Петров Илья"][0]["cells"][[x["title"] for x in g["columns"]].index("Дроби")]
check("журнал: процент и оценка — по баллам", c["pct"] == 48 and c["points"] == 12 and c["grade"] == 3, c)

# ---------- ДЗ: 3 балла за задачу, развёрнутый ответ — сколько назначил учитель ----------
def give(**data):
    r = post(teacher, "/api/homework", cls="9А", **data)
    return max(h["id"] for h in teacher.get("/api/homework?cls=9А").get_json()["homework"]) if r["ok"] else r


H = lambda c, h: next(x for x in c.get("/api/homework").get_json()["homework"] if x["id"] == h)  # noqa: E731
check("баллы за развёрнутый ответ: 0, 101 и текст — отказ", all("ok" in give(title="x", tasks=[{"q": "?", "type": "text", "pts": n}]) for n in (0, 101, "много", 2.5)))
big = give(title="Пятьдесят", due="2099-12-31", tasks=[{"q": str(i), "a": "1"} for i in range(50)])
check("ДЗ из 50 задач — максимум 150", H(anya, big)["max"] == 150)
before = have(ilya)
r = hand_in(ilya, big, *["1"] * 40, *["0"] * 10)
check("40 верных из 50 — 120 баллов из 150, оценка 4 (80%)", r["score"] == 120 and have(ilya) == (before[0] + 120, before[1] + 120) and H(ilya, big)["grade"] == 4, r)
essay = give(title="Числа", due="2099-12-31", tasks=[{"q": "1", "a": "1"}, {"q": "2", "a": "2"}, {"q": "Сочинение", "type": "text", "pts": 14}])
r = hand_in(anya, essay, "1", "2", "Текст")
check("до проверки: 6 из 20, оценки нет", (r["score"], r["max"]) == (6, 20) and H(anya, essay)["grade"] is None, r)
V = lambda n: teacher.post("/api/submissions/review", json={"student_id": anya_id, "hw_id": essay, "idx": 2, "accept": True, "points": n})  # noqa: E731
check("в очереди проверки виден максимум", teacher.get("/api/submissions?cls=9А").get_json()["items"][0]["max"] == 14)
check("больше назначенного поставить нельзя", V(15).status_code == 400 and V(-1).status_code == 400 and V("7").status_code == 400)
check("учитель поставил 11 — итог 17 из 20 (85%), оценка 5", V(11).status_code == 200 and have(anya) == (20, 20) and H(anya, essay)["score"] == 17
      and H(anya, essay)["grade"] == 5, (have(anya), H(anya, essay)))
check("уведомление: 17 баллов из 20", any("окончательные баллы: 17 баллов из 20" in n["text"] for n in anya.get("/api/notifications").get_json()["items"]))
zero = give(title="Ноль", tasks=[{"q": "Эссе", "type": "text", "pts": 5}])
hand_in(anya, zero, "?")
teacher.post("/api/submissions/review", json={"student_id": anya_id, "hw_id": zero, "idx": 0, "accept": True, "points": 0})
h = H(anya, zero)
check("0 баллов: проверено, не засчитано, оценка 2", h["tasks"][0]["status"] == "accepted" and h["tasks"][0]["pts"] == 0 and h["grade"] == 2 and have(anya) == (20, 20), h)
w = teacher.get(f"/api/check/hw/{zero}/student/{anya_id}").get_json()
check("у учителя работа закрыта", w["state"]["status"] == "done" and w["auto_grade"] == 2, w["state"])
yesterday = (__import__("datetime").datetime.now(server.accounts.MOSCOW).date() - __import__("datetime").timedelta(days=1)).isoformat()
late = give(title="Вчера", due=yesterday, tasks=[{"q": "1", "a": "1"}, {"q": "2", "a": "2"}, {"q": "3", "a": "3"}])
r = hand_in(ilya, late, "1", "2", "3")
check("опоздание до суток: по 2 балла из 3, оценка по баллам — 4", (r["score"], r["max"]) == (6, 9) and H(ilya, late)["grade"] == 4 and H(ilya, late)["late"], r)
with db.connect() as conn:  # как в базе до этой правки: по 10 баллов за задание, max_pts пустой
    conn.execute("UPDATE solved SET pts = 10, max_pts = NULL WHERE hw_id = ?", (late,))
check("старое ДЗ «по 10 баллов» засчитано полностью", (H(ilya, late)["score"], H(ilya, late)["max"], H(ilya, late)["grade"]) == (9, 9, 5), H(ilya, late))
with db.connect() as conn:
    conn.execute("UPDATE solved SET pts = 2, max_pts = 3 WHERE hw_id = ?", (late,))

# ---------- Подарочки ----------
A = lambda pts, bonus, c=teacher: c.post(f"/api/students/{anya_id}/points", json={"delta": pts, "bonus": bonus, "reason": "Олимпиада"})  # noqa: E731
r = post(anya, "/api/gifts/buy", code="smile")
check("баллами подарок не купить: бонусов мало", not r["ok"] and "бонусов" in r["error"], r)
check("учитель начислил только бонусы", A(0, 20).status_code == 200 and have(anya) == (20, 40), have(anya))
place = [x["id"] for x in anya.get("/api/rating").get_json()["rating"]]
r = post(anya, "/api/gifts/buy", code="smile")
check("купила: бонусы списались, баллы и рейтинг — нет", r["ok"] and have(anya) == (20, 10)
      and [x["id"] for x in anya.get("/api/rating").get_json()["rating"]] == place, (r, have(anya)))
check("учитель начислил только баллы", A(5, 0).status_code == 200 and have(anya) == (25, 10))
check("ни баллы, ни бонусы не уходят в минус", A(-29, 0).status_code == 400 and A(0, -14).status_code == 400 and A(-1, -14).status_code == 400
      and have(anya) == (25, 10), have(anya))
check("ноль и ноль, дробь, текст — отказ", all(A(*x).status_code == 400 for x in ((0, 0), (1.5, 0), ("5", 0), (0, True), (5000, 0))))
check("ученик себе не начислит", A(5, 5, anya).status_code == 403)
for c in (ilya, anya):
    check("история сходится со счётом", (sum(x["delta"] for x in hist(c)), sum(x["bonus"] for x in hist(c))) == have(c), hist(c))
d = anya.get("/api/dashboard").get_json()
check("на главной оба счёта", (d["pts"], d["bonus"]) == (25, 10), d)
code = post(ilya, "/api/parent-code")["code"]
post(mom, "/api/register", role="parent", surname="Петрова", name="Ольга", pw="mama-pass-1", code=code)
p = mom.get(f"/api/parent/child/{ilya_id}").get_json()
check("родитель видит оба счёта и баллы за урок", (p["pts"], p["bonus"]) == have(ilya) and any(x["points"] == 12 and x["max"] == 25 for x in p["lessons"]), p["lessons"])
r = post(anya, "/api/chat", message="сколько у меня бонусов?", session_id="w-1")
check("бот называет бонусы", "10" in r["reply"] and "25" in r["reply"], r)

# ---------- Перенос со старой версии, где счёт был один ----------
old = sqlite3.connect(":memory:", isolation_level=None)
old.executescript("""CREATE TABLE users (id INTEGER PRIMARY KEY, pts INTEGER);
CREATE TABLE points_log (id INTEGER PRIMARY KEY, user_id INTEGER, delta INTEGER, reason TEXT, created TEXT);
INSERT INTO users VALUES (1, 60), (2, 10);
INSERT INTO points_log (user_id, delta, reason, created) VALUES (1, 100, 'ДЗ', ''), (1, -30, 'Покупка: Смайлик', ''), (1, -10, 'Учитель И: ошибка', ''), (2, 10, 'ДЗ', '');""")
db._upgrade_bonus(old); db._upgrade_bonus(old)
check("перенос: бонусы — остаток, потраченное вернулось в баллы", old.execute("SELECT pts, bonus FROM users ORDER BY id").fetchall() == [(90, 60), (10, 10)])
check("перенос: история сходится", old.execute("SELECT SUM(delta), SUM(bonus) FROM points_log WHERE user_id = 1").fetchone() == (90, 60))

print(f"\nИтого: {passed} PASS, {failed} FAIL")
raise SystemExit(1 if failed else 0)
