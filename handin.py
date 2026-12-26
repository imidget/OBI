"""Сдача домашнего задания: ответы сохраняются, проверяются все сразу по кнопке «Завершить».

Пока ученик не завершил ДЗ, сервер не говорит, верен ли ответ, и не даёт подсказок.
«Завершить» можно, когда на все задания есть ответ. Тогда:
- числовые ответы проверяются, за верные начисляются баллы и столько же бонусов (по времени завершения);
- ошибки попадают в «Работу над ошибками»;
- развёрнутые ответы уходят учителю. Когда он проверит все, ученику приходит уведомление с окончательными баллами.
После завершения баллы за числовые задания не меняются: дорешать ошибки можно в «Работе над ошибками» — для тренировки.
"""

import json
from datetime import datetime

import accounts
import activity
import answers
import tries
import wallet
from accounts import AccountError
from clock import MOSCOW, now_iso
from db import connect


def _hw(conn, user_row, hw_id):
    hw = conn.execute("SELECT * FROM homework WHERE id = ?", (hw_id,)).fetchone()
    if hw is None or hw["cls"] != user_row["cls"] or hw["student_id"] not in (None, user_row["id"]):
        raise AccountError("Задание не найдено.")
    return hw, json.loads(hw["tasks"])


def _task(tasks, idx):
    if not 0 <= idx < len(tasks):
        raise AccountError("Задание не найдено.")
    return tasks[idx]


def finished_at(conn, hw_id, user_id):
    """Когда ученик нажал «Завершить» (None — ещё нет)."""
    row = conn.execute("SELECT at FROM hw_finished WHERE user_id = ? AND hw_id = ?", (user_id, hw_id)).fetchone()
    return row["at"] if row else None


def _answered(conn, hw_id, user_id):
    """Номера заданий, на которые уже есть ответ."""
    done = {r["idx"] for r in conn.execute("SELECT idx FROM solved WHERE user_id = ? AND hw_id = ?", (user_id, hw_id))}
    done |= {r["idx"] for r in conn.execute("SELECT idx FROM hw_answers WHERE user_id = ? AND hw_id = ?", (user_id, hw_id))}
    done |= {r["idx"] for r in conn.execute(
        "SELECT idx FROM submissions WHERE user_id = ? AND hw_id = ? AND status != 'returned'", (user_id, hw_id))}
    return done


def progress(conn, hw_id, user_id, total):
    """Для списков и напоминаний: завершил ли, на сколько заданий ответил, что вернул и что ещё проверяет учитель."""
    at = finished_at(conn, hw_id, user_id)
    subs = [r["status"] for r in conn.execute("SELECT status FROM submissions WHERE user_id = ? AND hw_id = ?", (user_id, hw_id))]
    answered = total if at else len(_answered(conn, hw_id, user_id) & set(range(total)))
    return {"finished": bool(at), "finished_at": at, "answered": answered, "left": total - answered,
            "pending": subs.count("pending"), "returned": subs.count("returned")}


def reminder(conn, hw, user_id):
    """Что осталось сделать — для напоминаний о сроке. None — ДЗ уже завершено."""
    total = len(json.loads(hw["tasks"]))
    p = progress(conn, hw["id"], user_id, total)
    if p["finished"]:
        return None if not p["returned"] else f"Учитель вернул на доработку ответов: {p['returned']}."
    if not total:
        return ""
    return f"Осталось заданий: {p['left']}." if p["left"] else "Все ответы готовы — нажмите «Завершить»."


def save(user_row, hw_id, idx, answer, photos=None):
    """Сохраняет ответ ученика до завершения. Пустой ответ — убирает сохранённый. Верно ли — не говорит."""
    import images
    with connect() as conn:
        hw, tasks = _hw(conn, user_row, hw_id)
        task = _task(tasks, idx)
        uid = user_row["id"]
        text = task.get("type") == "text"
        if text:
            answer = accounts.fit(answer, 10000, "Ответ")
            photos = images.check_answer_photos(user_row, photos if isinstance(photos, list) else [])
        else:
            answer, photos = accounts.fit(answer, 100, "Ответ"), []
        conn.execute("BEGIN IMMEDIATE")  # «Завершить» и сохранение не должны перемешаться
        try:
            if finished_at(conn, hw_id, uid):
                raise AccountError("Домашнее задание уже завершено — ответы изменить нельзя.")
            busy = conn.execute("SELECT 1 FROM solved WHERE user_id = ? AND hw_id = ? AND idx = ?", (uid, hw_id, idx)).fetchone() \
                or conn.execute("SELECT 1 FROM submissions WHERE user_id = ? AND hw_id = ? AND idx = ? AND status != 'returned'",
                                (uid, hw_id, idx)).fetchone()
            if busy:
                raise AccountError("Это задание уже сдано.")
            if answer or photos:
                conn.execute("INSERT OR REPLACE INTO hw_answers (user_id, hw_id, idx, answer, photos, at) VALUES (?, ?, ?, ?, ?, ?)",
                             (uid, hw_id, idx, answer, json.dumps(photos), now_iso()))
            else:
                conn.execute("DELETE FROM hw_answers WHERE user_id = ? AND hw_id = ? AND idx = ?", (uid, hw_id, idx))
            left = len(tasks) - len(_answered(conn, hw_id, uid) & set(range(len(tasks))))
            conn.execute("COMMIT")
        except Exception:
            conn.execute("ROLLBACK")
            raise
    return {"left": left, "total": len(tasks)}


