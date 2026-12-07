"""Обращения, переданные человеку, — для панели сотрудника.

Хранятся в logs/tickets.json (папка logs не попадает в репозиторий).
В отличие от журнала, здесь есть текст вопроса: без него сотрудник не сможет помочь.
Личные данные (телефон, почта) в тексте уже скрыты агентом.
"""

import json
import os
import threading
from datetime import datetime

from journal import LOG_DIR

TICKETS_FILE = os.path.join(LOG_DIR, "tickets.json")

NEW, IN_PROGRESS, CLOSED = "новое", "в работе", "закрыто"
STATUSES = [NEW, IN_PROGRESS, CLOSED]

_lock = threading.Lock()  # чтобы два запроса не записали файл одновременно


def _load():
    """Читает все обращения из файла (или пустой список, если файла ещё нет)."""
    if not os.path.exists(TICKETS_FILE):
        return []
    with open(TICKETS_FILE, encoding="utf-8") as file:
        return json.load(file)


def _save(tickets):
    """Записывает все обращения в файл."""
    os.makedirs(LOG_DIR, exist_ok=True)
    with open(TICKETS_FILE, "w", encoding="utf-8") as file:
        json.dump(tickets, file, ensure_ascii=False, indent=2)


def create_ticket(case_id, category, handoff_to, text):
    """Сохраняет новое обращение со статусом «новое»."""
    with _lock:
        tickets = _load()
        tickets.append({
            "case_id": case_id,
            "created": datetime.now().isoformat(timespec="seconds"),
            "category": category,
            "handoff_to": handoff_to,
            "text": text[:1000],
            "status": NEW,
        })
        _save(tickets)


def list_tickets():
    """Все обращения, новые — сверху."""
    return sorted(_load(), key=lambda t: t["created"], reverse=True)


def set_reply(case_id, reply):
    """Сохраняет ответ сотрудника и закрывает обращение. Возвращает True, если обращение нашлось."""
    reply = reply.strip()[:2000]
    if not reply:
        return False
    with _lock:
        tickets = _load()
        for ticket in tickets:
            if ticket["case_id"] == case_id:
                ticket["reply"] = reply
                ticket["status"] = CLOSED
                _save(tickets)
                return True
    return False


def get_replies(case_ids):
    """Ответы сотрудников для указанных обращений: словарь «номер → текст ответа»."""
    wanted = set(case_ids)
    return {t["case_id"]: t["reply"] for t in _load() if t["case_id"] in wanted and t.get("reply")}


def set_status(case_id, status):
    """Меняет статус обращения. Возвращает True, если обращение нашлось."""
    if status not in STATUSES:
        return False
    with _lock:
        tickets = _load()
        for ticket in tickets:
            if ticket["case_id"] == case_id:
                ticket["status"] = status
                _save(tickets)
                return True
    return False
