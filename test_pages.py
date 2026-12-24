"""Проверка страниц сайта в настоящем браузере: python test_pages.py

Тест сам запускает сайт на временной базе (настоящие данные не трогает), открывает его
в браузере Chromium без окна и проходит основные пути за ученика, учителя и родителя —
на экране компьютера и на экране телефона:
- открывает каждый раздел меню и проверяет, что он не пустой и страница не уезжает вбок;
- проходит важные цепочки: ДЗ (предмет → задание → ответ), «Проверка» (предмет → класс →
  задание → ученик → принять ответ), уроки, теорию, чат, страницу родителя;
- ловит ошибки JavaScript на странице и ошибки сервера (5xx).
Именно такие ошибки серверные тесты не видят: например, если на странице пропала функция.

Нужен Playwright (один раз):
    pip install playwright
    playwright install chromium
Без него тест не падает, а пишет «ПРОПУЩЕНО», и test_all.py продолжает работу.
"""

import os
import sys
import tempfile
import threading
from datetime import datetime, timedelta

try:
    from playwright.sync_api import sync_playwright, Error as PlaywrightError
except ImportError:
    print("ПРОПУЩЕНО: не установлен Playwright. Установите: pip install playwright && playwright install chromium")
    print("Итого: 0 PASS, 0 FAIL (пропущено)")
    sys.exit(0)

TMP = tempfile.mkdtemp()
os.environ.update(DB_FILE=os.path.join(TMP, "test.db"), PHOTO_DIR=os.path.join(TMP, "photos"),
                  IMAGE_DIR=os.path.join(TMP, "images"), BACKUP_DIR=os.path.join(TMP, "backups"),
                  BACKUP_AUTO="0", TEACHER_INVITE_CODE="code-1", OPERATOR_PASSWORD="test-password-123",
                  TELEGRAM_BOT_TOKEN="")
os.chdir(os.path.dirname(os.path.abspath(__file__)))

import logging  # noqa: E402
from werkzeug.serving import make_server  # noqa: E402

logging.getLogger("werkzeug").setLevel(logging.ERROR)  # не печатать каждый запрос

import accounts  # noqa: E402
import journal  # noqa: E402
import lessons  # noqa: E402
import notify  # noqa: E402
import parents  # noqa: E402
import server  # noqa: E402
import theory  # noqa: E402
from accounts import MOSCOW  # noqa: E402

journal.LOG_FILE = os.path.join(TMP, "journal.jsonl")  # настоящий журнал проекта не трогаем
notify.TOKEN = ""                                       # и в Telegram ничего не отправляем

passed = failed = 0


def check(name, ok, detail=""):
    global passed, failed
    ok = bool(ok)
    passed += ok
    failed += not ok
    print("PASS" if ok else "FAIL", name, "" if ok else f"\n     {detail}")


# ---------- Данные: учитель с двумя предметами, ученики, ДЗ, урок, тема, родитель ----------
PW_T, PW_S, PW_P = "teacher-pass-1", "pass-2010", "parent-pass-1"
t = accounts.register("teacher", {"surname": "Иванова", "name": "Мария", "patronymic": "Петровна", "pw": PW_T,
                                  "code": "code-1", "subjects": "Алгебра, Геометрия"})
for cls in ("9А", "9Б"):
    accounts.add_teacher_class(t["id"], cls)
ilya = accounts.register("student", {"surname": "Петров", "name": "Илья", "cls": "9А", "pw": PW_S})
oleg = accounts.register("student", {"surname": "Сидоров", "name": "Олег", "cls": "9А", "pw": PW_S})
today = datetime.now(MOSCOW).date()
day = lambda n: (today + timedelta(days=n)).isoformat()  # noqa: E731
accounts.add_homework(t["id"], {"cls": "9А", "subject": "Алгебра", "title": "Дроби", "due": day(3), "text": "Решите $\\frac{1}{2}+\\frac{1}{2}$",
                                "tasks": [{"q": "1+1", "a": "2"}, {"q": "2+2", "a": "4"}, {"q": "Объясните решение", "type": "text"}]})
