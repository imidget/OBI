"""Подключение к нейросети GigaChat.

Ключ авторизации хранится в файле .env (он не попадает в репозиторий).
Если с нейросетью что-то не так (нет ключа, нет интернета, ошибка сервера,
слишком долгий ответ), функции поднимают LLMError — агент её ловит и
переходит в запасной режим (F9).
"""

import os
import threading
import time
import uuid

import requests
from dotenv import load_dotenv

load_dotenv()  # читает переменные из файла .env

AUTH_KEY = os.getenv("GIGACHAT_AUTH_KEY")  # ключ авторизации из личного кабинета
SCOPE = os.getenv("GIGACHAT_SCOPE", "GIGACHAT_API_PERS")  # версия API для физлиц
AUTH_URL = os.getenv("GIGACHAT_AUTH_URL", "https://ngw.devices.sberbank.ru:9443/api/v2/oauth")
API_URL = os.getenv("GIGACHAT_API_URL", "https://gigachat.devices.sberbank.ru/api/v1")
MODEL = os.getenv("GIGACHAT_MODEL", "GigaChat")

TOKEN_TIMEOUT = 5   # секунд на получение токена
ANSWER_TIMEOUT = 9  # секунд на ответ
TOTAL_LIMIT = 14    # секунд на всё вместе с повтором: меньше 15 секунд из ТЗ
MIN_RETRY_TIME = 4  # повторяем запрос, только если до конца лимита осталось хотя бы столько
RETRY_STATUSES = {429, 500, 502, 503, 504}  # временные ошибки сервера: имеет смысл повторить

# Сколько вопросов GigaChat обрабатывает одновременно. Каждый ждёт до 14 секунд и занимает поток сервера,
# поэтому их число ограничено: иначе несколько медленных ответов остановили бы весь сайт.
# У ключа для физлиц Сбер разрешает 1 запрос одновременно, у юрлиц и ИП — 10 (берём 8, с запасом).
# https://developers.sber.ru/docs/ru/gigachat/limitations


def _parallel():
    try:
        value = int(os.getenv("GIGACHAT_PARALLEL", ""))
    except ValueError:
        value = 0
    return value if value > 0 else (1 if SCOPE == "GIGACHAT_API_PERS" else 8)


PARALLEL = _parallel()
QUEUE = 3        # ещё столько вопросов могут подождать своей очереди
QUEUE_WAIT = 5   # но не дольше 5 секунд
_slots = threading.BoundedSemaphore(PARALLEL)
_line = threading.BoundedSemaphore(PARALLEL + QUEUE)

TEMPERATURE = float(os.getenv("GIGACHAT_TEMPERATURE", "0.1"))  # чем меньше, тем меньше «фантазии»
TOP_P = float(os.getenv("GIGACHAT_TOP_P", "0.1"))  # берём только самые вероятные слова: ответы стабильнее

_token = None        # токен доступа (живёт 30 минут)
_token_expires = 0   # когда истекает, в секундах
_token_lock = threading.Lock()  # чтобы несколько запросов разом не просили новый токен

# Одно соединение на все запросы: не тратим время на установку защищённого соединения каждый раз
_http = requests.Session()


class LLMError(Exception):
    """Нейросеть недоступна или ответила с ошибкой."""


class LLMBusy(LLMError):
    """Слишком много вопросов сразу: в GigaChat этот вопрос не отправлялся."""


def get_token():
    """Возвращает токен доступа. Новый запрашиваем, только если старый скоро истечёт."""
    global _token, _token_expires

    if not AUTH_KEY:
        raise LLMError("В файле .env нет ключа GIGACHAT_AUTH_KEY")

    with _token_lock:
        if _token and time.time() < _token_expires - 60:  # запас в 1 минуту
            return _token
        _token, _token_expires = _request_token()
        return _token


def forget_token():
    """Сбрасывает токен (если сервер сказал, что он недействителен)."""
    global _token, _token_expires
    with _token_lock:
        _token, _token_expires = None, 0


def _request_token():
    """Запрашивает новый токен у GigaChat. Возвращает (токен, когда истекает)."""
    try:
        response = _http.post(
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

    try:
        return data["access_token"], data["expires_at"] / 1000  # время в миллисекундах
    except (KeyError, TypeError) as error:
        raise LLMError(f"Неожиданный ответ при получении токена: {error}")


def ask_llm(system_prompt, user_message):
    """Отправляет вопрос нейросети и возвращает текст её ответа.

    При коротком сбое (обрыв связи, перегрузка сервера, устаревший токен) делает
    ещё одну попытку, если укладывается в общий лимит времени. Иначе — LLMError.
    Если вопросов слишком много, сразу или после короткого ожидания поднимает LLMBusy.
    """
    deadline = time.time() + TOTAL_LIMIT   # ожидание в очереди тоже входит в лимит
    if not _line.acquire(blocking=False):
        raise LLMBusy("слишком много вопросов сразу")
    try:
        if not _slots.acquire(timeout=QUEUE_WAIT):
            raise LLMBusy("не дождались очереди")
        try:
            return _ask_with_retry(system_prompt, user_message, deadline)
        finally:
            _slots.release()
    finally:
        _line.release()


def _ask_with_retry(system_prompt, user_message, deadline):
    last_error = None
    for attempt in (1, 2):
        time_left = deadline - time.time()
        if attempt == 2 and time_left < MIN_RETRY_TIME:
            break
        try:
            return _ask_once(system_prompt, user_message, min(ANSWER_TIMEOUT, time_left))
        except _Retryable as error:
            last_error = error
    raise LLMError(f"Нейросеть не ответила: {last_error}")


class _Retryable(Exception):
    """Временная ошибка: можно попробовать ещё раз."""


def _ask_once(system_prompt, user_message, timeout):
    token = get_token()
    try:
        response = _http.post(
            API_URL + "/chat/completions",
            headers={"Authorization": "Bearer " + token, "Content-Type": "application/json"},
            json={
                "model": MODEL,
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_message},
                ],
                "temperature": TEMPERATURE,
                "top_p": TOP_P,
                "max_tokens": 400,   # ограничиваем длину ответа
            },
            timeout=timeout,
        )
    except requests.RequestException as error:  # обрыв связи, тайм-аут
        raise _Retryable(error)

    if response.status_code == 401:  # токен устарел раньше времени — возьмём новый
        forget_token()
        raise _Retryable("токен недействителен")
    if response.status_code in RETRY_STATUSES:
        raise _Retryable(f"сервер ответил {response.status_code}")
    try:
        response.raise_for_status()
        answer = response.json()["choices"][0]["message"]["content"].strip()
    except (requests.RequestException, ValueError, KeyError, IndexError, TypeError) as error:
        raise LLMError(f"Нейросеть ответила с ошибкой: {error}")

    if not answer:
        raise LLMError("Нейросеть вернула пустой ответ")
    return answer
