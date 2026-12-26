"""Проверка уроков (задания на уроке) и теории (темы, конспект, видео): python test_lessons.py (на временной базе)."""

import os
import tempfile
from datetime import date, timedelta

os.environ["DB_FILE"] = os.path.join(tempfile.mkdtemp(), "test.db")
os.environ["TEACHER_INVITE_CODE"] = "code-1"
os.environ["OPERATOR_PASSWORD"] = "test-password-123"
os.environ["PHOTO_DIR"] = tempfile.mkdtemp()

import server  # noqa: E402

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


teacher, other_teacher, student, stranger = client("10.3.0.1"), client("10.3.0.2"), client("10.3.0.3"), client("10.3.0.4")
teacher.post("/api/register", json={"role": "teacher", "subjects": "Математика", "surname": "Иванова", "name": "Мария", "patronymic": "Петровна", "pw": "x" * 12, "code": "code-1"})
other_teacher.post("/api/register", json={"role": "teacher", "subjects": "Математика", "surname": "Ли", "name": "Анна", "pw": "y" * 12, "code": "code-1"})
teacher.post("/api/classes", json={"cls": "10А"})
student.post("/api/register", json={"role": "student", "surname": "Петров", "name": "Илья", "cls": "10А", "pw": "pass123"})
stranger.post("/api/register", json={"role": "student", "surname": "Чужой", "name": "Ученик", "cls": "9Б", "pw": "pass123"})

today = date.today().isoformat()
tomorrow = (date.today() + timedelta(days=1)).isoformat()
LESSON = {"cls": "10А", "title": "Дроби и проценты", "day": today,
          "questions": [{"type": "choice", "q": "50% от 80?", "options": ["20", "40", "60"], "correct": 1},
                        {"type": "number", "q": "Найдите 25% от 64.", "a": "16", "tag": "ФИПИ"},
                        {"type": "number", "q": "0,3 в процентах?", "a": "30"},
                        {"type": "text", "q": "Объясните, зачем нужны проценты."},
                        {"type": "choice", "q": "", "options": ["", ""], "correct": 0}]}  # пустой блок — пропускается

# ---------- Уроки: создание ----------
check("ученик не создаёт уроки", student.post("/api/lessons", json=LESSON).status_code == 403)
check("чужой учитель не создаёт урок для 10А", other_teacher.post("/api/lessons", json=LESSON).status_code == 400)
check("вариант без правильного ответа — отклонён", teacher.post("/api/lessons", json={**LESSON, "questions": [{"type": "choice", "q": "x", "options": ["a", "b"], "correct": 5}]}).status_code == 400)
check("числовое задание без ответа — отклонено", teacher.post("/api/lessons", json={**LESSON, "questions": [{"type": "number", "q": "x", "a": ""}]}).status_code == 400)
check("ответ не число — отклонён", teacher.post("/api/lessons", json={**LESSON, "questions": [{"type": "number", "q": "x", "a": "сорок"}]}).status_code == 400)
check("неизвестный тип — отклонён", teacher.post("/api/lessons", json={**LESSON, "questions": [{"type": "photo", "q": "x"}]}).status_code == 400)
check("урок без заданий — отклонён", teacher.post("/api/lessons", json={"cls": "10А", "title": "Пусто"}).status_code == 400)
r = teacher.post("/api/lessons", json=LESSON).get_json()
check("урок создан", r["ok"], r)
lid = r["id"]
future = teacher.post("/api/lessons", json={**LESSON, "title": "Завтрашний", "day": tomorrow}).get_json()["id"]
d = teacher.get(f"/api/lessons/{lid}").get_json()["lesson"]
check("учитель видит задания с ответами", [q["type"] for q in d["questions"]] == ["choice", "number", "number", "text"] and d["questions"][1]["a"] == "16", d["questions"])

# урок дня
lod = student.get("/api/lesson-of-day").get_json()["lesson"]
check("урок дня — сегодняшний, а не завтрашний", lod and lod["id"] == lid, lod)
check("учитель видит урок дня класса", teacher.get("/api/lesson-of-day?cls=10А").get_json()["lesson"]["id"] == lid)
check("на главной ученика — урок дня", student.get("/api/dashboard").get_json()["lesson"]["title"] == "Дроби и проценты")

# ---------- Уроки: ученик ----------
lst = student.get("/api/lessons").get_json()["lessons"]
check("ученик видит уроки своего класса", {l["id"] for l in lst} == {lid, future}, lst)
d = student.get(f"/api/lessons/{lid}").get_json()["lesson"]
check("правильных ответов ученик не получает",
      len(d["questions"]) == 4 and all("correct" not in q and "a" not in q and "right" not in q for q in d["questions"]), d["questions"])
