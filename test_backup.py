"""Проверка резервных копий: python test_backup.py (всё во временных папках)."""

import os
import re
import sqlite3
import tempfile
import threading
import zipfile
from datetime import datetime, timedelta

TMP = tempfile.mkdtemp()
os.environ["DB_FILE"] = os.path.join(TMP, "logs", "vektor.db")
os.environ["TEACHER_INVITE_CODE"] = "code-1"
os.environ["OPERATOR_PASSWORD"] = "test-password-123"
os.environ["ADMIN_PASSWORD"] = "admin-pass-123456"
os.environ["PHOTO_DIR"] = os.path.join(TMP, "photos")
os.environ["IMAGE_DIR"] = os.path.join(TMP, "images")
os.environ["BACKUP_DIR"] = os.path.join(TMP, "backups")
os.environ["BACKUP_COPY_DIR"] = os.path.join(TMP, "second-disk")

import server  # noqa: E402
import accounts  # noqa: E402
import backup  # noqa: E402
import db  # noqa: E402
from accounts import MOSCOW  # noqa: E402
import journal  # noqa: E402

server.accounts.check_class_code = lambda cls, code: None  # код класса проверяет test_roster.py

journal.LOG_FILE = os.path.join(TMP, "logs", "journal.jsonl")  # настоящий журнал проекта тест не трогает
os.makedirs(os.path.dirname(journal.LOG_FILE), exist_ok=True)
with open(journal.LOG_FILE, "w") as f:
    f.write('{"test": 1}\n')

passed = failed = 0


def check(name, ok, detail=""):
    global passed, failed
    ok = bool(ok)
    passed += ok
    failed += not ok
    print("PASS" if ok else "FAIL", name, "" if ok else f"\n     {detail}")


accounts.register("student", {"surname": "Петров", "name": "Илья", "cls": "9А", "pw": "pass123"})
os.makedirs(os.environ["IMAGE_DIR"], exist_ok=True)
with open(os.path.join(os.environ["IMAGE_DIR"], "a" * 32 + ".jpg"), "wb") as f:
    f.write(b"\xff\xd8 fake jpeg")

# ---------- Копия, пока сайт пишет в базу ----------
stop = False


def writer():
    i = 0
    while not stop:
        i += 1
        try:
            accounts.register("student", {"surname": "Писатель", "name": f"Номер{'а' * (i % 30)}", "cls": f"{i % 11 + 1}Б", "pw": "pass123"})
        except accounts.AccountError:
            pass


th = threading.Thread(target=writer)
th.start()
info = backup.make("test")
stop = True
th.join()
path = os.path.join(backup.BACKUP_DIR, info["name"])
check("копия создана, пока сайт пишет в базу", os.path.exists(path) and info["users"] >= 1, info)
with zipfile.ZipFile(path) as z:
    names = z.namelist()
    check("в архиве база, картинки и сведения", {"vektor.db", "backup.json"} <= set(names) and any(n.startswith("images/") for n in names), names)
    tmp_db = os.path.join(TMP, "check.db")
    with open(tmp_db, "wb") as f:
        f.write(z.read("vektor.db"))
check("база в архиве целая", sqlite3.connect(tmp_db).execute("PRAGMA integrity_check").fetchone()[0] == "ok")
check("архив доступен только владельцу", oct(os.stat(path).st_mode & 0o777) == "0o600", oct(os.stat(path).st_mode))
check("вторая копия на другом диске", os.path.exists(os.path.join(os.environ["BACKUP_COPY_DIR"], info["name"])))

# ---------- Хранение: старые удаляются, три последних остаются ----------
old = (datetime.now(MOSCOW) - timedelta(days=40))
for k in range(5):
    name = f"vektor-{(old - timedelta(days=k)).strftime('%Y-%m-%d_%H%M%S')}.zip"
    open(os.path.join(backup.BACKUP_DIR, name), "wb").close()
backup._prune(backup.BACKUP_DIR)
left = backup.list_backups()
check("старые копии удалены, но не меньше трёх", len(left) == 3 and left[0]["name"] == info["name"], [b["name"] for b in left])
backup.KEEP_MIN = 3

# ---------- Когда делать автоматически ----------
now = datetime(2026, 12, 24, 3, 40, tzinfo=MOSCOW)
check("копий нет — пора", backup._due(None, now))
check("вчерашняя в 03:30 — пора сегодня после 03:30", backup._due(now - timedelta(hours=23, minutes=55), now))
check("сегодняшняя после 03:30 — не пора", not backup._due(now.replace(hour=3, minute=35), now))
check("днём, если сегодня уже была — не пора", not backup._due(now.replace(hour=3, minute=35), now.replace(hour=15)))
check("копии больше суток — пора даже днём", backup._due(now - timedelta(hours=25), now.replace(hour=15)))

# ---------- Восстановление ----------
accounts.register("student", {"surname": "Новый", "name": "Ученик", "cls": "9А", "pw": "pass123"})
with db.connect() as conn:
    before = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
r = backup.restore(path)
db._ready = False
with db.connect() as conn:
    after = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
    has_new = conn.execute("SELECT 1 FROM users WHERE surname = 'Новый'").fetchone()
check("восстановление вернуло данные на момент копии", after == r["users"] and not has_new and after < before, (before, after, r))
saved = [f for f in os.listdir(os.path.dirname(db.DB_FILE)) if "before-restore" in f]
check("текущие данные перед восстановлением отложены, а не удалены", any(f.startswith("vektor.db.before-restore") for f in saved), saved)
check("картинки восстановлены", os.path.exists(os.path.join(os.environ["IMAGE_DIR"], "a" * 32 + ".jpg")))
evil = os.path.join(TMP, "evil.zip")
with zipfile.ZipFile(evil, "w") as z:
    z.writestr("vektor.db", "x")
    z.writestr("backup.json", "{}")
    z.writestr("../../etc/passwd", "x")
try:
    backup.restore(evil)
    check("архив с путём ../ отклонён", False)
except RuntimeError:
    check("архив с путём ../ отклонён", True)
try:
    backup.restore(os.path.join(TMP, "check.db"))
    check("не архив копии — отклонён", False)
except Exception:
    check("не архив копии — отклонён", True)

# ---------- Админка ----------
c = server.app.test_client()
page = c.get("/admin").get_data(as_text=True)
tok = re.search(r'name="csrf" value="([^"]+)"', page).group(1)
check("без входа копию не скачать", c.get(f"/admin/backup/{info['name']}").status_code in (302, 401))
c.post("/admin/login", data={"password": "admin-pass-123456", "csrf": tok})
h = c.get("/admin").get_data(as_text=True)
check("в админке список копий", "Резервные копии" in h and info["name"] in h)
tok = re.search(r'name="csrf" value="([^"]+)"', h).group(1)
check("без CSRF-токена копию не сделать", c.post("/admin/backup", data={}).status_code in (400, 403))
r = c.post("/admin/backup", data={"csrf": tok}).get_data(as_text=True)
check("кнопка «Сделать копию сейчас»", "Копия создана" in r)
d = c.get(f"/admin/backup/{info['name']}")
check("админ скачивает копию", d.status_code == 200 and d.data[:2] == b"PK" and "attachment" in d.headers["Content-Disposition"])
check("чужой файл через адрес копии не скачать", c.get("/admin/backup/..%2Flogs%2Fvektor.db").status_code == 404
      and c.get("/admin/backup/vektor.db").status_code == 404)

print(f"\nИтого: {passed} PASS, {failed} FAIL")
