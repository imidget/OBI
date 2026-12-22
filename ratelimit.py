"""Лимиты запросов: защита от спама в чат и от подбора пароля сотрудника.

Считаем запросы за последние WINDOW секунд по ключу, например
«chat-session:abc123» или «login-ip:1.2.3.4». Данные хранятся в базе SQLite.
"""

import time

from db import connect


def hit(key, limit, window):
    """Отмечает запрос. Возвращает 0, если он разрешён, иначе — через сколько секунд можно снова."""
    now = time.time()
    with connect() as conn:
        conn.execute("DELETE FROM hits WHERE key = ? AND at < ?", (key, now - window))
        rows = conn.execute("SELECT at FROM hits WHERE key = ? ORDER BY at", (key,)).fetchall()
        if len(rows) >= limit:
            oldest = rows[-limit]["at"]  # когда «освободится» место в окне
            return max(1, int(oldest + window - now) + 1)
        conn.execute("INSERT INTO hits VALUES (?, ?)", (key, now))
        return 0


def count(key, window):
    """Сколько запросов с этим ключом было за последние window секунд."""
    with connect() as conn:
        row = conn.execute("SELECT COUNT(*) FROM hits WHERE key = ? AND at >= ?",
                           (key, time.time() - window)).fetchone()
    return row[0]


def record(key):
    """Отмечает событие без проверки лимита (например, неудачную попытку входа)."""
    with connect() as conn:
        conn.execute("INSERT INTO hits VALUES (?, ?)", (key, time.time()))


def reset(key):
    """Обнуляет счётчик (например, после успешного входа)."""
    with connect() as conn:
        conn.execute("DELETE FROM hits WHERE key = ?", (key,))


def cleanup(older_than=24 * 3600):
    """Удаляет старые записи, чтобы таблица не росла бесконечно."""
    with connect() as conn:
        conn.execute("DELETE FROM hits WHERE at < ?", (time.time() - older_than,))
