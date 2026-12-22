"""«Подарочки»: бонусы за баллы, история баллов, продление дедлайна, правка баллов учителем.

Всё считается на сервере: баллы списываются и начисляются в одной транзакции
вместе с записью в историю, поэтому баланс и история всегда сходятся.
"""

import io
import os
import secrets
from datetime import date, datetime, timedelta

import accounts
from accounts import AccountError, STUDENT, MOSCOW
from db import connect

# Встроенные бонусы платформы: код → (название, цена)
GIFTS = {
    "smile": ("Смайлик рядом с ником", 30),
    "photo": ("Фото в профиле", 50),
    "extension": ("Продление дедлайна ДЗ", 80),
    "course": ("Небольшой дополнительный курс", 150),
}
EXTENSION_DAYS = 2   # на сколько дней продлевает купленное продление
EMOJIS = ["😀", "😎", "🤓", "🦊", "🐱", "🐼", "🦄", "🚀", "⭐", "🔥", "🌈", "🎧", "⚽", "🎨", "📚", "🧠"]

PHOTO_DIR = os.getenv("PHOTO_DIR") or os.path.join(os.path.dirname(os.path.abspath(__file__)), "logs", "photos")
PHOTO_MAX_BYTES = 3 * 1024 * 1024
PHOTO_SIZE = 256   # фото уменьшается до 256×256


def now_iso():
    return datetime.now().isoformat(timespec="seconds")


def _log(conn, user_id, delta, reason):
    conn.execute("INSERT INTO points_log (user_id, delta, reason, created) VALUES (?, ?, ?, ?)",
                 (user_id, delta, reason, now_iso()))


def _spend(conn, user_id, price, title):
    """Списывает баллы. Если не хватает — ошибка. Вызывать внутри транзакции."""
    cur = conn.execute("UPDATE users SET pts = pts - ? WHERE id = ? AND pts >= ?", (price, user_id, price))
    if cur.rowcount != 1:
        raise AccountError("Не хватает баллов.")
    _log(conn, user_id, -price, f"Покупка: {title}")


def _transaction(conn):
    conn.execute("BEGIN IMMEDIATE")


# ---------- Каталог ----------

def catalog(user_row):
    """Что можно купить: встроенные бонусы и бонусы учителей класса, с отметкой «уже куплено»."""
    with connect() as conn:
        bought = {r["item"] for r in conn.execute("SELECT DISTINCT item FROM purchases WHERE user_id = ?",
                                                  (user_row["id"],))}
        bonuses = conn.execute("SELECT * FROM bonuses WHERE cls = ? ORDER BY price", (user_row["cls"],)).fetchall()
    items = [{"code": code, "title": title, "price": price,
              "owned": code in ("smile", "photo") and code in bought}
             for code, (title, price) in GIFTS.items()]
    items += [{"code": "bonus", "bonus_id": b["id"], "title": b["title"], "price": b["price"],
               "owned": False, "from_teacher": True} for b in bonuses]
    return items


def extendable_homework(user_row):
    """ДЗ, которые можно продлить: срок ещё не прошёл и продления ещё не было."""
    today = datetime.now(MOSCOW).date().isoformat()
    result = []
    for h in accounts.list_homework(user_row["cls"], with_answers=False, user_id=user_row["id"]):
        if h["due"] and h["due"] >= today and not h["extended"]:
            result.append({"id": h["id"], "title": h["title"], "due": h["due"]})
    return result


# ---------- Покупка ----------