accounts.add_homework(t["id"], {"cls": "9А", "subject": "Геометрия", "title": "Углы", "due": day(5), "tasks": [{"q": "Сумма углов треугольника", "a": "180"}]})
hw_ids = {h["title"]: h["id"] for h in accounts.list_homework("9А", with_answers=True)}
ilya_row = accounts.get_user(ilya["id"])
accounts.submit_text(ilya_row, hw_ids["Дроби"], 2, "Сложили две половинки")
accounts.submit_text(accounts.get_user(oleg["id"]), hw_ids["Дроби"], 2, "Половина и половина — целое")
teacher_row = accounts.get_user(t["id"])
lessons.create(teacher_row, {"cls": "9А", "subject": "Алгебра", "title": "Проценты", "day": today.isoformat(), "questions": [
    {"type": "choice", "q": "50% от 80?", "options": ["20", "40"], "correct": 1},
    {"type": "number", "q": "10% от 50", "a": "5"}, {"type": "text", "q": "Где встречаются проценты?"}]})
topic = theory.create(teacher_row, "9А", "Степени", "Алгебра")
geo = theory.create(teacher_row, "9А", "Треугольники", "Геометрия")
theory.update(teacher_row, geo, {"summary": "Сумма углов — 180°"})
theory.update(teacher_row, topic, {"summary": "# Степени\n- $a^2$ — квадрат\n> Правило: $a^m \\cdot a^n = a^{m+n}$"})
code = parents.new_code(ilya_row)["code"]
accounts.register("parent", {"surname": "Петрова", "name": "Ольга", "pw": PW_P, "code": code})

# ---------- Сайт на свободном порту ----------
httpd = make_server("127.0.0.1", 0, server.app, threaded=True)
threading.Thread(target=httpd.serve_forever, daemon=True).start()
URL = f"http://127.0.0.1:{httpd.server_port}/"

VIEWPORTS = [("компьютер", {"width": 1280, "height": 900}), ("телефон", {"width": 390, "height": 844})]


def watch(page, errors):
    """Ошибки JavaScript и ответы сервера 5xx; 404 своих файлов (script.js, style.css…) — тоже ошибка."""
    page.on("pageerror", lambda e: errors.append("JS: " + (e.stack or str(e)).splitlines()[0][:200]))
    page.on("response", lambda r: (r.status >= 500 or (r.status == 404 and r.url.startswith(URL) and "/api/" not in r.url
                                                       and not r.url.endswith("favicon.ico")))
            and errors.append(f"HTTP {r.status}: {r.url.replace(URL, '/')}"))


def login(page, role, fields):
    page.goto(URL)
    page.click(f"#arole [data-r={role}]")
    for name, value in fields.items():
        page.fill(f"#f_{name}", value)
    page.click("#asub")
    page.wait_for_selector("body:not(.auth)", timeout=8000)
    settle(page)


def settle(page, ms=250):
    page.wait_for_timeout(ms)
    try:
        page.wait_for_load_state("networkidle", timeout=5000)
    except PlaywrightError:
        pass


def no_sideways(page):
    return page.evaluate("document.documentElement.scrollWidth <= document.documentElement.clientWidth + 1")


def open_section(page, sec):
    page.evaluate(f"go('{sec}')")
    settle(page)


def visit_all(page, who, where, errors):
    """Каждый раздел меню: открывается, не пустой, не уезжает вбок, без ошибок."""
    sections = page.evaluate("[...document.querySelectorAll('#nav button[data-go]')].map(b => b.dataset.go)")
    check(f"{who}, {where}: в меню есть разделы", len(sections) >= 3, sections)
    for sec in sections:
        before = len(errors)
        open_section(page, sec)
        text = page.evaluate(f"(document.getElementById('{sec}') || {{innerText: ''}}).innerText.trim().length")
        check(f"{who}, {where}: раздел «{sec}» открывается и не пустой", text > 0 and len(errors) == before,
              errors[before:] or "раздел пустой")
        check(f"{who}, {where}: раздел «{sec}» не уезжает вбок", no_sideways(page))


