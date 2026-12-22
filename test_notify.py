"""Проверка уведомлений без настоящего Telegram: python test_notify.py"""

import notify

passed = failed = 0


def check(name, ok, detail=""):
    global passed, failed
    passed += ok
    failed += not ok
    print("PASS" if ok else "FAIL", name, "" if ok else f"\n     {detail}")


sent = []


class FakeResponse:
    status_code = 200


def fake_post(url, json=None, timeout=None):
    sent.append((url, json))
    return FakeResponse()


notify.requests.post = fake_post

# 1. Без настроек ничего не отправляется
notify.TOKEN, notify.CHAT_IDS = "", []
check("без токена уведомлений нет", notify.notify_new_ticket("abcd1234", "жалоба", "служба поддержки", "т") is None and not sent)

# 2. Обычное уведомление: без текста обращения
notify.TOKEN, notify.CHAT_IDS, notify.INCLUDE_TEXT = "TEST", ["111", "222"], False
text = notify.notify_new_ticket("abcd1234", "жалоба", "служба поддержки", "Не открывается курс", background=False)
check("отправлено каждому сотруднику", len(sent) == 2 and {j["chat_id"] for _, j in sent} == {"111", "222"}, sent)
check("в уведомлении номер и ссылка на панель", "abcd1234" in text and "/operator" in text, text)
check("текст обращения по умолчанию не уходит в Telegram", "Не открывается курс" not in text, text)

# 3. Срочное
sent.clear()
text = notify.notify_new_ticket("ffff0000", "жалоба", "служба поддержки", "", urgent=True, background=False)
check("срочное помечено", text.startswith("🚨 СРОЧНО"), text)

# 4. С текстом, если включено
notify.INCLUDE_TEXT = True
text = notify.notify_new_ticket("abcd1234", "жалоба", "служба поддержки", "x" * 500, background=False)
check("длинный текст обрезан", "x" * 300 + "…" in text and "x" * 301 not in text)

# 5. Через агента: травля → срочное уведомление
notify.INCLUDE_TEXT = False
sent.clear()
from agent import handle_message  # noqa: E402
res = handle_message("меня травят одноклассники")
import time  # noqa: E402
time.sleep(0.3)  # агент отправляет в фоне
check("травля → срочное уведомление", any(j["text"].startswith("🚨") and res["case_id"] in j["text"] for _, j in sent), sent)
sent.clear()
handle_message("как потратить баллы?")
time.sleep(0.3)
check("обычный ответ бота → без уведомления", not sent, sent)

# 6. Сбой Telegram не ломает бота
def broken_post(*args, **kwargs):
    raise notify.requests.ConnectionError("нет сети")


notify.requests.post = broken_post
try:
    notify.notify_new_ticket("abcd1234", "жалоба", "x", "", background=False)
    check("сбой Telegram не ломает бота", True)
except Exception as error:  # noqa: BLE001
    check("сбой Telegram не ломает бота", False, error)

print(f"\nИтого: {passed} PASS, {failed} FAIL")
