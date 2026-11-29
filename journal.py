"""Журнал событий агента (F5).

Каждое событие — одна строка в файле logs/journal.jsonl в формате JSON.
В журнал НЕ пишем текст сообщения и любые личные данные: только время, номер
обращения, шаг процесса, категорию и действие.

Поля case_id, activity и timestamp нужны для анализа журнала (process mining):
case_id — номер обращения, activity — шаг процесса, timestamp — когда он произошёл.

Здесь же позже появится хэш-цепочка (F6): в каждую запись добавятся поля
prev_hash и hash. Это место отмечено в функции log_event.
"""

import json
import os
from datetime import datetime

# Журнал лежит в папке logs рядом с этим файлом
LOG_DIR = os.path.join(os.path.dirname(__file__), "logs")
LOG_FILE = os.path.join(LOG_DIR, "journal.jsonl")


def log_event(case_id, activity, category=None, action=None, handoff_to=None):
    """Добавляет одно событие в конец журнала."""
    os.makedirs(LOG_DIR, exist_ok=True)  # создаём папку logs, если её ещё нет

    record = {
        "timestamp": datetime.now().isoformat(timespec="milliseconds"),
        "case_id": case_id,
        "activity": activity,
        "category": category,
        "action": action,
        "handoff_to": handoff_to,
    }

    # >>> Здесь будет хэш-цепочка (F6): добавить в record поля prev_hash и hash <<<

    with open(LOG_FILE, "a", encoding="utf-8") as file:  # "a" — дописать в конец файла
        file.write(json.dumps(record, ensure_ascii=False) + "\n")


def read_journal():
    """Читает весь журнал и возвращает список событий (пригодится для /report)."""
    if not os.path.exists(LOG_FILE):
        return []
    events = []
    with open(LOG_FILE, encoding="utf-8") as file:
        for line in file:
            line = line.strip()
            if line:
                events.append(json.loads(line))
    return events
