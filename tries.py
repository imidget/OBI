"""Когда ученик видит подсказку и решение — правила в одном месте.

«Практика», «Работа над ошибками», «Избранное»: ошибаться можно сколько угодно.
После 3 ошибок сервер отдаёт подсказку, после 5 — решение. До этого их нет даже в ответе сервера.
«Урок»: после 3 ошибок — подсказка, после 5 — совет обратиться к учителю (решение не показывается).
«Домашнее задание»: до кнопки «Завершить» — ни подсказок, ни ответов, ни «верно/неверно» (см. handin.py).

Ошибки считаются с последнего верного ответа: решил — счёт начинается заново.
"""

import answers

HINT_AFTER = 3
SOLUTION_AFTER = 5
GENERAL_HINT = "Перечитайте условие: что дано и что нужно найти? Вспомните правило по этой теме — оно есть в разделе «Теория»."


def hint_of(task):
    """Подсказка: та, что написал автор; если её нет — начало решения (когда оно не выдаёт ответ); иначе общий совет."""
    own = str(task.get("h") or "").strip()
    if own:
        return own
    s = str(task.get("s") or "").strip()
    first = s.split(".")[0].split(":")[0].strip()
    right = str(task.get("a") or "").strip()
    gives_away = any(answers.same(w.strip("()«»,;"), right) for w in first.split()) if right else False
    if len(first) >= 10 and len(first) < len(s) - 1 and first.count("(") == first.count(")") and not gives_away:
        return first + "."
    return GENERAL_HINT


def solution_of(task):
    """Расписанное решение; если автор его не написал — хотя бы правильный ответ."""
    s = str(task.get("s") or "").strip()
    return s or f"Правильный ответ: {task.get('a', '')}"


def view(task, mistakes, solved):
    """Что ученик видит у задачи сейчас."""
    result = {"mistakes": mistakes, "solved": solved}
    if mistakes >= HINT_AFTER:
        result["hint"] = hint_of(task)
    if solved or mistakes >= SOLUTION_AFTER:
        result["solution"] = solution_of(task)
    return result


def counts(conn, user_id, kind):
    """{(hw_id, idx): (ошибок после последнего верного ответа, верен ли последний ответ, последний ответ)}."""
    result = {}
    for r in conn.execute("SELECT COALESCE(hw_id, 0) AS hw_id, idx, answer, correct FROM attempts "
                          "WHERE user_id = ? AND kind = ? ORDER BY id", (user_id, kind)):
        key = (r["hw_id"], r["idx"])
        wrong = 0 if r["correct"] else result.get(key, (0, False, ""))[0] + 1
        result[key] = (wrong, bool(r["correct"]), r["answer"])
    return result
