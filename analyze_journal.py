"""Анализ журнала (этап 3): выгрузка в CSV и поиск самого долгого перехода.

Запуск: python analyze_journal.py

1) Сохраняет журнал в docs/analysis/journal.csv с полями case_id, activity, timestamp
   (и дополнительно category, action — для удобства).
2) Для каждого обращения считает время между соседними шагами процесса
   и печатает среднее и максимальное время для каждого перехода.
"""

import csv
import os
from collections import defaultdict
from datetime import datetime

from journal import read_journal

OUT_DIR = os.path.join(os.path.dirname(__file__), "docs", "analysis")
CSV_FILE = os.path.join(OUT_DIR, "journal.csv")


def export_csv(events):
    """Сохраняет события журнала в CSV-файл."""
    os.makedirs(OUT_DIR, exist_ok=True)
    # utf-8-sig — чтобы Excel и Numbers правильно показали русские буквы
    with open(CSV_FILE, "w", newline="", encoding="utf-8-sig") as file:
        writer = csv.writer(file)
        writer.writerow(["case_id", "activity", "timestamp", "category", "action"])
        for e in events:
            writer.writerow([e["case_id"], e["activity"], e["timestamp"],
                             e.get("category") or "", e.get("action") or ""])


def transitions(events):
    """Возвращает словарь: переход «шаг А → шаг Б» → список длительностей в секундах."""
    by_case = defaultdict(list)  # события, сгруппированные по номеру обращения
    for e in events:
        by_case[e["case_id"]].append(e)

    durations = defaultdict(list)
    for case_events in by_case.values():
        case_events.sort(key=lambda e: e["timestamp"])  # по времени
        for current, following in zip(case_events, case_events[1:]):  # соседние пары
            start = datetime.fromisoformat(current["timestamp"])
            end = datetime.fromisoformat(following["timestamp"])
            name = f"{current['activity']} → {following['activity']}"
            durations[name].append((end - start).total_seconds())
    return durations, len(by_case)


if __name__ == "__main__":
    events = read_journal()
    if not events:
        print("Журнал пуст. Сначала запустите python generate_journal.py")
        raise SystemExit(1)

    export_csv(events)
    durations, cases = transitions(events)
    print(f"CSV сохранён: {CSV_FILE}")
    print(f"Обращений: {cases}, событий: {len(events)}\n")

    # Сортируем переходы по среднему времени: самый долгий — первым
    rows = sorted(durations.items(), key=lambda item: -sum(item[1]) / len(item[1]))
    print(f"{'Переход':<75} {'раз':>4} {'среднее, с':>11} {'макс, с':>8}")
    for name, values in rows:
        average = sum(values) / len(values)
        print(f"{name:<75} {len(values):>4} {average:>11.3f} {max(values):>8.3f}")

    longest_name, longest_values = rows[0]
    print(f"\nСамый долгий переход: {longest_name}")
    print(f"В среднем {sum(longest_values) / len(longest_values):.2f} с, "
          f"максимум {max(longest_values):.2f} с")

    # Полное время обработки обращения (от первого до последнего шага) по категориям
    by_case = defaultdict(list)
    for e in events:
        by_case[e["case_id"]].append(e)
    per_category = defaultdict(list)
    for case_events in by_case.values():
        times = [datetime.fromisoformat(e["timestamp"]) for e in case_events]
        category = next((e["category"] for e in case_events if e.get("category")), "—")
        per_category[category].append((max(times) - min(times)).total_seconds())

    print(f"\n{'Категория':<28} {'обращений':>10} {'среднее время, с':>17}")
    for category, values in sorted(per_category.items(), key=lambda item: -sum(item[1]) / len(item[1])):
        print(f"{category:<28} {len(values):>10} {sum(values) / len(values):>17.3f}")
