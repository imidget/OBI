"""Резервные копии: база, фото профиля, картинки заданий и журнал — в один zip-архив.

Запуск вручную:            python backup.py
Список копий:              python backup.py --list
Восстановить из копии:     python backup.py --restore backups/vektor-2026-12-24_0330.zip
                           (сначала остановите сайт; текущие данные сохранятся рядом с пометкой before-restore)

Автоматически: когда сайт запущен (serve.py или server.py), копия делается раз в сутки около 03:30 по Москве
и сразу при запуске, если последней копии больше суток. Хранятся копии за последние BACKUP_KEEP_DAYS дней
(по умолчанию 14), но не меньше трёх последних.

База копируется встроенным в SQLite способом «онлайн-копии»: сайт может работать в это время,
копия получается целой. После копирования архив проверяется (PRAGMA integrity_check).

ВАЖНО: копия на том же сервере не спасёт, если сломается сам сервер. Поэтому:
- задайте BACKUP_COPY_DIR — вторую папку (например, подключённый диск), туда кладётся ещё одна копия;
- и/или раз в неделю скачивайте свежую копию в админке (/admin → «Резервные копии»).
В архиве личные данные учеников: храните его так же бережно, как саму базу.
"""

import json
import os
import shutil
import sqlite3
import sys
import tempfile
import threading
import time
import zipfile
from datetime import datetime, timedelta

import db
import gifts
import images
import journal
from accounts import MOSCOW

ROOT = os.path.dirname(os.path.abspath(__file__))
BACKUP_DIR = os.getenv("BACKUP_DIR") or os.path.join(ROOT, "backups")
BACKUP_COPY_DIR = os.getenv("BACKUP_COPY_DIR", "").strip()
KEEP_DAYS = int(os.getenv("BACKUP_KEEP_DAYS", "14"))
KEEP_MIN = 3
DAILY_AT = (3, 30)          # когда делать ежедневную копию (МСК)
PREFIX, SUFFIX = "vektor-", ".zip"

# что кладём в архив, кроме базы: (папка на диске, папка в архиве)
FOLDERS = lambda: [(gifts.PHOTO_DIR, "photos"), (images.IMAGE_DIR, "images")]  # noqa: E731
FILES = lambda: [(journal.LOG_FILE, "journal.jsonl")]  # noqa: E731


def _now():
    return datetime.now(MOSCOW)


def _sqlite_copy(dest_path):
    """Целая копия базы, даже если сайт сейчас в неё пишет."""
    src = sqlite3.connect(db.DB_FILE, timeout=30)
    try:
        dst = sqlite3.connect(dest_path)
        with dst:
            src.backup(dst)
        dst.close()
    finally:
        src.close()


def _check_db(path):
    conn = sqlite3.connect(path)
    try:
        result = conn.execute("PRAGMA integrity_check").fetchone()[0]
        users = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
    finally:
        conn.close()
    return result == "ok", users


def make(reason="manual"):
    """Делает копию. Возвращает сведения о ней (имя, размер, сколько пользователей, проверка)."""
    os.makedirs(BACKUP_DIR, exist_ok=True)
    name = f"{PREFIX}{_now().strftime('%Y-%m-%d_%H%M%S')}{SUFFIX}"
    path = os.path.join(BACKUP_DIR, name)
    with tempfile.TemporaryDirectory() as tmp:
        db_copy = os.path.join(tmp, "vektor.db")
        _sqlite_copy(db_copy)
        ok, users = _check_db(db_copy)
        if not ok:
            raise RuntimeError("Копия базы не прошла проверку целостности — архив не создан.")
        partial = path + ".part"
        with zipfile.ZipFile(partial, "w", zipfile.ZIP_DEFLATED) as z:
            z.write(db_copy, "vektor.db")
            files = 1
            for folder, arc in FOLDERS():
                if os.path.isdir(folder):
                    for fname in sorted(os.listdir(folder)):
                        full = os.path.join(folder, fname)
                        if os.path.isfile(full) and not os.path.islink(full):
                            z.write(full, f"{arc}/{fname}", compress_type=zipfile.ZIP_STORED)  # картинки уже сжаты
                            files += 1
            for src, arc in FILES():
                if os.path.isfile(src):
                    z.write(src, arc)
                    files += 1
            info = {"created": _now().isoformat(timespec="seconds"), "reason": reason, "users": users, "files": files,
                    "format": 1}
            z.writestr("backup.json", json.dumps(info, ensure_ascii=False, indent=2))
        os.replace(partial, path)
    os.chmod(path, 0o600)  # только владелец: в архиве личные данные
    copied_to = None
    if BACKUP_COPY_DIR:
        try:
            os.makedirs(BACKUP_COPY_DIR, exist_ok=True)
            shutil.copy2(path, os.path.join(BACKUP_COPY_DIR, name))
            copied_to = BACKUP_COPY_DIR
            _prune(BACKUP_COPY_DIR)
        except OSError as e:
            print(f"[backup] вторая копия не записана: {type(e).__name__}", file=sys.stderr)
    _prune(BACKUP_DIR)
    return {"name": name, "size": os.path.getsize(path), "users": users, "files": info["files"], "copied_to": copied_to}


def _prune(folder):
    """Удаляет копии старше KEEP_DAYS, но всегда оставляет KEEP_MIN последних."""
    items = list_backups(folder)
    border = _now() - timedelta(days=KEEP_DAYS)
    for item in items[KEEP_MIN:]:
        if item["created"] < border:
            try:
                os.remove(os.path.join(folder, item["name"]))
            except OSError:
                pass