def student_flows(page, where, errors):
    before = len(errors)
    # ДЗ: предмет → задание → задачи → ответ
    open_section(page, "homework")
    check(f"ученик, {where}: в ДЗ сначала предметы", page.locator("[data-hwsubj]").count() == 2)
    page.click("[data-hwsubj='Алгебра']"); settle(page)
    check(f"ученик, {where}: после предмета — список заданий", page.locator("[data-hwopen]").count() == 1)
    page.click("[data-hwopen]"); settle(page)
    check(f"ученик, {where}: задание открывается с задачами", page.locator("[data-hwcard] [data-chk]").count() >= 1,
          "задание не открылось")
    if page.locator("[data-hwcard] [data-chk]").count():
        page.locator("[data-hwcard] input.fld").first.fill("2")
        page.locator("[data-hwcard] [data-chk]").first.click(); settle(page)
        check(f"ученик, {where}: ответ на задачу принят", "Верно" in page.locator("[data-hwcard]").inner_text())
    page.click("[data-hwback=subjects]"); settle(page)
    check(f"ученик, {where}: «Все предметы» возвращает к предметам", page.locator("[data-hwsubj]").count() == 2)
    # С главной — сразу в задание
    open_section(page, "home")
    if page.locator("[data-deadline]").count():
        page.locator("[data-deadline]").first.click(); settle(page)
        check(f"ученик, {where}: с главной дедлайн открывает задание", page.locator("[data-hwcard]").count() == 1)
    # Урок: предмет → урок
    open_section(page, "lesson")
    check(f"ученик, {where}: в «Уроке» сначала предметы", page.locator("[data-lsubj]").count() == 1)
    page.locator("[data-lsubj]").first.click(); settle(page)
    page.locator("#lesson [data-open-lesson]").first.click(); settle(page)
    check(f"ученик, {where}: урок открывается", page.locator("#lquiz").count() == 1)
    if page.locator("[data-lopt]").count():
        page.locator("[data-lopt]").nth(1).click(); settle(page)
        check(f"ученик, {where}: ответ на урок принят", "Верно" in page.locator("#lquiz").inner_text())
    check(f"ученик, {where}: «← Все уроки» возвращает к урокам предмета", page.locator("[data-lessons-back]").count() == 1)
    page.click("[data-lessons-back]"); settle(page)
    check(f"ученик, {where}: после «← Все уроки» — список уроков", page.locator("#lesson [data-open-lesson]").count() == 1)
    # Теория: предмет → тема → конспект
    open_section(page, "theory")
    check(f"ученик, {where}: в «Теории» сначала предметы", page.locator("[data-tsubj]").count() == 2)
    page.click("[data-tsubj='Алгебра']"); settle(page)
    check(f"ученик, {where}: темы только этого предмета", page.locator("#theory [data-topic]").count() == 1)
    page.locator("#theory [data-topic]").first.click(); settle(page)
    page.click("[data-tpane=summary]"); settle(page)
    check(f"ученик, {where}: конспект с формулами", page.locator("#theory .note math").count() >= 1)
    page.click("[data-topics-back]"); settle(page)
    check(f"ученик, {where}: «← Все темы» возвращает к темам предмета", page.locator("#theory [data-topic]").count() == 1)
    # Чат
    open_section(page, "chat")
    check(f"ученик, {where}: в чате выбор учителя", page.locator("[data-chatteacher]").count() == 1)
    # Профиль: код для родителя
    open_section(page, "profile")
    page.click("#pcodeget"); settle(page)
    check(f"ученик, {where}: код для родителя выдаётся", page.locator(".pcode").count() == 1)
    check(f"ученик, {where}: цепочки без ошибок", len(errors) == before, errors[before:])


