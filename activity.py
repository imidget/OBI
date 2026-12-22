"""«Работа над ошибками», «Мотивация» и «Избранное» — по настоящим ответам ученика.

Каждая попытка ответа (неверная в ДЗ и любая в «Практике») записывается в таблицу attempts.
Отсюда считаются: какие задания ещё не исправлены, серия дней подряд, цель недели.
"""

import json
from datetime import date, datetime, timedelta

import bank
from accounts import MOSCOW
from db import connect

WEEK_GOAL = 10  # цель недели: верно решённых заданий (ДЗ + практика)

THOUGHTS = [
    "Небольшой шаг каждый день важнее рывка раз в месяц.",
    "Ошибка — это подсказка, где расти.",
    "Сначала разберись, потом запоминай.",
    "Лучше одна задача, решённая самостоятельно, чем пять списанных.",
    "Сложно — значит, ты учишься.",
    "Повторение через день помнится лучше, чем зубрёжка за вечер.",
    "Спроси учителя: вопрос — это не слабость.",
]


def today():
    return datetime.now(MOSCOW).date()


def log_attempt(user_id, kind, idx, answer, correct, hw_id=None):
    with connect() as conn:
        conn.execute("INSERT INTO attempts (user_id, kind, hw_id, idx, answer, correct, at) VALUES (?, ?, ?, ?, ?, ?, ?)",
                     (user_id, kind, hw_id, idx, str(answer or "")[:100], int(bool(correct)),
                      datetime.now(MOSCOW).isoformat(timespec="seconds")))


# ---------- Работа над ошибками ----------

def review(user_row):
    """Задания, где ученик ошибся и пока не ответил верно."""
    with connect() as conn:
        hw_rows = conn.execute(
            "SELECT a.hw_id, a.idx, MAX(a.id) AS last_id, COUNT(*) AS tries FROM attempts a "
            "JOIN homework h ON h.id = a.hw_id AND h.cls = ? "
            "WHERE a.user_id = ? AND a.kind = 'hw' AND a.correct = 0 "
            "AND NOT EXISTS (SELECT 1 FROM solved s WHERE s.user_id = a.user_id AND s.hw_id = a.hw_id AND s.idx = a.idx) "
            "GROUP BY a.hw_id, a.idx ORDER BY last_id DESC", (user_row["cls"], user_row["id"])).fetchall()
        hw_items = []
        for r in hw_rows:
            hw = conn.execute("SELECT title, tasks FROM homework WHERE id = ?", (r["hw_id"],)).fetchone()
            tasks = json.loads(hw["tasks"])
            if r["idx"] >= len(tasks):
                continue
            last = conn.execute("SELECT answer FROM attempts WHERE id = ?", (r["last_id"],)).fetchone()
            hw_items.append({"kind": "hw", "hw_id": r["hw_id"], "idx": r["idx"], "title": hw["title"],
                             "q": tasks[r["idx"]]["q"], "last_answer": last["answer"], "tries": r["tries"]})
        # В практике: последняя попытка по заданию — неверная
        pr_rows = conn.execute(
            "SELECT idx, answer, MAX(id) AS last_id FROM attempts WHERE user_id = ? AND kind = 'practice' GROUP BY idx",
            (user_row["id"],)).fetchall()
        practice = []
        for r in pr_rows:
            last = conn.execute("SELECT answer, correct FROM attempts WHERE id = ?", (r["last_id"],)).fetchone()
            if not last["correct"] and 0 <= r["idx"] < len(bank.BANK):
                tag, q, _, _ = bank.BANK[r["idx"]]
                practice.append({"kind": "practice", "idx": r["idx"], "title": f"Практика: {tag}", "q": q,
                                 "last_answer": last["answer"]})
    return hw_items + practice


def class_mistakes(cls):
    """Для учителя: на каких заданиях ДЗ класс ошибается чаще всего."""
    with connect() as conn:
        rows = conn.execute(
            "SELECT a.hw_id, a.idx, COUNT(*) AS wrong, COUNT(DISTINCT a.user_id) AS students "
            "FROM attempts a JOIN homework h ON h.id = a.hw_id JOIN users u ON u.id = a.user_id "
            "WHERE h.cls = ? AND u.cls = ? AND a.kind = 'hw' AND a.correct = 0 "
            "GROUP BY a.hw_id, a.idx ORDER BY students DESC, wrong DESC LIMIT 20", (cls, cls)).fetchall()
        result = []
        for r in rows:
            hw = conn.execute("SELECT title, tasks FROM homework WHERE id = ?", (r["hw_id"],)).fetchone()
            tasks = json.loads(hw["tasks"])
            if r["idx"] < len(tasks):
                result.append({"title": hw["title"], "idx": r["idx"], "q": tasks[r["idx"]]["q"],
                               "a": tasks[r["idx"]]["a"], "wrong": r["wrong"], "students": r["students"]})
    return result


