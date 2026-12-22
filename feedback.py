"""Оценки ответов (👍/👎) и вопросы, на которые бот не знал ответа.

Для каждого ответа бота сохраняем вопрос (уже без личных данных) и ответ —
иначе по оценке «не помогло» нельзя понять, что именно было не так.
Записи старше DIALOG_DAYS дней удаляются автоматически.
"""

import os
from datetime import datetime, timedelta

from db import connect

DIALOG_DAYS = int(os.getenv("DIALOG_DAYS", "30"))  # сколько дней храним диалоги
_saves = 0


def save_dialog(case_id, question, reply, category, action, gap):
    """Запоминает вопрос и ответ бота, чтобы их можно было оценить."""
    global _saves
    with connect() as conn:
        conn.execute(
            "INSERT OR REPLACE INTO dialogs (case_id, created, question, reply, category, action, gap) "
            "VALUES (?, ?, ?, ?, ?, ?, ?)",
            (case_id, datetime.now().isoformat(timespec="seconds"), question[:1000], reply[:3000],
             category, action, int(bool(gap))),
        )
    _saves += 1
    if _saves % 100 == 1:  # время от времени удаляем старые диалоги
        delete_old()


def delete_old():
    border = (datetime.now() - timedelta(days=DIALOG_DAYS)).isoformat(timespec="seconds")
    with connect() as conn:
        conn.execute("DELETE FROM dialogs WHERE created < ?", (border,))


def rate(case_id, rating):
    """Сохраняет оценку 1 или -1. Возвращает True, если такой ответ был."""
    if rating not in (1, -1):
        return False
    with connect() as conn:
        cur = conn.execute("UPDATE dialogs SET rating = ? WHERE case_id = ?", (rating, case_id))
        return cur.rowcount == 1


def quality_report(days=30):
    """Данные для страницы качества: сводка, ответы с 👎, частые вопросы без ответа."""
    border = (datetime.now() - timedelta(days=days)).isoformat(timespec="seconds")
    with connect() as conn:
        row = conn.execute(
            "SELECT COUNT(*) AS total, SUM(rating = 1) AS up, SUM(rating = -1) AS down, SUM(gap) AS gaps "
            "FROM dialogs WHERE created >= ?", (border,)).fetchone()
        disliked = [dict(r) for r in conn.execute(
            "SELECT case_id, created, question, reply FROM dialogs "
            "WHERE rating = -1 AND created >= ? ORDER BY created DESC LIMIT 100", (border,))]
        gap_rows = conn.execute(
            "SELECT question, created FROM dialogs WHERE gap = 1 AND created >= ?", (border,)).fetchall()
    # Одинаковые вопросы (без учёта регистра и знаков в конце) считаем вместе.
    # Группируем в Python: SQLite не умеет переводить русские буквы в нижний регистр.
    groups = {}
    for r in gap_rows:
        key = r["question"].lower().replace("ё", "е").strip(" ?!.,")
        g = groups.setdefault(key, {"question": r["question"], "times": 0, "last": r["created"]})
        g["times"] += 1
        g["last"] = max(g["last"], r["created"])
    gaps = sorted(groups.values(), key=lambda g: (g["times"], g["last"]), reverse=True)[:100]

    total, up, down = row["total"] or 0, row["up"] or 0, row["down"] or 0
    rated = up + down
    return {
        "days": days,
        "keep_days": DIALOG_DAYS,
        "total": total,
        "up": up,
        "down": down,
        "rated_share": round(100 * rated / total) if total else 0,
        "useful_share": round(100 * up / rated) if rated else None,
        "gaps_count": row["gaps"] or 0,
        "disliked": disliked,
        "gaps": gaps,
    }