def teacher_flows(page, where, errors):
    before = len(errors)
    open_section(page, "checking")
    check(f"учитель, {where}: «Проверка» начинается с предметов", page.locator("[data-csubj]").count() == 2)
    check(f"учитель, {where}: видно ответы, ждущие проверки", page.locator("[data-cjump]").count() >= 1)
    page.click("[data-csubj='Алгебра']"); settle(page)
    page.click("[data-ccls='9А']"); settle(page)
    page.locator("[data-chw]").first.click(); settle(page)
    check(f"учитель, {where}: открыт список класса", page.locator("[data-cstudent]").count() == 2)
    page.locator("[data-cstudent]:has(.tag:has-text('ждёт проверки'))").first.click(); settle(page)
    check(f"учитель, {where}: видна работа ученика", page.locator(".chk-answer").count() == 1)
    if page.locator("[data-raccept]").count():
        page.fill("[data-rcomment]", "Хорошо")
        page.click("[data-raccept]"); settle(page)
        check(f"учитель, {where}: ответ принят", page.locator("[data-raccept]").count() == 0)
    page.click("[data-crumb=root]"); settle(page)
    check(f"учитель, {where}: путь «Проверка ›» возвращает в начало", page.locator("[data-csubj]").count() == 2)
    # ДЗ: только форма и продление
    open_section(page, "homework")
    check(f"учитель, {where}: в ДЗ форма и продление срока, без старых заданий",
          page.locator("#hwadd").is_visible() and page.locator("#exbtn").count() == 1 and page.locator("#hwlist [data-hwcard]").count() == 0)
    # Урок: свой предмет
    open_section(page, "lesson")
    check(f"учитель, {where}: в «Уроке» выбор предмета", page.locator("#lsubjsel option").count() == 2)
    page.select_option("#lsubjsel", "Геометрия"); settle(page)
    check(f"учитель, {where}: у геометрии своих уроков нет", page.locator("#lesson [data-open-lesson]").count() == 0)
    page.select_option("#lsubjsel", "Алгебра"); settle(page)
    page.locator("#lesson [data-open-lesson]").first.click(); settle(page)
    page.click("[data-live]"); settle(page, 600)
    check(f"учитель, {where}: урок в реальном времени", page.locator(".live-task").count() == 3)
    page.click("[data-live-exit]"); settle(page)
    # Теория: предмет → тема → конспект
    open_section(page, "theory")
    check(f"учитель, {where}: в «Теории» выбор предмета и темы этого предмета", page.locator("#tsubjsel option").count() == 2
          and page.locator("#theory [data-topic]").count() == 1)
    page.locator("#theory [data-topic]").first.click(); settle(page)
    page.click("[data-tpane=summary]"); settle(page)
    check(f"учитель, {where}: редактор конспекта с панелями", page.locator("#theory .fmtbar").count() == 1 and page.locator("#theory .mathbar").count() == 2)
    # Журнал
    open_section(page, "gradebook")
    check(f"учитель, {where}: журнал — таблица", page.locator(".gb tbody tr").count() == 2)
    check(f"учитель, {where}: в журнале выбор предмета", page.locator("#gbsubj option").count() == 3)
    page.select_option("#gbsubj", "Геометрия"); settle(page)  # за прошедший месяц по геометрии ничего не было
    check(f"учитель, {where}: журнал по предмету без заданий — понятная пустая страница", page.locator(".gb").count() == 0
          and "заданий нет" in page.inner_text("#gradebook"))
    page.select_option("#gbsubj", "Алгебра"); settle(page)
    check(f"учитель, {where}: журнал по алгебре — урок алгебры", page.locator(".gb thead th").count() == 3)
    check(f"учитель, {where}: Excel выгружается по выбранному предмету",
          "subject=" in (page.get_attribute("a[download]", "href") or ""))
    page.select_option("#gbsubj", ""); settle(page)
    check(f"учитель, {where}: цепочки без ошибок", len(errors) == before, errors[before:])


def parent_flows(page, where, errors):
    before = len(errors)
    open_section(page, "home")
    check(f"родитель, {where}: видна успеваемость ребёнка", page.locator("#hgrid .tile").count() == 4 and "Петров Илья" in page.inner_text("#hgrid"))
    check(f"родитель, {where}: у ДЗ указан предмет", page.locator("#hgrid .tag.subj").count() >= 1)
    check(f"родитель, {where}: без ошибок", len(errors) == before, errors[before:])


try:
    with sync_playwright() as p:
        try:
            browser = p.chromium.launch()
        except PlaywrightError:
            print("ПРОПУЩЕНО: не установлен браузер для тестов. Выполните: playwright install chromium")
            print("Итого: 0 PASS, 0 FAIL (пропущено)")
            sys.exit(0)
        for where, size in VIEWPORTS:
            student = ("Петров", "Илья") if where == "компьютер" else ("Сидоров", "Олег")  # у каждого свои ответы
            for who, role, fields, flows in [
                ("ученик", "student", {"surname": student[0], "name": student[1], "cls": "9А", "pw": PW_S}, student_flows),
                ("учитель", "teacher", {"surname": "Иванова", "name": "Мария", "patronymic": "Петровна", "pw": PW_T}, teacher_flows),
                ("родитель", "parent", {"surname": "Петрова", "name": "Ольга", "pw": PW_P}, parent_flows),
            ]:
                ctx = browser.new_context(viewport=size)
                page = ctx.new_page()
                page.set_default_timeout(8000)
                errors = []
                watch(page, errors)
                try:
                    login(page, role, fields)
                    check(f"{who}, {where}: вход", True)
                    visit_all(page, who, where, errors)
                    flows(page, where, errors)
                except PlaywrightError as e:  # элемент не нашёлся или страница зависла — это тоже поломка
                    check(f"{who}, {where}: путь пройден до конца", False, str(e).splitlines()[0][:300])
                check(f"{who}, {where}: итог — ни одной ошибки JavaScript или сервера", not errors, errors[:5])
                ctx.close()
        browser.close()
finally:
    httpd.shutdown()

print(f"\nИтого: {passed} PASS, {failed} FAIL")
sys.exit(1 if failed else 0)
