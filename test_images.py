"""Проверка картинок в заданиях и фото решений: python test_images.py (на временной базе и папке)."""

import io
import os
import tempfile

os.environ["DB_FILE"] = os.path.join(tempfile.mkdtemp(), "test.db")
os.environ["TEACHER_INVITE_CODE"] = "code-1"
os.environ["OPERATOR_PASSWORD"] = "test-password-123"
os.environ["PHOTO_DIR"] = tempfile.mkdtemp()
os.environ["IMAGE_DIR"] = tempfile.mkdtemp()

from PIL import Image  # noqa: E402

import server  # noqa: E402
import images  # noqa: E402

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


def picture(fmt="JPEG", size=(2400, 1200), exif=False):
    img = Image.new("RGB", size, (200, 120, 40))
    buf = io.BytesIO()
    kwargs = {}
    if exif:
        e = Image.Exif()
        e[0x0110] = "Secret Phone"   # модель телефона
        e[0x0112] = 6                # повернуть на 90°
        kwargs["exif"] = e
    img.save(buf, fmt, **kwargs)
    return buf.getvalue()


def upload(c, data, name="pic.jpg", header=True):
    headers = {"X-Vektor": "1"} if header else {}
    return c.post("/api/images", data={"image": (io.BytesIO(data), name)}, headers=headers,
                  content_type="multipart/form-data")


teacher, other_t, ilya, anya, stranger = (client(f"10.7.0.{i}") for i in range(1, 6))
teacher.post("/api/register", json={"role": "teacher", "subjects": "Математика", "surname": "Иванова", "name": "Мария", "patronymic": "Петровна", "pw": "x" * 12, "code": "code-1"})
other_t.post("/api/register", json={"role": "teacher", "subjects": "Математика", "surname": "Ли", "name": "Анна", "pw": "y" * 12, "code": "code-1"})
teacher.post("/api/classes", json={"cls": "10А"})
other_t.post("/api/classes", json={"cls": "9Б"})
ilya.post("/api/register", json={"role": "student", "surname": "Петров", "name": "Илья", "cls": "10А", "pw": "pass123"})
anya.post("/api/register", json={"role": "student", "surname": "Смирнова", "name": "Аня", "cls": "10А", "pw": "pass123"})
stranger.post("/api/register", json={"role": "student", "surname": "Чужой", "name": "Ученик", "cls": "9Б", "pw": "pass123"})

# ---------- Загрузка ----------
check("без особого заголовка загрузка отклонена (защита от CSRF)", upload(teacher, picture(), header=False).status_code == 400)
check("без входа нельзя", upload(client("10.7.0.9"), picture()).status_code == 401)
check("не картинка — понятная ошибка", "не похоже" in upload(teacher, b"%PDF-1.4 not an image").get_json()["error"])
check("больше 3 МБ — отклонено", upload(teacher, b"0" * (3 * 1024 * 1024 + 10)).status_code in (400, 413))
r = upload(teacher, picture(exif=True)).get_json()
check("учитель загрузил картинку", r["ok"] and images.NAME.match(r["name"]), r)
task_img = r["name"]
saved = Image.open(images.path(task_img))
check("картинка уменьшена и повёрнута по EXIF", max(saved.size) == 1600 and saved.size[1] > saved.size[0], saved.size)
check("скрытые данные (модель телефона) удалены", not saved.getexif().get(0x0110))
png = upload(teacher, picture("PNG", (300, 200)), "chart.png").get_json()["name"]
check("чертёж в PNG остаётся PNG", png.endswith(".png"))

# ---------- Картинка в ДЗ ----------
check("ДЗ с чужой/выдуманной картинкой — отклонено",
      teacher.post("/api/homework", json={"cls": "10А", "title": "x", "tasks": [{"q": "q", "a": "1", "img": "0" * 32 + ".jpg"}]}).status_code == 400)
teacher.post("/api/homework", json={"cls": "10А", "title": "Графики", "tasks": [
    {"q": "Найдите значение по графику", "a": "4", "img": png}, {"q": "Опишите решение", "type": "text", "img": task_img}]})
hw = ilya.get("/api/homework").get_json()["homework"][0]
check("ученик видит картинку у задания", hw["tasks"][0]["img"] == png and hw["tasks"][1]["img"] == task_img, hw["tasks"])
check("ученик открывает картинку задания", ilya.get(f"/api/images/{png}").status_code == 200)
check("неверное имя файла — 404", ilya.get("/api/images/..%2F..%2Fvektor.db").status_code == 404)

# ---------- Картинка в уроке ----------
r = teacher.post("/api/lessons", json={"cls": "10А", "title": "Урок с рисунком", "questions": [{"type": "number", "q": "Сколько клеток?", "a": "12", "img": png}]}).get_json()
d = ilya.get(f"/api/lessons/{r['id']}").get_json()["lesson"]
check("в уроке у задания есть картинка", d["questions"][0]["img"] == png)

# ---------- Фото решения ----------
p1 = upload(ilya, picture()).get_json()["name"]
p2 = upload(ilya, picture()).get_json()["name"]
anya_photo = upload(anya, picture()).get_json()["name"]
check("чужое фото к своему ответу прикрепить нельзя",
      ilya.post("/api/homework/submit", json={"hw_id": hw["id"], "idx": 1, "answer": "", "photos": [anya_photo]}).status_code == 400)
check("картинку учителя вместо фото решения — нельзя",
      ilya.post("/api/homework/submit", json={"hw_id": hw["id"], "idx": 1, "photos": [png]}).status_code == 400)
check("больше трёх фото — нельзя",
      ilya.post("/api/homework/submit", json={"hw_id": hw["id"], "idx": 1, "photos": [p1, p2, p1 + "x", "a", "b"]}).status_code == 400)
check("ни текста, ни фото — понятная ошибка", "фото" in ilya.post("/api/homework/submit", json={"hw_id": hw["id"], "idx": 1, "answer": " "}).get_json()["error"])
r = ilya.post("/api/homework/submit", json={"hw_id": hw["id"], "idx": 1, "answer": "", "photos": [p1, p2]}).get_json()
check("ответ только фото — принят на проверку", r["ok"], r)
t = ilya.get("/api/homework").get_json()["homework"][0]["tasks"][1]
check("ученик видит свои фото у ответа", t["photos"] == [p1, p2] and t["status"] == "pending", t)
sub = teacher.get("/api/submissions?cls=10А").get_json()["items"][0]
check("учитель видит фото в ответах на проверку", sub["photos"] == [p1, p2], sub)
check("учитель класса открывает фото решения", teacher.get(f"/api/images/{p1}").status_code == 200)
check("одноклассник фото решения не видит", anya.get(f"/api/images/{p1}").status_code == 404)
check("ученик другого класса не видит", stranger.get(f"/api/images/{p1}").status_code == 404)
check("чужой учитель не видит", other_t.get(f"/api/images/{p1}").status_code == 404)
check("сам ученик видит своё фото", ilya.get(f"/api/images/{p1}").status_code == 200)

# ---------- Удаление аккаунта ----------
import admin  # noqa: E402
from db import connect  # noqa: E402
with connect() as conn:
    ilya_id = conn.execute("SELECT id FROM users WHERE surname = 'Петров'").fetchone()["id"]
admin.delete_user(ilya_id)
check("с аккаунтом удаляются фото решений", not os.path.exists(images.path(p1)) and os.path.exists(images.path(png)))

print(f"\nИтого: {passed} PASS, {failed} FAIL")