check("варианты видны только у задания с вариантами", "options" in d["questions"][0] and "options" not in d["questions"][1])
check("чужой класс урок не видит", stranger.get(f"/api/lessons/{lid}").status_code == 404)
r = student.post(f"/api/lessons/{lid}/answer", json={"idx": 0, "choice": 0}).get_json()
check("неверный вариант: правильный не показан", r["correct"] is False and "correct_choice" not in r and "right" not in r and r["mistakes"] == 1, r)
for _ in range(4):
    r = student.post(f"/api/lessons/{lid}/answer", json={"idx": 0, "choice": 0}).get_json()
check("5 ошибок: задание закончено, совет обратиться к учителю", r["closed"] and r["ask_teacher"] and r["status"]["score"] == 0, r)
check("пустой числовой ответ — отклонён", student.post(f"/api/lessons/{lid}/answer", json={"idx": 1, "answer": " "}).status_code == 400)
r = student.post(f"/api/lessons/{lid}/answer", json={"idx": 1, "answer": " 16 "}).get_json()
check("число верно", r["correct"] is True and r["solved"], r)
for _ in range(5):
    r = student.post(f"/api/lessons/{lid}/answer", json={"idx": 2, "answer": "0,3"}).get_json()
check("число неверно: правильный не показан", r["correct"] is False and "right" not in r and "30" not in str(r), r)
r = student.post(f"/api/lessons/{lid}/answer", json={"idx": 3, "answer": "Чтобы сравнивать доли."}).get_json()
check("развёрнутый ответ принят без оценки", r["correct"] is None and r["counted"], r)
check("урок пройден: 1 из 3 проверяемых", r["status"]["done"] and r["status"]["score"] == 1 and r["status"]["graded"] == 3 and r["status"]["total"] == 4, r)
d = student.get(f"/api/lessons/{lid}").get_json()["lesson"]["questions"]
check("после ответа виден свой ответ, но не правильный", d[0]["choice"] == 0 and "right" not in d[0] and d[2]["answer"] == "0,3" and "right" not in d[2] and d[3]["answer"].startswith("Чтобы"), d)
check("неверный номер задания", student.post(f"/api/lessons/{lid}/answer", json={"idx": 9, "choice": 0}).status_code == 400)

# ---------- Уроки: учитель ----------
lst = teacher.get("/api/lessons?cls=10А").get_json()["lessons"]
check("учитель видит, сколько прошли", [l for l in lst if l["id"] == lid][0]["done"] == 1, lst)
pr = teacher.get(f"/api/lessons/{lid}/progress").get_json()["students"]
check("прогресс по ученикам и развёрнутые ответы",
      len(pr) == 1 and pr[0]["score"] == 1 and pr[0]["done"] and pr[0]["texts"] == [{"idx": 3, "q": "Объясните, зачем нужны проценты.", "answer": "Чтобы сравнивать доли.", "pts": None, "max": 3}] and pr[0]["pending"] == 1, pr)
check("чужой учитель прогресс не видит", other_teacher.get(f"/api/lessons/{lid}/progress").status_code == 404)
check("чужой учитель не удаляет", other_teacher.delete(f"/api/lessons/{lid}", json={}).status_code == 404)
check("учитель удаляет урок", teacher.delete(f"/api/lessons/{future}", json={}).get_json()["ok"])
check("урок удалён", future not in {l["id"] for l in student.get("/api/lessons").get_json()["lessons"]})

# ---------- Урок в реальном времени ----------
lv = teacher.get(f"/api/lessons/{lid}/live").get_json()
check("живой урок: учеников в классе", lv["ok"] and lv["students"] == 1, lv)
check("задание 1: ответил 1, верно 0, выбор по вариантам", lv["tasks"][0]["answered"] == 1 and lv["tasks"][0]["correct"] == 0 and lv["tasks"][0]["counts"] == [1, 0, 0], lv["tasks"][0])
check("числовое: верно 1 из 1", lv["tasks"][1]["correct"] == 1 and lv["tasks"][1]["right"] == "16")
check("развёрнутое: без оценки", lv["tasks"][3]["correct"] is None and lv["tasks"][3]["answered"] == 1)
check("по ученику: что ответил", [m["state"] for m in lv["rows"][0]["marks"]] == ["bad", "ok", "bad", "text"] and lv["rows"][0]["marks"][2]["answer"] == "0,3", lv["rows"])
check("ученик живой урок не видит", student.get(f"/api/lessons/{lid}/live").status_code == 403)
check("чужой учитель не видит", other_teacher.get(f"/api/lessons/{lid}/live").status_code == 404)

