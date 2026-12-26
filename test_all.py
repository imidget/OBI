"""Запускает все проверки проекта одной командой: python test_all.py

Каждый тест запускается отдельной программой, а в конце печатается сводка.
Тесты аккаунтов, сервера и админки работают на временной базе и настоящие данные не трогают.
run_tests.py спрашивает GigaChat: без интернета или ключа часть его кейсов не пройдёт.
test_pages.py открывает сайт в браузере (нужен Playwright); без него набор помечается ⏭ «пропущено».
"""

import re
import subprocess
import sys
import time

TESTS = [
    ("Фильтр мата", "test_profanity.py"),
    ("Личные данные", "test_personal_data.py"),
    ("Повторы запросов к GigaChat", "test_llm.py"),
    ("Много вопросов боту сразу", "test_load.py"),
    ("Грубость и пауза", "test_moderation.py"),
    ("Уведомления в Telegram", "test_notify.py"),
    ("Сервер и панель поддержки", "test_server.py"),
    ("Аккаунты, ДЗ, баллы, чат, подарочки", "test_accounts.py"),
    ("Вход и чужие ошибки с паролем", "test_login.py"),
    ("Код класса и список из Excel", "test_roster.py"),
    ("Подтверждение классов и свои задания", "test_approval.py"),
    ("Админка", "test_admin.py"),
    ("Уроки и теория", "test_lessons.py"),
    ("Гибкие домашние задания", "test_homework.py"),
    ("Попытки, подсказки и «Завершить»", "test_tries.py"),
    ("Баллы и бонусы", "test_wallet.py"),
    ("Длинные тексты, числовые ответы, время", "test_texts.py"),
    ("Настройки и напоминания", "test_reminders.py"),
    ("Журнал успеваемости", "test_gradebook.py"),
    ("Картинки и фото решений", "test_images.py"),
    ("Копирование между классами", "test_copy.py"),
    ("Страница для родителей", "test_parents.py"),
    ("Резервные копии", "test_backup.py"),
    ("Предметы учителя", "test_subjects.py"),
    ("Раздел «Проверка»", "test_checking.py"),
    ("Оценки 2–5", "test_grades.py"),
    ("Перевод в следующий класс", "test_yearend.py"),
    ("Уведомления на сайте", "test_bell.py"),
    ("Календарь сроков", "test_calendar.py"),
    ("Скрипт сайта по частям", "test_scripts.py"),
    ("Страницы в браузере: ученик, учитель, родитель", "test_pages.py"),
    ("Бот: 21 кейс (нужен GigaChat)", "run_tests.py"),
]


def summary_line(output):
    """Последняя строка с итогом: «Итого: …» или «Итог: …»."""
    lines = [l for l in output.splitlines() if l.startswith(("Итого", "Итог", "Обычные фразы"))]
    return lines[-1] if lines else ""


def failed(output, code):
    if code != 0:
        return True
    if re.search(r"(\d+) FAIL", output) and re.search(r"(\d+) FAIL", output).group(1) != "0":
        return True
    m = re.search(r"Итог: (\d+) из (\d+)", output)
    if m and m.group(1) != m.group(2):
        return True
    m = re.search(r"Должны блокироваться: (\d+) из (\d+)", output)
    return bool(m and m.group(1) != m.group(2))


if __name__ == "__main__":
    results = []
    for title, script in TESTS:
        start = time.time()
        print(f"▶ {title} ({script})…", flush=True)
        proc = subprocess.run([sys.executable, script], capture_output=True, text=True, timeout=900)
        out = proc.stdout + proc.stderr
        bad = failed(proc.stdout, proc.returncode)
        skipped = "ПРОПУЩЕНО" in proc.stdout
        line = summary_line(proc.stdout) or out.strip().splitlines()[-1:] or ["нет вывода"]
        if skipped:  # например, не установлен браузер для тестов страниц — это не ошибка проекта
            line = next(l for l in proc.stdout.splitlines() if l.startswith("ПРОПУЩЕНО"))
        results.append((title, "skip" if skipped else bad, line, time.time() - start))
        if bad:  # показываем, что именно не прошло
            for line in proc.stdout.splitlines():
                if "FAIL" in line or line.lstrip().startswith("!") or "НЕ " in line:
                    print("   ", line)
            if proc.returncode != 0 and proc.stderr:
                print("   ", proc.stderr.strip().splitlines()[-1])

    print("\n" + "=" * 60)
    for title, bad, line, seconds in results:
        if isinstance(line, list):
            line = line[0] if line else ""
        print(f"{'⏭' if bad == 'skip' else '❌' if bad else '✅'} {title}: {line}  ({seconds:.0f} с)")
    total_bad = sum(1 for _, bad, _, _ in results if bad is True)
    print("=" * 60)
    print("Всё прошло!" if not total_bad else f"Есть проблемы в {total_bad} из {len(results)} наборов тестов.")
    sys.exit(1 if total_bad else 0)