def buy(user_row, data):
    """Покупка в «Подарочках». Возвращает (сообщение, текст для учителей класса или None)."""
    code = data.get("code")
    uid = user_row["id"]
    with connect() as conn:
        _transaction(conn)
        try:
            if code in ("smile", "photo"):
                title, price = GIFTS[code]
                if conn.execute("SELECT 1 FROM purchases WHERE user_id = ? AND item = ?", (uid, code)).fetchone():
                    raise AccountError("Этот бонус уже куплен — его можно менять бесплатно в «Профиле».")
                _spend(conn, uid, price, title)
                conn.execute("INSERT INTO purchases (user_id, item, title, price, created) VALUES (?, ?, ?, ?, ?)",
                             (uid, code, title, price, now_iso()))
                if code == "smile":
                    emoji = data.get("emoji") if data.get("emoji") in EMOJIS else EMOJIS[0]
                    conn.execute("UPDATE users SET emoji = ? WHERE id = ?", (emoji, uid))
                message, for_teacher = f"Готово! {title} — теперь твой. Поменять можно в «Профиле».", None

            elif code == "extension":
                title, price = GIFTS[code]
                hw = conn.execute("SELECT * FROM homework WHERE id = ? AND cls = ?",
                                  (int(data.get("hw_id") or 0), user_row["cls"])).fetchone()
                if hw is None:
                    raise AccountError("Выберите домашнее задание.")
                due, source = accounts.personal_due(conn, hw, uid)
                today = datetime.now(MOSCOW).date()
                if not due:
                    raise AccountError("У этого задания нет срока — продлевать нечего.")
                if source:
                    raise AccountError("Это задание уже продлено.")
                if date.fromisoformat(due) < today:
                    raise AccountError("Продление можно купить только до дедлайна.")
                new_due = (date.fromisoformat(due) + timedelta(days=EXTENSION_DAYS)).isoformat()
                _spend(conn, uid, price, f"{title} «{hw['title']}»")
                conn.execute("INSERT INTO extensions VALUES (?, ?, ?, 'gift', ?)", (hw["id"], uid, new_due, now_iso()))
                conn.execute("INSERT INTO purchases (user_id, item, title, price, hw_id, created) "
                             "VALUES (?, ?, ?, ?, ?, ?)", (uid, code, f"{title} «{hw['title']}»", price, hw["id"], now_iso()))
                nice = ".".join(reversed(new_due.split("-")))
                message, for_teacher = f"Готово! Новый срок для «{hw['title']}» — до {nice} включительно.", None

            elif code == "course":
                title, price = GIFTS[code]
                _spend(conn, uid, price, title)
                conn.execute("INSERT INTO purchases (user_id, item, title, price, created) VALUES (?, ?, ?, ?, ?)",
                             (uid, code, title, price, now_iso()))
                message = "Готово! Учитель получил сообщение и пришлёт материалы курса в «Чат с преподавателем»."
                for_teacher = f"🎁 Я купил(а) за баллы: {title}. Пришлите, пожалуйста, материалы."

            elif code == "bonus":
                bonus = conn.execute("SELECT * FROM bonuses WHERE id = ? AND cls = ?",
                                     (int(data.get("bonus_id") or 0), user_row["cls"])).fetchone()
                if bonus is None:
                    raise AccountError("Такого бонуса нет.")
                _spend(conn, uid, bonus["price"], bonus["title"])
                conn.execute("INSERT INTO purchases (user_id, item, title, price, bonus_id, created) "
                             "VALUES (?, ?, ?, ?, ?, ?)", (uid, code, bonus["title"], bonus["price"], bonus["id"], now_iso()))
                message = "Готово! Учитель получил сообщение о покупке."
                for_teacher = f"🎁 Я купил(а) за баллы бонус «{bonus['title']}» ({bonus['price']} баллов)."
            else:
                raise AccountError("Неизвестный бонус.")
            conn.execute("COMMIT")
        except Exception:
            conn.execute("ROLLBACK")
            raise
    return message, for_teacher


# ---------- Смайлик и фото ----------

def _owns(conn, uid, code):
    return conn.execute("SELECT 1 FROM purchases WHERE user_id = ? AND item = ?", (uid, code)).fetchone() is not None


def set_emoji(user_row, emoji):
    if emoji not in EMOJIS:
        raise AccountError("Выберите смайлик из списка.")
    with connect() as conn:
        if not _owns(conn, user_row["id"], "smile"):
            raise AccountError("Сначала купите смайлик в «Подарочках».")
        conn.execute("UPDATE users SET emoji = ? WHERE id = ?", (emoji, user_row["id"]))


def set_photo(user_row, file_bytes):
    """Сохраняет фото профиля: уменьшает до 256×256 и пересохраняет в JPEG.
    Пересохранение удаляет из файла скрытые данные (например, где сделано фото)."""
    from PIL import Image, UnidentifiedImageError
    with connect() as conn:
        if not _owns(conn, user_row["id"], "photo"):
            raise AccountError("Сначала купите фото профиля в «Подарочках».")
    if len(file_bytes) > PHOTO_MAX_BYTES:
        raise AccountError("Фото слишком большое: не больше 3 МБ.")
    try:
        img = Image.open(io.BytesIO(file_bytes))
        img.verify()
        img = Image.open(io.BytesIO(file_bytes))
        if img.width * img.height > 40_000_000:
            raise AccountError("Слишком большое изображение.")
        img = img.convert("RGB")
    except (UnidentifiedImageError, OSError, ValueError, Image.DecompressionBombError):
        raise AccountError("Это не похоже на фото. Подойдут JPEG или PNG.")
    side = min(img.size)  # квадрат из середины
    left, top = (img.width - side) // 2, (img.height - side) // 2
    img = img.crop((left, top, left + side, top + side)).resize((PHOTO_SIZE, PHOTO_SIZE))
    os.makedirs(PHOTO_DIR, exist_ok=True)
    name = f"{user_row['id']}-{secrets.token_hex(8)}.jpg"
    img.save(os.path.join(PHOTO_DIR, name), "JPEG", quality=85)
    with connect() as conn:
        old = conn.execute("SELECT photo FROM users WHERE id = ?", (user_row["id"],)).fetchone()["photo"]
        conn.execute("UPDATE users SET photo = ? WHERE id = ?", (name, user_row["id"]))
    if old:
        try:
            os.remove(os.path.join(PHOTO_DIR, old))
        except OSError:
            pass


