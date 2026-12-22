"""Уведомления сотрудникам в Telegram о новых обращениях.

Настройка в .env:
    TELEGRAM_BOT_TOKEN=токен от @BotFather
    TELEGRAM_CHAT_IDS=123456789,987654321     (кому слать: через запятую)
    NOTIFY_INCLUDE_TEXT=0                      (1 — добавлять текст обращения)
    PANEL_URL=https://ваш-домен/operator       (ссылка на панель в уведомлении)

Узнать свой chat_id: напишите своему боту любое сообщение и выполните
    python notify.py --setup

Если токен не задан, уведомления просто не отправляются — бот работает как раньше.
Отправка идёт в фоне: ученик не ждёт, пока Telegram ответит, а сбой Telegram
не ломает чат.

По умолчанию текст обращения в Telegram НЕ отправляется: серверы Telegram
за границей, а в тексте может быть что-то личное. Сотрудник открывает панель
по ссылке и читает обращение там.
"""

import os
import sys
import threading

import requests
from dotenv import load_dotenv

load_dotenv()

TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
CHAT_IDS = [c.strip() for c in os.getenv("TELEGRAM_CHAT_IDS", "").split(",") if c.strip()]
INCLUDE_TEXT = os.getenv("NOTIFY_INCLUDE_TEXT", "0").strip().lower() in ("1", "true", "yes")
PANEL_URL = os.getenv("PANEL_URL", "http://127.0.0.1:8000/operator")
API = "https://api.telegram.org/bot{token}/{method}"
TIMEOUT = 10


def enabled():
    return bool(TOKEN and CHAT_IDS)


def build_text(case_id, category, handoff_to, text, urgent):
    """Текст уведомления."""
    lines = []
    if urgent:
        lines.append("🚨 СРОЧНО: возможная травля или угроза")
    lines.append(f"Новое обращение {case_id}")
    lines.append(f"Категория: {category}")
    lines.append(f"Кому: {handoff_to}")
    if INCLUDE_TEXT and text:
        short = text if len(text) <= 300 else text[:300] + "…"
        lines.append(f"Текст: {short}")
    lines.append(f"Открыть панель: {PANEL_URL}")
    return "\n".join(lines)


def _send(chat_id, text, urgent):
    try:
        response = requests.post(
            API.format(token=TOKEN, method="sendMessage"),
            json={"chat_id": chat_id, "text": text,
                  "disable_web_page_preview": True,
                  "disable_notification": False},
            timeout=TIMEOUT,
        )
        if response.status_code != 200:
            print(f"[notify] Telegram ответил {response.status_code} для чата {chat_id}", file=sys.stderr)
    except requests.RequestException as error:
        # Токен в адресе запроса — в сообщение об ошибке его не выводим
        print(f"[notify] не удалось отправить уведомление: {type(error).__name__}", file=sys.stderr)


def notify_new_ticket(case_id, category, handoff_to, text, urgent=False, background=True):
    """Сообщает сотрудникам о новом обращении. Возвращает текст уведомления (или None)."""
    if not enabled():
        return None
    message = build_text(case_id, category, handoff_to, text, urgent)
    for chat_id in CHAT_IDS:
        if background:
            threading.Thread(target=_send, args=(chat_id, message, urgent), daemon=True).start()
        else:
            _send(chat_id, message, urgent)
    return message


def setup():
    """Показывает chat_id всех, кто недавно писал боту, и отправляет пробное уведомление."""
    if not TOKEN:
        sys.exit("В .env нет TELEGRAM_BOT_TOKEN.")
    try:
        data = requests.get(API.format(token=TOKEN, method="getUpdates"), timeout=TIMEOUT).json()
    except (requests.RequestException, ValueError) as error:
        sys.exit(f"Не удалось связаться с Telegram: {type(error).__name__}")
    if not data.get("ok"):
        sys.exit("Telegram не принял токен. Проверьте TELEGRAM_BOT_TOKEN.")
    chats = {}
    for update in data.get("result", []):
        msg = update.get("message") or update.get("channel_post") or {}
        chat = msg.get("chat")
        if chat:
            name = chat.get("title") or " ".join(filter(None, [chat.get("first_name"), chat.get("last_name")]))
            chats[chat["id"]] = name or chat.get("username") or "?"
    if not chats:
        print("Сообщений боту пока нет. Напишите ему что-нибудь в Telegram и запустите команду снова.")
    else:
        print("Кто писал боту (впишите нужные номера в TELEGRAM_CHAT_IDS через запятую):")
        for chat_id, name in chats.items():
            print(f"  {chat_id}  —  {name}")
    if CHAT_IDS:
        print("\nОтправляю пробное уведомление в", ", ".join(CHAT_IDS))
        for chat_id in CHAT_IDS:
            _send(chat_id, "✅ Уведомления «Вектора успеха» настроены.", urgent=False)


if __name__ == "__main__":
    if "--setup" in sys.argv:
        setup()
    else:
        print("Использование: python notify.py --setup")