def finish(user_row, hw_id):
    """«Завершить»: проверяет всё сразу. Возвращает результат и число ответов, ушедших учителю."""
    uid = user_row["id"]
    with connect() as conn:
        hw, tasks = _hw(conn, user_row, hw_id)
        if not tasks:
            raise AccountError("В этом задании нет задач — завершать нечего.")
        conn.execute("BEGIN IMMEDIATE")  # двойное нажатие не начислит баллы дважды
        try:
            if finished_at(conn, hw_id, uid):
                raise AccountError("Домашнее задание уже завершено.")
            missing = [str(i + 1) for i in range(len(tasks)) if i not in _answered(conn, hw_id, uid)]
            if missing:
                raise AccountError("Сначала ответьте на все задания. Нет ответа: № " + ", ".join(missing) + ".")
            now = now_iso()
            due = accounts.personal_due(conn, hw, uid)[0]
            solved = {r["idx"] for r in conn.execute("SELECT idx FROM solved WHERE user_id = ? AND hw_id = ?", (uid, hw_id))}
            awarded = right = sent = 0
            for r in conn.execute("SELECT * FROM hw_answers WHERE user_id = ? AND hw_id = ? ORDER BY idx", (uid, hw_id)).fetchall():
                i = r["idx"]
                if i in solved or i >= len(tasks):
                    continue
                if tasks[i].get("type") == "text":
                    conn.execute("INSERT OR REPLACE INTO submissions (user_id, hw_id, idx, answer, status, comment, submitted_at, photos) "
                                 "VALUES (?, ?, ?, ?, 'pending', NULL, ?, ?)", (uid, hw_id, i, r["answer"], datetime.now(MOSCOW).isoformat(timespec="seconds"), r["photos"]))
                    sent += 1
                elif answers.same(r["answer"], tasks[i]["a"]):
                    full = wallet.task_max(tasks[i])
                    each = accounts.points_for(full, due)
                    conn.execute("INSERT INTO solved (user_id, hw_id, idx, pts, at, max_pts) VALUES (?, ?, ?, ?, ?, ?)",
                                 (uid, hw_id, i, each, now, full))
                    right += 1
                    awarded += each
                else:
                    conn.execute("INSERT INTO attempts (user_id, kind, hw_id, idx, answer, correct, at) VALUES (?, 'hw', ?, ?, ?, 0, ?)",
                                 (uid, hw_id, i, r["answer"], now))
            if awarded:
                wallet.give(conn, uid, awarded, awarded, f"Домашнее задание «{hw['title']}», верных ответов: {right}")
            conn.execute("INSERT INTO hw_finished VALUES (?, ?, ?)", (uid, hw_id, now))
            result = _result(conn, hw_id, uid, tasks)
            conn.execute("COMMIT")
        except Exception:
            conn.execute("ROLLBACK")
            raise
    return {**result, "awarded": awarded, "sent": sent}


def solved_points(conn, hw_id, user_id):
    """{номер задания: (баллы, сколько оно стоило)} — для wallet.homework_score."""
    return {r["idx"]: (r["pts"], r["max_pts"]) for r in conn.execute(
        "SELECT idx, pts, max_pts FROM solved WHERE user_id = ? AND hw_id = ?", (user_id, hw_id))}


def _result(conn, hw_id, user_id, tasks):
    total, solved = len(tasks), solved_points(conn, hw_id, user_id)
    score, limit = wallet.homework_score(tasks, solved)
    p = progress(conn, hw_id, user_id, total)
    return {"done": min(len(solved), total), "total": total, "score": score, "max": limit, "pts": sum(p[0] for p in solved.values()),
            "pending": p["pending"], "returned": p["returned"]}


def final_result(student_id, hw_id):
    """Окончательный результат: ДЗ завершено и учитель проверил всё. Иначе None."""
    with connect() as conn:
        hw = conn.execute("SELECT * FROM homework WHERE id = ?", (hw_id,)).fetchone()
        if hw is None or not finished_at(conn, hw_id, student_id):
            return None
        r = _result(conn, hw_id, student_id, json.loads(hw["tasks"]))
    return None if r["pending"] or r["returned"] else {**r, "title": hw["title"]}


# ---------- После завершения: дорешать ошибки (как в «Практике», без баллов) ----------

def open_state(conn, user_id, hw_id, idx, task, counted, solved):
    """Состояние задачи завершённого ДЗ для «Работы над ошибками» и «Избранного»."""
    wrong, last_ok, last = counted.get((hw_id, idx), (0, False, ""))
    if (hw_id, idx) in solved:
        last_ok = True
    return {**tries.view(task, wrong, last_ok), "last_answer": last}


def retry(user_row, hw_id, idx, answer):
    with connect() as conn:
        hw, tasks = _hw(conn, user_row, hw_id)
        task = _task(tasks, idx)
        if not finished_at(conn, hw_id, user_row["id"]):
            raise AccountError("Сначала завершите домашнее задание — до этого ответы не проверяются.")
    if task.get("type") == "text":
        raise AccountError("Это задание с развёрнутым ответом — его проверяет учитель.")
    ok = answers.same(answer, task["a"])
    activity.log_attempt(user_row["id"], "hw", idx, answer, ok, hw_id)
    with connect() as conn:
        wrong, last_ok, _ = tries.counts(conn, user_row["id"], "hw")[(hw_id, idx)]
    return {"correct": ok, **tries.view(task, wrong, last_ok)}
