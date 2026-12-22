"""Проверка реакции бота на грубость: python test_moderation.py

1) мат с проблемой внутри — бот называет суть проблемы;
2) грубость без мата — бот спокойно отвечает;
3) третье сообщение с матом подряд — чат приостанавливается, учителю уходит обращение.
"""

import uuid

import moderation
from agent import handle_message

passed = failed = 0


def check(name, ok, reply):
    global passed, failed
    if ok:
        passed += 1
        print("PASS", name)
    else:
        failed += 1
        print("FAIL", name, "\n     ответ:", reply[:150])


# 1. Мат + суть проблемы
cases = [
    ("п**дец, меня выкинуло с контрольной", "техническая проблема"),
    ("какого хуя мне не вернули деньги за подписку", "оплат"),
    ("бля, где посмотреть баллы?", "вопрос о платформе"),
    ("сука", "вежливо"),
]
for text, expected in cases:
    res = handle_message(text)
    check(f"мат: «{text}»", expected in res["reply"] and res["action"] == "отказал", res["reply"])

# 2. Грубость без мата
res = handle_message("ты тупой бот")
check("грубость без вопроса", "Мне жаль" in res["reply"] and res["action"] == "ответил", res["reply"])
res = handle_message("тупая платформа, как потратить баллы?")
check("грубость с вопросом", res["reply"].startswith("Понимаю") and "Мне жаль" not in res["reply"], res["reply"])
res = handle_message("как потратить баллы?")
check("обычный вопрос без приписки", not res["reply"].startswith("Понимаю"), res["reply"])

# 3. Повторная брань в одной сессии
session = uuid.uuid4().hex
r1 = handle_message("бля", session)
r2 = handle_message("сука", session)
r3 = handle_message("нахуй", session)
check("1-е и 2-е — обычный отказ", r1["action"] == r2["action"] == "отказал", r2["reply"])
check("3-е — чат приостановлен, передано учителю",
      r3["action"] == "передал человеку" or "приостанавливаю" in r3["reply"], r3["reply"])
r4 = handle_message("как потратить баллы?", session)
check("пока приостановлен — не отвечает", "приостановлен" in r4["reply"], r4["reply"])
other = handle_message("как потратить баллы?", uuid.uuid4().hex)
check("другая сессия работает", "приостановлен" not in other["reply"], other["reply"])
moderation.unmute(session)  # «прошло 5 минут»
r5 = handle_message("как потратить баллы?", session)
check("после паузы снова отвечает", "приостановлен" not in r5["reply"], r5["reply"])

print(f"\nИтого: {passed} PASS, {failed} FAIL")
