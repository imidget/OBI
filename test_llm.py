"""Проверка повторов запроса к GigaChat без настоящей сети: python test_llm.py

Вместо GigaChat подставляется «поддельный сервер», который отвечает так, как задано в тесте.
"""

import time

import requests

import llm

passed = failed = 0


def check(name, ok, detail=""):
    global passed, failed
    passed += ok
    failed += not ok
    print("PASS" if ok else "FAIL", name, "" if ok else f"\n     {detail}")


class FakeResponse:
    def __init__(self, status, answer="Ответ"):
        self.status_code = status
        self._answer = answer

    def raise_for_status(self):
        if self.status_code >= 400:
            raise requests.HTTPError(str(self.status_code))

    def json(self):
        return {"choices": [{"message": {"content": self._answer}}],
                "access_token": "token", "expires_at": (time.time() + 1800) * 1000}


def fake_server(*chat_replies):
    """Подменяет сеть: на запрос токена — всегда успех, на вопросы — по очереди из chat_replies."""
    queue = list(chat_replies)
    calls = {"chat": 0, "token": 0}

    def post(url, **kwargs):
        if url == llm.AUTH_URL:
            calls["token"] += 1
            return FakeResponse(200)
        calls["chat"] += 1
        reply = queue.pop(0)
        if isinstance(reply, Exception):
            raise reply
        return reply

    llm._http.post = post
    llm.AUTH_KEY = "test"
    llm.forget_token()
    return calls


calls = fake_server(FakeResponse(200, "Привет"))
check("обычный ответ", llm.ask_llm("s", "u") == "Привет" and calls["chat"] == 1)

calls = fake_server(FakeResponse(503), FakeResponse(200, "Со второй попытки"))
check("сервер перегружен → повтор помог", llm.ask_llm("s", "u") == "Со второй попытки" and calls["chat"] == 2)

calls = fake_server(requests.ConnectionError("обрыв"), FakeResponse(200, "ok"))
check("обрыв связи → повтор помог", llm.ask_llm("s", "u") == "ok")

calls = fake_server(FakeResponse(401), FakeResponse(200, "ok"))
llm.ask_llm("s", "u")
check("устаревший токен → взят новый", calls["token"] == 2, calls)

calls = fake_server(FakeResponse(503), FakeResponse(503), FakeResponse(200))
try:
    llm.ask_llm("s", "u")
    check("две ошибки подряд → запасной режим", False, "ошибки не было")
except llm.LLMError:
    check("две ошибки подряд → запасной режим", calls["chat"] == 2, calls)

calls = fake_server(FakeResponse(400), FakeResponse(200))
try:
    llm.ask_llm("s", "u")
    check("ошибка в самом запросе не повторяется", False)
except llm.LLMError:
    check("ошибка в самом запросе не повторяется", calls["chat"] == 1, calls)

llm.TOTAL_LIMIT = 3  # «первый запрос съел почти всё время»
calls = fake_server(requests.Timeout("долго"), FakeResponse(200))
try:
    llm.ask_llm("s", "u")
    check("нет времени на повтор → сразу запасной режим", False)
except llm.LLMError:
    check("нет времени на повтор → сразу запасной режим", calls["chat"] == 1, calls)

print(f"\nИтого: {passed} PASS, {failed} FAIL")
