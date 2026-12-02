"""Проверка целостности журнала (F6).

Запуск: python verify.py

Проходит журнал сверху вниз и для каждой записи проверяет:
1) совпадает ли её prev_hash с hash предыдущей записи (иначе запись удалена или переставлена);
2) совпадает ли заново посчитанный хэш с её полем hash (иначе запись изменена).
"""

import json
import os
import sys

from journal import LOG_FILE, GENESIS_HASH, record_hash


def verify():
    """Возвращает True, если цепочка цела, и False, если найдено нарушение."""
    if not os.path.exists(LOG_FILE):
        print("Журнал пока пуст — проверять нечего.")
        return True

    expected_prev = GENESIS_HASH  # первая запись должна ссылаться на «нулевой» хэш
    count = 0

    with open(LOG_FILE, encoding="utf-8") as file:
        for number, line in enumerate(file, start=1):  # number — номер строки в файле
            line = line.strip()
            if not line:
                continue

            try:
                record = json.loads(line)
            except json.JSONDecodeError:
                print(f"НАРУШЕНИЕ в строке {number}: запись повреждена (это не JSON).")
                return False

            if record.get("prev_hash") != expected_prev:
                print(f"НАРУШЕНИЕ в строке {number}: prev_hash не совпадает с хэшем "
                      f"предыдущей записи. Запись перед ней удалена, изменена или переставлена.")
                return False

            if record_hash(record) != record.get("hash"):
                print(f"НАРУШЕНИЕ в строке {number}: данные записи изменены "
                      f"(хэш не совпадает с сохранённым).")
                return False

            expected_prev = record["hash"]  # следующая запись должна ссылаться на эту
            count += 1

    print(f"Журнал цел: {count} записей, цепочка не нарушена.")
    print(f"Хэш последней записи: {expected_prev}")
    return True


if __name__ == "__main__":
    # Код выхода 0 — всё в порядке, 1 — найдено нарушение
    sys.exit(0 if verify() else 1)
