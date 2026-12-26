"""«Работа над ошибками», «Мотивация» и «Избранное» — по настоящим ответам ученика.

Каждая попытка ответа (ошибки завершённых ДЗ и любая в «Практике») записывается в таблицу attempts.
Отсюда считаются: какие задания ещё не исправлены, серия дней подряд, цель недели.
"""

import json
from datetime import date, datetime, timedelta

import bank
import tries
from accounts import MOSCOW
from clock import now_iso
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
    """Задания, где последний ответ — неверный. Решаются прямо здесь, по тем же правилам, что и «Практика».
    Задания ДЗ попадают сюда только после «Завершить»: раньше ученик не должен знать, где ошибся."""
    uid = user_row["id"]
    items = []
    with connect() as conn:
        done = {r["hw_id"] for r in conn.execute("SELECT hw_id FROM hw_finished WHERE user_id = ?", (uid,))}
        solved = {(r["hw_id"], r["idx"]) for r in conn.execute("SELECT hw_id, idx FROM solved WHERE user_id = ?", (uid,))}
        for (hw_id, idx), (wrong, ok, last) in reversed(tries.counts(conn, uid, "hw").items()):
            if ok or hw_id not in done or (hw_id, idx) in solved:
                continue
            hw = conn.execute("SELECT title, tasks FROM homework WHERE id = ? AND cls = ?", (hw_id, user_row["cls"])).fetchone()
            tasks = json.loads(hw["tasks"]) if hw else []
            if idx < len(tasks):
                t = tasks[idx]
                items.append({"kind": "hw", "hw_id": hw_id, "idx": idx, "title": f"ДЗ «{hw['title']}», задание {idx + 1}", "q": t["q"],
                              "img": t.get("img"), "last_answer": last, **tries.view(t, wrong, False)})
        for (_, idx), (wrong, ok, last) in reversed(tries.counts(conn, uid, "practice").items()):
            t = bank.task(idx)
            if t and not ok:
                items.append({"kind": "practice", "hw_id": 0, "idx": idx, "title": f"Практика: {t['tag']}", "q": t["q"],
                              "last_answer": last, **tries.view(t, wrong, False)})
    return items


def practice_states(user_id):
    """{номер задания в банке: что ученик по нему видит} — чтобы после перезагрузки страницы ничего не терялось."""
    with connect() as conn:
        counted = tries.counts(conn, user_id, "practice")
    return {idx: tries.view(bank.task(idx), wrong, ok) for (_, idx), (wrong, ok, _) in counted.items() if bank.task(idx)}


def practice(user_id, idx, answer):
    """Ответ в «Практике»: записывает попытку и говорит, верно ли и что теперь показать."""
    ok = bank.check_practice(idx, answer)
    if ok is None:
        return None
    log_attempt(user_id, "practice", idx, answer, ok)
    return {"correct": ok, **practice_states(user_id)[idx]}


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
        if kind == "hw" and not conn.execute(
                "SELECT 1 FROM homework WHERE id = ? AND cls = ? AND (student_id IS NULL OR student_id = ?)",
                (hw_id, user_row["cls"], user_row["id"])).fetchone():
            raise ValueError
        if kind == "practice" and not 0 <= idx < len(bank.BANK):
            raise ValueError
        if on:
            conn.execute("INSERT OR IGNORE INTO favorites VALUES (?, ?, ?, ?, ?)",
                         (user_row["id"], kind, hw_id, idx, now_iso()))
        else:
            conn.execute("DELETE FROM favorites WHERE user_id = ? AND kind = ? AND hw_id = ? AND idx = ?",
                         (user_row["id"], kind, hw_id, idx))


def favorites(user_row):
    """Избранное. Решается прямо здесь, как в «Практике». Исключения — задания незавершённого ДЗ
    (их решают в самом ДЗ, без подсказок) и развёрнутые ответы: у них нет ключа "mistakes"."""
    import handin
    uid = user_row["id"]
    with connect() as conn:
        rows = conn.execute("SELECT * FROM favorites WHERE user_id = ? ORDER BY created DESC", (uid,)).fetchall()
        practice_ = tries.counts(conn, uid, "practice")
        hw_ = tries.counts(conn, uid, "hw")
        done = {r["hw_id"] for r in conn.execute("SELECT hw_id FROM hw_finished WHERE user_id = ?", (uid,))}
        solved = {(r["hw_id"], r["idx"]) for r in conn.execute("SELECT hw_id, idx FROM solved WHERE user_id = ?", (uid,))}
        result = []
        for r in rows:
            idx, hw_id = r["idx"], r["hw_id"]
            if r["kind"] == "practice":
                t = bank.task(idx)
                if t:
                    wrong, ok, last = practice_.get((0, idx), (0, False, ""))
                    result.append({"kind": "practice", "idx": idx, "hw_id": 0, "title": f"Практика: {t['tag']}", "q": t["q"],
                                   "last_answer": last, **tries.view(t, wrong, ok)})
                continue
            hw = conn.execute("SELECT title, tasks FROM homework WHERE id = ?", (hw_id,)).fetchone()
            tasks = json.loads(hw["tasks"]) if hw else []
            if 0 <= idx < len(tasks):
                t = tasks[idx]
                item = {"kind": "hw", "idx": idx, "hw_id": hw_id, "title": f"ДЗ «{hw['title']}»", "q": t["q"], "img": t.get("img")}
                if hw_id in done and t.get("type") != "text":
                    item.update(handin.open_state(conn, uid, hw_id, idx, t, hw_, solved))
                result.append(item)
    return result