# ---------- Мотивация ----------

def _correct_days(conn, user_id):
    """Дни (по Москве), когда ученик верно решил хотя бы одно задание."""
    days = set()
    for r in conn.execute("SELECT at FROM solved WHERE user_id = ?", (user_id,)):
        days.add(r["at"][:10])
    for r in conn.execute("SELECT at FROM attempts WHERE user_id = ? AND kind = 'practice' AND correct = 1", (user_id,)):
        days.add(r["at"][:10])
    return days


def motivation(user_row):
    uid = user_row["id"]
    t = today()
    week_start = t - timedelta(days=t.weekday())  # понедельник
    with connect() as conn:
        days = _correct_days(conn, uid)
        week_hw = conn.execute("SELECT COUNT(*) FROM solved WHERE user_id = ? AND at >= ?",
                               (uid, week_start.isoformat())).fetchone()[0]
        week_pr = conn.execute(
            "SELECT COUNT(DISTINCT idx || '-' || substr(at, 1, 10)) FROM attempts "
            "WHERE user_id = ? AND kind = 'practice' AND correct = 1 AND at >= ?",
            (uid, week_start.isoformat())).fetchone()[0]
        total = conn.execute("SELECT COUNT(*) FROM solved WHERE user_id = ?", (uid,)).fetchone()[0]
    # Серия: сколько дней подряд до сегодня (или до вчера, если сегодня ещё не занимался)
    streak, d = 0, t if t.isoformat() in days else t - timedelta(days=1)
    while d.isoformat() in days:
        streak += 1
        d -= timedelta(days=1)
    week_done = week_hw + week_pr
    return {
        "streak": streak, "today_done": t.isoformat() in days,
        "week_done": week_done, "week_goal": WEEK_GOAL,
        "total_hw": total,
        "thought": THOUGHTS[t.toordinal() % len(THOUGHTS)],
    }


# ---------- Избранное ----------

def set_favorite(user_row, kind, idx, hw_id, on):
    if kind not in ("hw", "practice"):
        raise ValueError
    hw_id = int(hw_id or 0) if kind == "hw" else 0
    with connect() as conn:
        if kind == "hw" and not conn.execute("SELECT 1 FROM homework WHERE id = ? AND cls = ?",
                                             (hw_id, user_row["cls"])).fetchone():
            raise ValueError
        if kind == "practice" and not 0 <= idx < len(bank.BANK):
            raise ValueError
        if on:
            conn.execute("INSERT OR IGNORE INTO favorites VALUES (?, ?, ?, ?, ?)",
                         (user_row["id"], kind, hw_id, idx, datetime.now().isoformat(timespec="seconds")))
        else:
            conn.execute("DELETE FROM favorites WHERE user_id = ? AND kind = ? AND hw_id = ? AND idx = ?",
                         (user_row["id"], kind, hw_id, idx))


def favorites(user_row):
    with connect() as conn:
        rows = conn.execute("SELECT * FROM favorites WHERE user_id = ? ORDER BY created DESC", (user_row["id"],)).fetchall()
        result = []
        for r in rows:
            if r["kind"] == "practice":
                if 0 <= r["idx"] < len(bank.BANK):
                    tag, q, _, _ = bank.BANK[r["idx"]]
                    result.append({"kind": "practice", "idx": r["idx"], "hw_id": 0, "title": f"Практика: {tag}", "q": q})
            else:
                hw = conn.execute("SELECT title, tasks FROM homework WHERE id = ?", (r["hw_id"],)).fetchone()
                if hw:
                    tasks = json.loads(hw["tasks"])
                    if r["idx"] < len(tasks):
                        result.append({"kind": "hw", "idx": r["idx"], "hw_id": r["hw_id"],
                                       "title": f"ДЗ «{hw['title']}»", "q": tasks[r["idx"]]["q"]})
    return result
