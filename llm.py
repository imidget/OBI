"""Подключение к нейросети GigaChat.

Ключ авторизации хранится в файле .env (он не попадает в репозиторий).
Если с нейросетью что-то не так (нет ключа, нет интернета, ошибка сервера,
слишком долгий ответ), функции поднимают LLMError — агент её ловит и
переходит в запасной режим (F9).
"""

import os
import time
import uuid

import requests
from dotenv import load_dotenv

load_dotenv()  # читает переменные из файла .env

AUTH_KEY = os.getenv("GIGACHAT_AUTH_KEY")  # ключ авторизации из личного кабинета
SCOPE = os.getenv("GIGACHAT_SCOPE", "GIGACHAT_API_PERS")  # версия API для физлиц
AUTH_URL = os.getenv("GIGACHAT_AUTH_URL", "https://ngw.devices.sberbank.ru:9443/api/v2/oauth")
API_URL = os.getenv("GIGACHAT_API_URL", "https://api.giga.chat/v1")
MODEL = os.getenv("GIGACHAT_MODEL", "GigaChat")

TOKEN_TIMEOUT = 5   # секунд на получение токена
ANSWER_TIMEOUT = 9  # секунд на ответ: вместе меньше 15 секунд из ТЗ

_token = None        # токен доступа (живёт 30 минут)
_token_expires = 0   # когда истекает, в секундах


class LLMError(Exception):
    """Нейросеть недоступна или ответила с ошибкой."""


def get_token():
    """Возвращает токен доступа. Новый запрашиваем, только если старый скоро истечёт."""
    global _token, _token_expires

    if not AUTH_KEY:
        raise LLMError("В файле .env нет ключа GIGACHAT_AUTH_KEY")

    if _token and time.time() < _token_expires - 60:  # запас в 1 минуту
        return _token

    try:
        response = requests.post(
            AUTH_URL,
            headers={
                "Content-Type": "application/x-www-form-urlencoded",
                "Accept": "application/json",
                "RqUID": str(uuid.uuid4()),  # уникальный номер запроса, его требует GigaChat
                "Authorization": "Basic " + AUTH_KEY,
            },
            data={"scope": SCOPE},
            timeout=TOKEN_TIMEOUT,
        )
        response.raise_for_status()  # если сервер вернул ошибку (401, 500…) — исключение
        data = response.json()
    except (requests.RequestException, ValueError) as error:
        raise LLMError(f"Не удалось получить токен: {error}")

    _token = data["access_token"]
    _token_expires = data["expires_at"] / 1000  # сервер даёт время в миллисекундах
    return _token


def ask_llm(system_prompt, user_message):
    """Отправляет вопрос нейросети и возвращает текст её ответа."""
    token = get_token()
    try:
        response = requests.post(
            API_URL + "/chat/completions",
            headers={"Authorization": "Bearer " + token, "Content-Type": "application/json"},
            json={
                "model": MODEL,
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_message},
                ],
                "temperature": 0.1,  # чем меньше, тем меньше «фантазии»
                "max_tokens": 400,   # ограничиваем длину ответа
            },
            timeout=ANSWER_TIMEOUT,
        )
        response.raise_for_status()
        answer = response.json()["choices"][0]["message"]["content"].strip()
    except (requests.RequestException, ValueError, KeyError, IndexError) as error:
        raise LLMError(f"Нейросеть не ответила: {error}")

    if not answer:
        raise LLMError("Нейросеть вернула пустой ответ")
    return answer
