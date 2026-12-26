"""Два счёта ученика: баллы и бонусы.

Баллы (users.pts)     — рейтинг класса и оценка за урок. Не тратятся.
Бонусы (users.bonus)  — ими платят в «Подарочках».

Любое изменение проходит через give(): оба счёта и запись в истории меняются вместе,
поэтому баланс и история всегда сходятся. Вызывать внутри транзакции.

Обычная задача стоит TASK_POINTS баллов — и в ДЗ, и на уроке. Сколько стоит развёрнутый ответ, учитель
решает сам, когда создаёт ДЗ или урок, и сам ставит баллы при проверке. Максимум работы — сумма по заданиям.
За ДЗ и развёрнутые ответы бонусов столько же, сколько баллов. За задачу урока — по числу ошибок (lesson_award).
"""

from accounts import AccountError
from clock import now_iso

TASK_POINTS = 3       # столько стоит обычная задача
MAX_TEXT_POINTS = 100  # больше этого за один развёрнутый ответ назначить нельзя


def clean_text_points(value, n):
    """Сколько баллов учитель назначил за развёрнутый ответ. Не указал — как за обычную задачу."""
    if value in (None, ""):
        return TASK_POINTS
    try:
        points = int(str(value).strip())
    except ValueError:
        points = 0
    if not 1 <= points <= MAX_TEXT_POINTS:
        raise AccountError(f"Задание {n}: баллы за развёрнутый ответ — целое число от 1 до {MAX_TEXT_POINTS}.")
    return points


def given_points(value, limit):
    """Сколько баллов учитель поставил при проверке: целое от 0 до назначенного максимума."""
    if type(value) is not int or not 0 <= value <= limit:
        raise AccountError(f"Поставьте баллы — целое число от 0 до {limit}.")
    return value


def task_max(task):
    """Сколько баллов стоит задание ДЗ."""
    return int(task.get("pts") or TASK_POINTS) if task.get("type") == "text" else TASK_POINTS


def homework_score(tasks, solved):
    """(набрано, максимум) за ДЗ. solved: {номер: (баллы, max_pts)}. max_pts пусто — решено, когда за задание давали
    10 баллов: такое засчитываем полностью, чтобы старые оценки не изменились."""
    got = 0
    for i, t in enumerate(tasks):
        if i in solved:
            pts, limit = solved[i]
            got += task_max(t) if limit is None else pts
    return got, sum(task_max(t) for t in tasks)


def lesson_award(mistakes):
    """(баллы, бонусы) за верно решённую задачу урока."""
    if mistakes == 0:
        return 3, 3      # с первого раза
    if mistakes < 3:
        return 2, 2      # одна или две ошибки, подсказки ещё не было
    if mistakes == 3:
        return 1, 1      # сразу после подсказки
    return 1, 0          # дальше — только балл


def give(conn, user_id, pts, bonus, reason):
    """Начисляет (или списывает, если число отрицательное) баллы и бонусы и пишет в историю."""
    if not pts and not bonus:
        return
    cur = conn.execute("UPDATE users SET pts = pts + ?, bonus = bonus + ? WHERE id = ? AND pts + ? >= 0 AND bonus + ? >= 0",
                       (pts, bonus, user_id, pts, bonus))
    if cur.rowcount != 1:
        row = conn.execute("SELECT pts, bonus FROM users WHERE id = ?", (user_id,)).fetchone()
        raise AccountError(f"Столько списать нельзя: сейчас баллов — {row['pts']}, бонусов — {row['bonus']}.")
    conn.execute("INSERT INTO points_log (user_id, delta, bonus, reason, created) VALUES (?, ?, ?, ?, ?)",
                 (user_id, pts, bonus, reason, now_iso()))
