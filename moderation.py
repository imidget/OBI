"""Учёт повторной брани в одной сессии чата.

Сессия — случайный номер, который виджет создаёт в браузере. Он не связан
с именем ученика и не содержит личных данных. Данные хранятся в базе SQLite
(db.py), поэтому пауза не сбрасывается при перезапуске сервера.

Правило: LIMIT сообщений с матом за WINDOW секунд → чат приостанавливается на MUTE секунд.
"""

import time

from db import connect

LIMIT = 3          # сколько сообщений с матом подряд допускается
WINDOW = 10 * 60   # за какой срок считаем, секунд (10 минут)
MUTE = 5 * 60      # на сколько приостанавливаем чат, секунд (5 минут)


def register_profanity(session_id):
    """Отмечает сообщение с матом. Возвращает, сколько таких было за последние 10 минут."""
    now = time.time()
    with connect() as conn:
        conn.execute("DELETE FROM strikes WHERE at < ?", (now - WINDOW,))  # старые не нужны
        conn.execute("INSERT INTO strikes VALUES (?, ?)", (session_id, now))
        row = conn.execute("SELECT COUNT(*) FROM strikes WHERE session_id = ?", (session_id,))
        return row.fetchone()[0]


def mute(session_id):
    """Приостанавливает чат для этой сессии и обнуляет счётчик."""
    with connect() as conn:
        conn.execute("INSERT OR REPLACE INTO mutes VALUES (?, ?)", (session_id, time.time() + MUTE))
        conn.execute("DELETE FROM strikes WHERE session_id = ?", (session_id,))


def unmute(session_id):
    """Снимает паузу досрочно (нужно для тестов и для сотрудника)."""
    with connect() as conn:
        conn.execute("DELETE FROM mutes WHERE session_id = ?", (session_id,))


def muted_seconds_left(session_id):
    """Сколько секунд ещё приостановлен чат (0 — не приостановлен)."""
    if not session_id:
        return 0
    with connect() as conn:
        row = conn.execute("SELECT muted_until FROM mutes WHERE session_id = ?", (session_id,)).fetchone()
    if not row:
        return 0
    return max(0, int(row["muted_until"] - time.time()))
