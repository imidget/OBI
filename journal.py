"""Журнал событий агента (F5) с хэш-цепочкой (F6).

Каждое событие — одна строка в файле logs/journal.jsonl в формате JSON.
В журнал НЕ пишем текст сообщения и любые личные данные: только время, номер
обращения, шаг процесса, категорию и действие.

Поля case_id, activity и timestamp нужны для анализа журнала (process mining):
case_id — номер обращения, activity — шаг процесса, timestamp — когда он произошёл.

Хэш-цепочка (F6): каждая запись хранит prev_hash — хэш предыдущей записи —
и hash — свой собственный SHA-256. Если кто-то изменит или удалит запись,
цепочка разорвётся, и скрипт verify.py это обнаружит.
Код хэш-цепочки написан с помощью ИИ (с разрешения преподавателя).
"""

import hashlib
import json
import os
import threading
from datetime import datetime

# Журнал лежит в папке logs рядом с этим файлом
LOG_DIR = os.path.join(os.path.dirname(__file__), "logs")
LOG_FILE = os.path.join(LOG_DIR, "journal.jsonl")

# «Предыдущий хэш» для самой первой записи: у неё нет предшественника
GENESIS_HASH = "0" * 64

# Замок: не даёт двум сообщениям одновременно писать в журнал.
# Иначе две записи могли бы взять один и тот же prev_hash, и цепочка разорвалась бы.
_lock = threading.Lock()


def record_hash(record):
    """Считает SHA-256 записи: всех полей, кроме самого поля hash.

    sort_keys=True упорядочивает поля по алфавиту, поэтому одна и та же запись
    всегда превращается в один и тот же текст, а значит, даёт один и тот же хэш.
    """
    data = {key: value for key, value in record.items() if key != "hash"}
    text = json.dumps(data, ensure_ascii=False, sort_keys=True)
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


# Последний хэш храним в памяти, чтобы не перечитывать весь журнал перед каждой записью.
# Вместе с ним запоминаем размер файла: если файл изменили снаружи (например, при проверке
# verify.py удалили строку), размер не совпадёт, и последнюю строку прочитаем заново.
_cached_hash = None
_cached_size = -1


def _read_last_line():
    """Читает последнюю непустую строку файла с конца, не загружая весь файл."""
    with open(LOG_FILE, "rb") as file:
        file.seek(0, os.SEEK_END)
        position = file.tell()
        tail = b""
        while position > 0:
            step = min(4096, position)
            position -= step
            file.seek(position)
            tail = file.read(step) + tail
            lines = tail.strip().split(b"\n")
            if len(lines) > 1 or position == 0:
                return lines[-1].decode("utf-8") if lines[-1] else ""
    return ""


def last_hash():
    """Хэш последней записи журнала или GENESIS_HASH, если журнал пуст."""
    global _cached_hash, _cached_size
    size = os.path.getsize(LOG_FILE) if os.path.exists(LOG_FILE) else 0
    if size == 0:
        return GENESIS_HASH
    if _cached_hash is None or size != _cached_size:
        line = _read_last_line()
        _cached_hash = json.loads(line)["hash"] if line else GENESIS_HASH
        _cached_size = size
    return _cached_hash


def log_event(case_id, activity, category=None, action=None, handoff_to=None):
    """Добавляет одно событие в конец журнала и связывает его с предыдущим."""
    global _cached_hash, _cached_size
    os.makedirs(LOG_DIR, exist_ok=True)  # создаём папку logs, если её ещё нет

    record = {
        "timestamp": datetime.now().isoformat(timespec="milliseconds"),
        "case_id": case_id,
        "activity": activity,
        "category": category,
        "action": action,
        "handoff_to": handoff_to,
    }

    with _lock:
        record["prev_hash"] = last_hash()     # звено цепочки: хэш предыдущей записи
        record["hash"] = record_hash(record)  # хэш этой записи (вместе с prev_hash)
        with open(LOG_FILE, "a", encoding="utf-8") as file:  # "a" — дописать в конец
            file.write(json.dumps(record, ensure_ascii=False) + "\n")
        _cached_hash = record["hash"]
        _cached_size = os.path.getsize(LOG_FILE)


def read_journal():
    """Читает весь журнал и возвращает список событий (для /report и проверки)."""
    if not os.path.exists(LOG_FILE):
        return []
    events = []
    with open(LOG_FILE, encoding="utf-8") as file:
        for line in file:
            line = line.strip()
            if line:
                events.append(json.loads(line))
    return events