def list_backups(folder=None):
    """Копии от новых к старым: имя, размер, время создания."""
    folder = folder or BACKUP_DIR
    if not os.path.isdir(folder):
        return []
    result = []
    for fname in os.listdir(folder):
        if fname.startswith(PREFIX) and fname.endswith(SUFFIX):
            try:
                created = datetime.strptime(fname[len(PREFIX):-len(SUFFIX)], "%Y-%m-%d_%H%M%S").replace(tzinfo=MOSCOW)
            except ValueError:
                continue
            result.append({"name": fname, "size": os.path.getsize(os.path.join(folder, fname)), "created": created})
    return sorted(result, key=lambda r: r["created"], reverse=True)


def path_of(name):
    """Путь к копии по имени — только к настоящей копии из папки BACKUP_DIR."""
    if name not in {b["name"] for b in list_backups()}:
        return None
    return os.path.join(BACKUP_DIR, name)


def restore(archive):
    """Восстанавливает данные из архива. Сайт должен быть остановлен."""
    with zipfile.ZipFile(archive) as z:
        names = z.namelist()
        if "vektor.db" not in names or "backup.json" not in names:
            raise RuntimeError("Это не архив резервной копии «Вектора успеха».")
        for n in names:  # защита от архивов с путями вида ../../
            if n.startswith("/") or ".." in n.split("/"):
                raise RuntimeError(f"Подозрительный путь в архиве: {n}")
        info = json.loads(z.read("backup.json"))
        stamp = _now().strftime("%Y%m%d-%H%M%S")
        with tempfile.TemporaryDirectory() as tmp:
            z.extract("vektor.db", tmp)
            ok, users = _check_db(os.path.join(tmp, "vektor.db"))
            if not ok:
                raise RuntimeError("База в архиве повреждена — восстановление отменено.")
            # текущие данные не удаляем, а откладываем в сторону
            for suffix in ("", "-wal", "-shm"):
                if os.path.exists(db.DB_FILE + suffix):
                    os.replace(db.DB_FILE + suffix, f"{db.DB_FILE}{suffix}.before-restore-{stamp}")
            os.makedirs(os.path.dirname(db.DB_FILE), exist_ok=True)
            shutil.move(os.path.join(tmp, "vektor.db"), db.DB_FILE)
        for folder, arc in FOLDERS():
            members = [n for n in names if n.startswith(arc + "/") and not n.endswith("/")]
            if os.path.isdir(folder):
                os.replace(folder, f"{folder}.before-restore-{stamp}")
            os.makedirs(folder, exist_ok=True)
            for n in members:
                target = os.path.join(folder, os.path.basename(n))
                with z.open(n) as src, open(target, "wb") as dst:
                    shutil.copyfileobj(src, dst)
        for src, arc in FILES():
            if arc in names:
                if os.path.exists(src):
                    os.replace(src, f"{src}.before-restore-{stamp}")
                with z.open(arc) as f_in, open(src, "wb") as f_out:
                    shutil.copyfileobj(f_in, f_out)
    return {"created": info.get("created"), "users": users}


# ---------- Автоматически, пока работает сайт ----------

_started = False


def _due(last, now):
    """Пора ли делать копию: последней нет, ей больше суток, или наступило время ежедневной."""
    if last is None or now - last >= timedelta(hours=24):
        return True
    today_mark = now.replace(hour=DAILY_AT[0], minute=DAILY_AT[1], second=0, microsecond=0)
    return now >= today_mark and last < today_mark


def _loop():
    while True:
        try:
            items = list_backups()
            last = items[0]["created"] if items else None
            if _due(last, _now()):
                info = make("auto")
                print(f"[backup] копия {info['name']}: {info['users']} пользователей, {info['size'] // 1024} КБ")
        except Exception as e:  # поток не должен падать
            print(f"[backup] не получилось: {type(e).__name__}: {e}", file=sys.stderr)
        time.sleep(600)  # проверяем раз в 10 минут


def start_background():
    global _started
    if _started or os.getenv("BACKUP_AUTO", "1") == "0":
        return False
    _started = True
    threading.Thread(target=_loop, daemon=True, name="backup").start()
    return True


def _size(n):
    return f"{n / 1024 / 1024:.1f} МБ" if n >= 1024 * 1024 else f"{max(1, n // 1024)} КБ"


if __name__ == "__main__":
    args = sys.argv[1:]
    if args[:1] == ["--list"]:
        items = list_backups()
        if not items:
            print("Копий пока нет.")
        for b in items:
            print(f"{b['name']}  {_size(b['size'])}")
    elif args[:1] == ["--restore"] and len(args) == 2:
        print("Восстановление заменит текущие данные данными из копии.")
        print("Сначала остановите сайт. Текущие данные будут отложены с пометкой before-restore.")
        if input("Продолжить? Введите ДА: ").strip().upper() != "ДА":
            sys.exit("Отменено.")
        info = restore(args[1])
        print(f"Готово: восстановлена копия от {info['created']} ({info['users']} пользователей). Запустите сайт.")
    elif not args:
        info = make("manual")
        print(f"Копия создана: {os.path.join(BACKUP_DIR, info['name'])}")
        print(f"Пользователей: {info['users']}, файлов: {info['files']}, размер: {_size(info['size'])}")
        if info["copied_to"]:
            print(f"Вторая копия: {info['copied_to']}")
    else:
        print(__doc__)