# ---------- Теория: темы ----------
check("ученик не добавляет темы", student.post("/api/topics", json={"cls": "10А", "title": "x"}).status_code == 403)
check("чужой учитель не добавляет тему в 10А", other_teacher.post("/api/topics", json={"cls": "10А", "title": "x"}).status_code == 400)
check("тема без названия — отклонена", teacher.post("/api/topics", json={"cls": "10А", "title": " "}).status_code == 400)
t1 = teacher.post("/api/topics", json={"cls": "10А", "title": "Натуральные числа"}).get_json()["id"]
t2 = teacher.post("/api/topics", json={"cls": "10А", "title": "Дроби"}).get_json()["id"]
t3 = teacher.post("/api/topics", json={"cls": "10А", "title": "Проценты"}).get_json()["id"]
check("темы идут по порядку программы", [t["id"] for t in teacher.get("/api/topics?cls=10А").get_json()["topics"]] == [t1, t2, t3])
teacher.post(f"/api/topics/{t3}/move", json={"dir": "up"})
check("тему можно поднять выше", [t["id"] for t in teacher.get("/api/topics?cls=10А").get_json()["topics"]] == [t1, t3, t2])
teacher.post(f"/api/topics/{t1}/move", json={"dir": "up"})
check("первую тему выше не поднять", [t["id"] for t in teacher.get("/api/topics?cls=10А").get_json()["topics"]][0] == t1)
r = teacher.post(f"/api/topics/{t2}", json={"summary": "Дробь — часть целого."}).get_json()
check("конспект сохранён", r["ok"] and r["topic"]["summary"] == "Дробь — часть целого." and r["topic"]["video"] is None, r)
check("видео не https — отклонено", teacher.post(f"/api/topics/{t2}", json={"video": "http://youtu.be/dQw4w9WgXcQ"}).status_code == 400)
r = teacher.post(f"/api/topics/{t2}", json={"video": "https://youtu.be/dQw4w9WgXcQ"}).get_json()
check("видео YouTube встроено", r["topic"]["embed"] == {"kind": "iframe", "src": "https://www.youtube-nocookie.com/embed/dQw4w9WgXcQ"}, r)
check("конспект не стёрся при сохранении видео", r["topic"]["summary"] == "Дробь — часть целого.")
check("чужой учитель не меняет тему", other_teacher.post(f"/api/topics/{t2}", json={"summary": "x"}).status_code == 400)
st = student.get("/api/topics").get_json()["topics"]
check("ученик видит темы своего класса с конспектом и видео", [t["title"] for t in st] == ["Натуральные числа", "Проценты", "Дроби"] and st[2]["embed"]["kind"] == "iframe", st)
check("ученик другого класса темы 10А не видит", stranger.get("/api/topics").get_json()["topics"] == [])
check("учитель не видит темы чужого класса", teacher.get("/api/topics?cls=9Б").status_code == 403)
check("ученик не удаляет тему", student.delete(f"/api/topics/{t1}", json={}).status_code == 403)
check("учитель удаляет тему", teacher.delete(f"/api/topics/{t1}", json={}).get_json()["ok"] and len(student.get("/api/topics").get_json()["topics"]) == 2)

# ---------- Встраивание видео ----------
import theory  # noqa: E402
E = theory.embed
check("YouTube watch", E("https://www.youtube.com/watch?v=dQw4w9WgXcQ&t=10")["src"].endswith("/embed/dQw4w9WgXcQ"))
check("YouTube shorts", E("https://youtube.com/shorts/dQw4w9WgXcQ")["src"].endswith("/embed/dQw4w9WgXcQ"))
check("RuTube", E("https://rutube.ru/video/0123456789abcdef0123456789abcdef/") == {"kind": "iframe", "src": "https://rutube.ru/play/embed/0123456789abcdef0123456789abcdef"})
check("VK Видео", E("https://vkvideo.ru/video-12345_456239017") == {"kind": "iframe", "src": "https://vk.com/video_ext.php?oid=-12345&id=456239017"})
check("VK со ссылкой из «Поделиться»", E("https://vk.com/video_ext.php?oid=-1&id=2&hash=abc123")["src"].endswith("&hash=abc123"))
check("файл mp4", E("https://example.com/lesson.mp4") == {"kind": "file", "src": "https://example.com/lesson.mp4"})
check("другой сайт — просто ссылка", E("https://example.com/page") is None)
check("подделка YouTube не встраивается", E("https://youtube.com.evil.ru/watch?v=dQw4w9WgXcQ") is None and E("https://youtube.com/watch?v=bad\"id") is None)


print(f"\nИтого: {passed} PASS, {failed} FAIL")