def photo_path(user_id):
    user = accounts.get_user(user_id)
    if user is None or not user["photo"]:
        return None
    return os.path.join(PHOTO_DIR, user["photo"])


# ---------- История баллов ----------

def history(user_id, limit=100):
    with connect() as conn:
        rows = conn.execute("SELECT delta, reason, created FROM points_log WHERE user_id = ? ORDER BY id DESC LIMIT ?",
                            (user_id, limit)).fetchall()
    return [dict(r) for r in rows]


# ---------- Учитель ----------

def adjust_points(teacher_row, student_id, delta, reason):
    """Учитель вручную меняет баллы ученику (например, исправляет ошибку проверки)."""
    if not accounts.teaches_student(teacher_row["id"], student_id):
        raise AccountError("Этот ученик не из ваших классов.")
    if not isinstance(delta, int) or delta == 0 or abs(delta) > 1000:
        raise AccountError("Укажите число от −1000 до 1000, не ноль.")
    reason = (reason or "").strip()[:200]
    if not reason:
        raise AccountError("Укажите причину — ученик увидит её в истории баллов.")
    teacher = accounts.full_name(teacher_row)
    with connect() as conn:
        _transaction(conn)
        try:
            pts = conn.execute("SELECT pts FROM users WHERE id = ?", (student_id,)).fetchone()["pts"]
            if pts + delta < 0:
                raise AccountError(f"У ученика {pts} баллов: столько списать нельзя.")
            conn.execute("UPDATE users SET pts = pts + ? WHERE id = ?", (delta, student_id))
            _log(conn, student_id, delta, f"Учитель {teacher}: {reason}")
            conn.execute("COMMIT")
        except Exception:
            conn.execute("ROLLBACK")
            raise


def teacher_extend(teacher_row, hw_id, student_id, new_due):
    """Учитель продлевает срок ДЗ отдельному ученику (исключение, например по справке)."""
    cls = accounts.homework_class(hw_id)
    if cls is None or not accounts.teaches(teacher_row["id"], cls):
        raise AccountError("Задание не найдено среди ваших классов.")
    student = accounts.get_user(student_id)
    if student is None or student["role"] != STUDENT or student["cls"] != cls:
        raise AccountError("Ученик не из этого класса.")
    try:
        date.fromisoformat(new_due)
    except (TypeError, ValueError):
        raise AccountError("Укажите новую дату.")
    with connect() as conn:
        conn.execute("INSERT OR REPLACE INTO extensions VALUES (?, ?, ?, 'teacher', ?)",
                     (hw_id, student_id, new_due, now_iso()))


def extensions_for_class(cls):
    with connect() as conn:
        rows = conn.execute(
            "SELECT e.hw_id, e.user_id, e.due, e.source FROM extensions e JOIN homework h ON h.id = e.hw_id "
            "WHERE h.cls = ?", (cls,)).fetchall()
    return [dict(r) for r in rows]


def add_bonus(teacher_row, cls, title, price):
    if not accounts.teaches(teacher_row["id"], cls):
        raise AccountError("Этот класс не закреплён за вами.")
    title = (title or "").strip()[:100]
    if not title:
        raise AccountError("Напишите название бонуса.")
    if not isinstance(price, int) or not 1 <= price <= 1000:
        raise AccountError("Цена — от 1 до 1000 баллов.")
    with connect() as conn:
        conn.execute("INSERT INTO bonuses (cls, title, price, created_by, created) VALUES (?, ?, ?, ?, ?)",
                     (accounts.normalize_class(cls), title, price, teacher_row["id"], now_iso()))


def delete_bonus(teacher_row, bonus_id):
    with connect() as conn:
        b = conn.execute("SELECT cls FROM bonuses WHERE id = ?", (bonus_id,)).fetchone()
        if b is None or not accounts.teaches(teacher_row["id"], b["cls"]):
            raise AccountError("Бонус не найден.")
        conn.execute("DELETE FROM bonuses WHERE id = ?", (bonus_id,))


def class_bonuses(cls):
    with connect() as conn:
        return [dict(r) for r in conn.execute("SELECT id, title, price FROM bonuses WHERE cls = ? ORDER BY price", (cls,))]


def class_purchases(cls, limit=100):
    """Что купили ученики класса — учитель видит, что нужно выдать."""
    with connect() as conn:
        rows = conn.execute(
            "SELECT p.title, p.price, p.created, u.surname, u.name FROM purchases p JOIN users u ON u.id = p.user_id "
            "WHERE u.cls = ? ORDER BY p.id DESC LIMIT ?", (cls, limit)).fetchall()
    return [dict(r) for r in rows]
