"""Время платформы — всегда московское, где бы ни стоял сервер.

Обычный datetime.now() даёт время самого компьютера. На ноутбуке в Москве это незаметно,
а сервер часто живёт по UTC — и время в чате отставало бы на 3 часа.
Поэтому в базу и журнал время пишем только через этот файл.
"""

from datetime import datetime
from zoneinfo import ZoneInfo

MOSCOW = ZoneInfo("Europe/Moscow")


def now():
    """Московское время без пометки пояса — в таком виде оно хранится в базе."""
    return datetime.now(MOSCOW).replace(tzinfo=None)


def now_iso(timespec="seconds"):
    """«2026-12-24T19:54:00» — для столбцов created, at и подобных."""
    return now().isoformat(timespec=timespec)
