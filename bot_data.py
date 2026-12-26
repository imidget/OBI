"""Ответы бота по настоящим данным ученика: баллы, место в рейтинге, домашние задания.

Работает, только если ученик вошёл в аккаунт. Данные берутся из базы платформы
и в нейросеть не отправляются: ответ собирается здесь, по шаблону.
"""

import re
from datetime import datetime

import accounts
from accounts import MOSCOW, STUDENT

# Слова жалобы: «баллы не начислились» — это не вопрос «сколько у меня баллов»
COMPLAINT = re.compile(r"не начисл|не приш|не засчит|пропал|исчез|куда дел|отнял|списал|неправильн|ошиб")

POINTS = re.compile(
    r"сколько (у меня|мне) (сейчас |всего )?балл|сколько (сейчас |всего )?баллов( у меня| я|\s*\??\s*$)|"
    r"сколько (у меня|мне) (сейчас |всего )?бонус|сколько (сейчас |всего )?бонусов( у меня| я|\s*\??\s*$)|мои бонусы|"
    r"мой баланс|мои баллы|"
    r"мо[её]м? балл|сколько я (набрал|заработал|накопил)|баланс балл"
)
PLACE = re.compile(r"как(ое|ом) (у меня )?мест|мо[её] место|я на како|место в рейтинг|мое место")
HOMEWORK = re.compile(
    r"(какие|какое|что|сколько) (у меня )?(дз|домашк|домашн|задани)|мои (дз|домашк|задани|дедлайн)|"
    r"(какие|когда) (у меня )?(дедлайн|срок)|что (мне )?(задали|сдавать|нужно сдать|надо сдать)|когда сдавать"
)


def _norm(text):
    return text.lower().replace("ё", "е")


def detect(text):
    """Какой личный вопрос задан: points / place / homework / None."""
    t = _norm(text)
    if COMPLAINT.search(t):
        return None  # жалоба — пусть разбирается обычная логика (передача учителю/поддержке)
    if HOMEWORK.search(t):
        return "homework"
    if PLACE.search(t):
        return "place"
    if POINTS.search(t):
        return "points"
    return None


def _place(user):
    ranking = accounts.rating(user["cls"])
    place = next((i + 1 for i, r in enumerate(ranking) if r["id"] == user["id"]), None)
    return place, len(ranking)


def _fmt(due):
    return ".".join(reversed(due.split("-"))) if due else ""


def answer(text, user):
    """Ответ по данным аккаунта или None, если вопрос не про личные данные."""
    if user is None or user["role"] != STUDENT:
        return None
    kind = detect(text)
    if kind is None:
        return None
    user = accounts.get_user(user["id"])  # свежие баллы

    if kind in ("points", "place"):
        place, total = _place(user)
        text = f"У тебя {user['pts']} баллов, это {place} место из {total} в классе {user['cls']}."
        if kind == "points":
            text += f" Бонусов для «Подарочков»: {user['bonus']}."
            text += " Все начисления и покупки — в «Профиле» → «История баллов»."
        return text

    # Домашние задания: только нерешённые, по сроку
    today = datetime.now(MOSCOW).date().isoformat()
    items = accounts.list_homework(user["cls"], with_answers=False, user_id=user["id"])
    open_hw = []
    for h in items:
        left = h["returned"] if h["finished"] else h["left"]
        if left or not h["finished"]:
            open_hw.append((h["due"] or "9999-12-31", h, left))
    if not items:
        return "Для твоего класса пока нет домашних заданий."
    if not open_hw:
        return "Все домашние задания завершены — молодец! Новые появятся в разделе «Домашнее задание»."
    open_hw.sort(key=lambda x: x[0])
    lines = []
    for due, h, left in open_hw[:8]:
        when = "без срока" if due == "9999-12-31" else ("срок прошёл " + _fmt(due) if due < today else "до " + _fmt(due))
        extra = " (продлено)" if h.get("extended") else ""
        tasks = "" if not h["tasks"] else f", учитель вернул на доработку: {left}" if h["finished"] \
            else f", осталось заданий: {left}" if left else ", все ответы готовы — нажми «Завершить»"
        lines.append(f"• «{h['title']}» — {when}{extra}{tasks}")
    more = f"\n…и ещё {len(open_hw) - 8}." if len(open_hw) > 8 else ""
    return "Твои домашние задания:\n" + "\n".join(lines) + more + "\nРешать — в разделе «Домашнее задание»."
