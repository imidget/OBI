"""Картинки в заданиях и фото решений.

- Учитель прикрепляет картинку к своему заданию (ДЗ или урок): чертёж, график, таблица.
  Её видят все вошедшие пользователи (ученики класса, учителя).
- Ученик прикрепляет до 3 фото решения к развёрнутому ответу в ДЗ.
  Их видят только сам ученик и учителя его класса.

Каждая картинка пересохраняется: уменьшается до 1600 точек по большей стороне,
поворачивается по EXIF и теряет скрытые данные (например, где сделано фото).
Имя файла случайное, адрес отдаётся только вошедшим и с проверкой прав.
"""

import io
import os
import re
import secrets
from datetime import datetime

import accounts
from accounts import AccountError, STUDENT, TEACHER
from db import connect

IMAGE_DIR = os.getenv("IMAGE_DIR") or os.path.join(os.path.dirname(os.path.abspath(__file__)), "logs", "images")
MAX_BYTES = 3 * 1024 * 1024
MAX_SIDE = 1600
MAX_ANSWER_PHOTOS = 3
NAME = re.compile(r"^[0-9a-f]{32}\.(jpg|png)$")


def save(user_row, data):
    """Сохраняет картинку. Возвращает её имя."""
    from PIL import Image, ImageOps, UnidentifiedImageError
    if len(data) > MAX_BYTES:
        raise AccountError("Картинка слишком большая: не больше 3 МБ.")
    try:
        img = Image.open(io.BytesIO(data))
        img.verify()
        img = Image.open(io.BytesIO(data))
        if img.width * img.height > 40_000_000:
            raise AccountError("Слишком большое изображение.")
        fmt = img.format
        img = ImageOps.exif_transpose(img)
    except (UnidentifiedImageError, OSError, ValueError, Image.DecompressionBombError):
        raise AccountError("Это не похоже на картинку. Подойдут JPEG или PNG.")
    img.thumbnail((MAX_SIDE, MAX_SIDE))
    # Чертежи и схемы (PNG) остаются в PNG — так линии чёткие; фото — в JPEG
    as_png = fmt == "PNG"
    if as_png:
        img = img.convert("RGBA") if img.mode in ("RGBA", "LA", "P") else img.convert("RGB")
    else:
        img = img.convert("RGB")
    name = secrets.token_hex(16) + (".png" if as_png else ".jpg")
    os.makedirs(IMAGE_DIR, exist_ok=True)
    path = os.path.join(IMAGE_DIR, name)
    if as_png:
        img.save(path, "PNG")
    else:
        img.save(path, "JPEG", quality=85)
    kind = "task" if user_row["role"] == TEACHER else "answer"
    with connect() as conn:
        conn.execute("INSERT INTO images (name, owner_id, kind, cls, created) VALUES (?, ?, ?, ?, ?)",
                     (name, user_row["id"], kind, user_row["cls"] if user_row["role"] == STUDENT else None,
                      datetime.now().isoformat(timespec="seconds")))
    return name


def _row(name):
    if not isinstance(name, str) or not NAME.match(name):
        return None
    with connect() as conn:
        return conn.execute("SELECT * FROM images WHERE name = ?", (name,)).fetchone()


def check_task_image(name):
    """Картинка для задания: пусто или загруженная учителем. Возвращает имя или None."""
    if not name:
        return None
    row = _row(name)
    if row is None or row["kind"] != "task":
        raise AccountError("Картинка к заданию не найдена — загрузите её ещё раз.")
    return name


def check_answer_photos(student_row, names):
    """Фото к ответу ученика: только его собственные, не больше трёх."""
    names = [n for n in (names or []) if n]
    if len(names) > MAX_ANSWER_PHOTOS:
        raise AccountError(f"Не больше {MAX_ANSWER_PHOTOS} фото к одному ответу.")
    for n in names:
        row = _row(n)
        if row is None or row["kind"] != "answer" or row["owner_id"] != student_row["id"]:
            raise AccountError("Фото не найдено — загрузите его ещё раз.")
    return list(dict.fromkeys(names))


def can_view(user_row, name):
    row = _row(name)
    if row is None:
        return None
    if row["kind"] == "task":
        return row
    if user_row["id"] == row["owner_id"]:
        return row
    if user_row["role"] == TEACHER and accounts.teaches(user_row["id"], row["cls"] or ""):
        return row
    return None


def path(name):
    return os.path.join(IMAGE_DIR, name)
