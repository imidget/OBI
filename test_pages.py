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
import bell  # noqa: E402
import journal  # noqa: E402
import handin  # noqa: E402
import lessons  # noqa: E402
import notify  # noqa: E402
import parents  # noqa: E402
import server  # noqa: E402
import theory  # noqa: E402
from accounts import MOSCOW  # noqa: E402

server.accounts.check_class_code = lambda cls, code: None  # код класса проверяет test_roster.py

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
accounts.add_homework(t["id"], {"cls": "9А", "subject": "Алгебра", "title": "Степени дома",
                                "tasks": [{"q": "2 в кубе", "a": "8", "h": "Умножьте 2 на себя три раза", "s": "2·2·2 = 8"}, {"q": "3 в квадрате", "a": "9"}]})
accounts.add_homework(t["id"], {"cls": "9А", "subject": "Алгебра", "title": "Дроби", "due": day(3), "text": "Решите $\\frac{1}{2}+\\frac{1}{2}$",
                                "tasks": [{"q": "1+1", "a": "2"}, {"q": "2+2", "a": "4"}, {"q": "Объясните решение", "type": "text"}]})
accounts.add_homework(t["id"], {"cls": "9А", "subject": "Геометрия", "title": "Углы", "due": day(5), "tasks": [{"q": "Сумма углов треугольника", "a": "180"}]})
hw_ids = {h["title"]: h["id"] for h in accounts.list_homework("9А", with_answers=True)}
DUE_DROBI = day(3)
ilya_row = accounts.get_user(ilya["id"])
for row, text in ((ilya_row, "Сложили две половинки"), (accounts.get_user(oleg["id"]), "Половина и половина — целое")):
    for i, a in enumerate(("2", "4", text)):
        handin.save(row, hw_ids["Дроби"], i, a)
    handin.finish(row, hw_ids["Дроби"])
teacher_row = accounts.get_user(t["id"])
lessons.create(teacher_row, {"cls": "9А", "subject": "Алгебра", "title": "Проценты", "day": today.isoformat(), "questions": [
    {"type": "choice", "q": "50% от 80?", "options": ["20", "40"], "correct": 1},
    {"type": "number", "q": "10% от 50", "a": "5"}, {"type": "text", "q": "Где встречаются проценты?"}]})
topic = theory.create(teacher_row, "9А", "Степени", "Алгебра")
geo = theory.create(teacher_row, "9А", "Треугольники", "Геометрия")
theory.update(teacher_row, geo, {"summary": "Сумма углов — 180°"})
theory.update(teacher_row, topic, {"summary": "# Степени\n- $a^2$ — квадрат\n> Правило: $a^m \\cdot a^n = a^{m+n}$"})
code = parents.new_code(ilya_row)["code"]
mom = accounts.register("parent", {"surname": "Петрова", "name": "Ольга", "pw": PW_P, "code": code})
# уведомления в колокольчике: ученикам — новое ДЗ, учителю — ответ на проверку, родителю — оценка
bell.new_homework(hw_ids["Дроби"])
bell.submission(ilya_row, hw_ids["Дроби"])
bell.submission(accounts.get_user(oleg["id"]), hw_ids["Дроби"])
bell.add(mom["id"], "🎓", "Петров Илья: оценка 5 за ДЗ «Дроби».", {"go": "home"})

# ---------- Сайт на свободном порту ----------
httpd = make_server("127.0.0.1", 0, server.app, threaded=True)
threading.Thread(target=httpd.serve_forever, daemon=True).start()
URL = f"http://127.0.0.1:{httpd.server_port}/"

VIEWPORTS = [("компьютер", {"width": 1280, "height": 900}), ("телефон", {"width": 390, "height": 844})]


def watch(page, errors):
    """Ошибки JavaScript и ответы сервера 5xx; 404 своих файлов (js/*.js, style.css…) — тоже ошибка."""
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


def try_flow(page, where, card, wrong, right, already, shot, name):
    """Задача в «Работе над ошибками»: already — сколько ошибок уже было."""
    for n in range(already + 1, 6):
        page.fill(f"{card} [data-try-in]", wrong); page.click(f"{card} [data-try-go]"); settle(page)
        got = (page.locator(f"{card} [data-help=hint]").count(), page.locator(f"{card} [data-help=solution]").count())
        check(f"ученик, {where}: «Работа над ошибками», ошибка {n}", got == (int(n >= 3), int(n >= 5)), got)
    shot(name)
    page.fill(f"{card} [data-try-in]", right); page.click(f"{card} [data-try-go]"); settle(page)
    check(f"ученик, {where}: «Работа над ошибками» — верно", "Верно" in page.inner_text(card))


def student_flows(page, where, errors):
    before = len(errors)
    # ДЗ: предмет → задание → задачи → ответ
    open_section(page, "homework")
    check(f"ученик, {where}: в ДЗ сначала предметы", page.locator("[data-hwsubj]").count() == 2)
    page.click("[data-hwsubj='Алгебра']"); settle(page)
    check(f"ученик, {where}: после предмета — список заданий", page.locator("[data-hwopen]").count() == 2)
    page.click("[data-hwopen]:has-text('Степени дома')"); settle(page)
    shot = lambda name: page.screenshot(path=f"/tmp/tr_{where}_{name}.png", full_page=True) if os.getenv("SHOTS") else None  # noqa: E731
    card = page.locator("[data-hwcard]")
    check(f"ученик, {where}: задание открывается с задачами", card.locator("[data-ans]").count() == 2, "задание не открылось")
    check(f"ученик, {where}: «Завершить» закрыта, пока нет всех ответов", card.locator("[data-finish]").is_disabled() and "Осталось ответить: 2" in card.inner_text())
    card.locator("[data-ans]").nth(0).fill("6"); settle(page, 1000)
    check(f"ученик, {where}: ответ сохранился сам, без «верно/неверно»", "Ответ сохранён" in card.inner_text() and "еверно" not in card.inner_text())
    card.locator("[data-ans]").nth(1).fill("9"); settle(page, 1000)
    check(f"ученик, {where}: все ответы есть — «Завершить» открылась", card.locator("[data-finish]").is_enabled())
    shot("hw1")
    page.click("[data-hwback=subjects]"); page.click("[data-hwsubj='Алгебра']"); page.click("[data-hwopen]:has-text('Степени дома')"); settle(page)
    check(f"ученик, {where}: вернулся — ответы на месте", card.locator("[data-ans]").nth(0).input_value() == "6")
    card.locator("[data-ans]").nth(1).fill("09")
    page.once("dialog", lambda d: d.accept())
    card.locator("[data-ans]").nth(1).fill("9")   # сразу «Завершить», не дожидаясь сохранения
    card.locator("[data-finish]").click(); settle(page, 800)
    check(f"ученик, {where}: результат после «Завершить»", "Результат: 3 балла из 6" in card.inner_text() and "Верно заданий: 1 из 2" in card.inner_text(), card.inner_text())
    check(f"ученик, {where}: правильный ответ не показан", "Ваш ответ: 6" in card.inner_text() and "2·2·2" not in card.inner_text())
    shot("hw2")
    card.locator("[data-fav]").first.click(); settle(page)
    # Работа над ошибками: решать прямо здесь, подсказка после 3 ошибок, решение после 5
    card.locator("[data-go=review]").click(); settle(page)
    try_flow(page, where, "#review [data-try^='hw:']", "7", "8", 1, shot, "review")
    open_section(page, "review")
    check(f"ученик, {where}: решил — задача ушла из «Работы над ошибками»", page.locator("#review [data-try^='hw:']").count() == 0)
    open_section(page, "favs")
    check(f"ученик, {where}: в избранном задача решается на месте", page.locator("#favs [data-try^='hw:'] [data-try-go]").count() == 1)
    shot("favs")
    # Практика
    open_section(page, "practice")
    for n in range(1, 6):
        page.fill("#pin", str(n)); page.click("#pchk"); settle(page)
        got = (page.locator("#phelp [data-help=hint]").count(), page.locator("#phelp [data-help=solution]").count())
        check(f"ученик, {where}: практика, ошибка {n}", got == (int(n >= 3), int(n >= 5)) and f"Ошибок: {n}" in page.inner_text("#pres"), got)
    check(f"ученик, {where}: подсказка свёрнута, пока не нажмёшь", not page.locator("#phelp [data-help=hint] div").is_visible())
    page.click("#phelp [data-help=hint] summary"); page.click("#phelp [data-help=solution] summary"); settle(page)
    check(f"ученик, {where}: по нажатию раскрывается", page.locator("#phelp [data-help=hint] div").is_visible() and "= 15" in page.inner_text("#phelp"))
    shot("practice")
    page.click("#pnext"); settle(page)
    check(f"ученик, {where}: у другой задачи подсказки нет", page.locator("#phelp details").count() == 0 and page.inner_text("#pres") == "")
    page.click("#pprev"); settle(page)
    check(f"ученик, {where}: вернулся к задаче — подсказка и решение на месте", page.locator("#phelp details").count() == 2)
    page.fill("#pin", "15"); page.click("#pchk"); settle(page)
    check(f"ученик, {where}: практика решена", "Верно" in page.inner_text("#pres"))
    open_section(page, "homework")
    page.click("[data-hwsubj='Алгебра']"); page.click("[data-hwback=subjects]"); settle(page)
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
    quiz = page.locator("#lquiz")
    page.locator("[data-lopt]").nth(0).click(); settle(page)
    check(f"ученик, {where}: урок — ошибка, верный вариант не подсвечен", "Пока не то" in quiz.inner_text() and page.locator("[data-lopt].ok").count() == 0)
    page.locator("[data-lopt]").nth(1).click(); settle(page)
    check(f"ученик, {where}: урок — со второго раза верно", "Верно" in quiz.inner_text() and "+2 балла и 2 бонуса" in quiz.inner_text(), quiz.inner_text())
    page.click("[data-lnext]"); settle(page)
    for n in range(1, 6):
        page.fill("[data-lans]", "7"); page.click("[data-lsend]"); settle(page)
        got = (quiz.locator("[data-help=hint]").count(), "обратитесь к учителю" in quiz.inner_text())
        check(f"ученик, {where}: урок, ошибка {n}", got == (int(n >= 3), n >= 5), got)
    check(f"ученик, {where}: в уроке решения нет", quiz.locator("[data-help=solution]").count() == 0)
    shot("lesson")
    page.click("[data-lnext]"); settle(page)
    page.evaluate("""() => { const t = document.createElement('textarea'); t.id = 'src'; t.value = 'Готовый ответ из интернета'; document.body.appendChild(t); t.focus(); t.select() }""")
    page.keyboard.press("ControlOrMeta+c"); page.focus("[data-lans]"); page.keyboard.press("ControlOrMeta+v"); settle(page)
    check(f"ученик, {where}: чужой текст в развёрнутый ответ не вставляется", page.input_value("[data-lans]") == "" and "Вставить текст нельзя" in quiz.inner_text(), page.input_value("[data-lans]"))
    page.locator("[data-lans]").press_sequentially("В магазине "); page.keyboard.press("ControlOrMeta+a"); page.keyboard.press("ControlOrMeta+c")
    page.keyboard.press("End"); page.keyboard.press("ControlOrMeta+v")
    check(f"ученик, {where}: печатать и переставлять свой текст можно", page.input_value("[data-lans]") == "В магазине В магазине ", page.input_value("[data-lans]"))
    page.evaluate("document.getElementById('src').remove()")
    page.fill("[data-lans]", "В магазине"); page.click("[data-lsend]"); settle(page)
    page.click("[data-lnext]"); settle(page)
    check(f"ученик, {where}: итог урока 1 из 2, можно попробовать ещё", "Пока: 2 балла из 9 · верно 1 из 2" in quiz.inner_text() and "Ждут проверки учителя: 1" in quiz.inner_text() and quiz.locator("[data-lgo]").count() == 1, quiz.inner_text())
    shot("lesson2")
    quiz.locator("[data-lgo]").click(); settle(page)
    page.fill("[data-lans]", "5"); page.click("[data-lsend]"); settle(page)
    check(f"ученик, {where}: дорешал после 5 ошибок", "Верно" in quiz.inner_text() and "обратитесь" not in quiz.inner_text() and "+1 балл" in quiz.inner_text() and "бонус" not in quiz.inner_text(), quiz.inner_text())
    open_section(page, "gifts"); shot("gifts")
    check(f"ученик, {where}: в «Подарочках» — бонусы", "11 бонусов" in page.inner_text("#gifts"), page.inner_text("#gifts")[:200])
    open_section(page, "home"); shot("home")
    check(f"ученик, {where}: на главной — бонусы и баллы", "Бонусы" in page.inner_text("#home") and "+1 балл" in page.inner_text("#home"))
    open_section(page, "profile"); shot("profile")
    open_section(page, "lesson"); page.locator("[data-lsubj]").first.click(); settle(page); page.locator("#lesson [data-open-lesson]").first.click(); settle(page)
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
    page.evaluate("""addChatMessages([{id: 1, mine: true, text: '🎁 Я купил <img src=x onerror=window.bad=1> 🔥', created: '2026-12-26T10:00:00'}])"""); settle(page)
    last = page.locator("#msgs .msg").last
    check(f"ученик, {where}: в чате пометка — иконкой, HTML из сообщения не выполняется", last.locator(".ic-gift").count() == 1 and last.locator("img").count() == 0
          and "<img" in last.inner_text() and "🔥" in last.inner_text() and page.evaluate("window.bad") is None, last.inner_html())
    check(f"ученик, {where}: в чате выбор учителя", page.locator("[data-chatteacher]").count() == 1)
    # Профиль: код для родителя
    open_section(page, "profile")
    page.click("#pcodeget"); settle(page)
    check(f"ученик, {where}: код для родителя выдаётся", page.locator(".pcode").count() == 1)
    check(f"ученик, {where}: цепочки без ошибок", len(errors) == before, errors[before:])


def points_flows(page, where, errors):
    """Учитель назначает баллы за развёрнутый ответ при создании ДЗ и урока и ставит их при проверке."""
    before = len(errors)
    shot = lambda name: page.screenshot(path=f"/tmp/tr_{where}_{name}.png", full_page=True) if os.getenv("SHOTS") else None  # noqa: E731
    open_section(page, "lesson")
    page.locator("[data-lwho]").first.click(); settle(page)
    row = page.locator("[data-lrev]").first
    row.locator("[data-lrpts]").fill("7"); row.locator("[data-lrgo]").click(); settle(page)
    check(f"учитель, {where}: урок — больше назначенного нельзя", "от 0 до 3" in row.inner_text(), row.inner_text())
    row.locator("[data-lrpts]").fill("2"); row.locator("[data-lrgo]").click(); settle(page)
    check(f"учитель, {where}: урок — баллы за развёрнутый ответ поставлены", "Сохранено" in row.inner_text(), row.inner_text())
    shot("who")
    page.locator("#lnew summary").first.click() if page.locator("#lnew[open]").count() == 0 else None
    page.fill("#ltitle", "Баллы " + where); page.click("#laddq"); settle(page)
    block = page.locator("#lqs [data-q]").last
    block.locator("[data-qtext]").fill("Почему?"); block.locator("[data-qtype]").select_option("text")
    check(f"учитель, {where}: у развёрнутого ответа есть поле «баллы», подсказки нет", block.locator("[data-qpts]").is_visible() and not block.locator("[data-qh]").is_visible())
    block.locator("[data-qpts]").fill("12"); shot("newlesson")
    page.click("#lsave"); settle(page)
    got = page.evaluate("async t => { const l = (await api('/api/lessons?cls=9А')).lessons.find(x => x.title == t); if (!l) return null; const q = (await api('/api/lessons/' + l.id)).lesson.questions[0].pts; await api('/api/lessons/' + l.id, 'DELETE', {}); return q }", "Баллы " + where)
    check(f"учитель, {where}: урок сохранён с 12 баллами", got == 12, got)
    open_section(page, "homework")
    page.locator("#hwform summary").first.click()
    check(f"учитель, {where}: поле «баллы» скрыто, пока не отмечен развёрнутый ответ", not page.locator("#hwcpts").is_visible())
    page.fill("#hwcq", "Сочинение"); page.check("#hwctext")
    page.fill("#hwcpts", "15"); page.click("#hwcadd"); settle(page)
    page.locator("#hwbank input").first.check()
    check(f"учитель, {where}: максимум за ДЗ — 3 + 15 = 18", "18 баллов" in page.inner_text("#hwmax") and "Из банка: 1 · своих заданий: 1 · всего: 2" in page.inner_text("#hwmax"), page.inner_text("#hwmax"))
    check(f"учитель, {where}: итог стоит прямо перед кнопкой", page.evaluate("hwmax.nextElementSibling === hwadd"))
    page.fill("#hwt", "Баллы " + where); shot("newhw")
    page.click("#hwadd"); settle(page, 600)
    check(f"учитель, {where}: ДЗ создано — итог и свои задания очищены", "не выбраны" in page.inner_text("#hwmax") and "Сочинение" not in page.inner_text("#hwbank"), page.inner_text("#hwmax"))
    got = page.evaluate("async t => { const h = (await api('/api/homework?cls=9А')).homework.find(x => x.title == t); if (!h) return null; await api('/api/homework/' + h.id, 'DELETE', {}); return h.tasks.map(k => k.pts || 3) }", "Баллы " + where)
    with accounts.connect() as conn:  # пробное ДЗ удалено — уведомления о нём следующей проверке не нужны
        conn.execute("DELETE FROM notifications WHERE text LIKE ?", (f"%Баллы {where}%",))
    check(f"учитель, {where}: ДЗ сохранено с баллами", got == [3, 15], got or page.inner_text("#hwerr"))
    check(f"учитель, {where}: баллы — без ошибок", len(errors) == before, errors[before:])


def roster_flows(page, where, errors):
    """Код класса и список из Excel: файл → проверка → аккаунты → листок для печати."""
    from openpyxl import Workbook
    before = len(errors)
    surname = "Зуев" if where == "компьютер" else "Юдин"
    book = Workbook()
    for row in (["Фамилия", "Имя"], [surname, "Лев"], [surname + "а", "Ева"]):
        book.active.append(row)
    path = os.path.join(TMP, f"{surname}.xlsx")
    book.save(path)
    open_section(page, "students")
    page.click("[data-studcls='9Б']"); settle(page)
    check(f"учитель, {where}: виден код класса", len(page.inner_text("#classcode")) == 9)
    page.set_input_files("#rosterfile", path); settle(page)
    page.wait_for_selector("#rostercreate")
    check(f"учитель, {where}: список прочитан", page.locator("[data-rrow]:checked").count() == 2)
    page.locator("[data-rrow]").nth(1).uncheck()
    check(f"учитель, {where}: снятый с галочки не считается", "(1)" in page.inner_text("#rostercreate"))
    page.click("#rostercreate"); page.wait_for_selector("#rosterprint")
    check(f"учитель, {where}: аккаунт создан, пароль показан", surname in page.inner_text("#rosterlist") and page.locator("#rosterlist td").count() == 3)
    check(f"учитель, {where}: новый ученик появился в списке", page.locator("#slist [data-reset]").count() >= 1)
    page.evaluate("window.print = () => { window.printed = document.querySelectorAll('#printcards .pcard').length }")
    page.click("#rosterprint")
    check(f"учитель, {where}: листок для печати собран", page.evaluate("window.printed") == 1)
    page.evaluate("window.dispatchEvent(new Event('afterprint'))")
    check(f"учитель, {where}: после печати страница обычная", page.locator("#printcards").count() == 0 and page.is_visible("#rosterbox"))
    check(f"учитель, {where}: страница не уезжает вбок", page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1"))
    check(f"учитель, {where}: код и список — без ошибок", len(errors) == before, errors[before:])


def approval_flows(page, where, errors):
    """Новый класс ждёт подтверждения; у чужих заданий, уроков и тем нет кнопок «Удалить» и «Изменить»."""
    before = len(errors)
    open_section(page, "students")
    page.select_option("#addnum", "11"); page.select_option("#addlet", "Г")
    page.click("#addcls"); page.wait_for_selector("[data-waitcls]")
    check(f"учитель, {where}: новый класс ждёт подтверждения", "Ждёт подтверждения" in page.inner_text("[data-waitcls]") and page.locator("[data-studcls='11Г']").count() == 0)
    page.click("[data-rmwait]"); settle(page)
    check(f"учитель, {where}: заявку можно отменить", page.locator("[data-waitcls]").count() == 0)
    own = page.evaluate("async () => { const l = (await api('/api/lessons?cls=9А')).lessons, t = (await api('/api/topics?cls=9А')).topics; return [l.every(x => x.can_edit), t.every(x => x.can_edit)] }")
    check(f"учитель, {where}: свои уроки и темы можно менять", own == [True, True], own)
    lessonsel = page.evaluate("""async () => {
      const real = api;
      api = async (...a) => { const r = await real(...a); const strip = x => { x.can_edit = false; return x };
        (r.lessons || []).forEach(strip); (r.topics || []).forEach(strip); if (r.hw) { strip(r.hw); r.hw.author = 'Ли Анна' } return r };
      try {
        go('lesson'); await new Promise(f => setTimeout(f, 500));
        const a = lessonSection.querySelectorAll('[data-ldel]').length;
        go('theory'); await new Promise(f => setTimeout(f, 500));
        const b = theorySection.querySelectorAll('[data-tdel]').length, t = theorySection.querySelector('[data-topic]');
        t.click(); await new Promise(f => setTimeout(f, 500));
        theorySection.querySelector('[data-tpane=summary]').click(); await new Promise(f => setTimeout(f, 500));
        return [a, b, theorySection.querySelectorAll('textarea').length, theorySection.innerText.includes('создал другой учитель')];
      } finally { api = real }
    }""")
    check(f"учитель, {where}: у чужих уроков и тем нет «Удалить», тема только для чтения", lessonsel == [0, 0, 0, True], lessonsel)
    check(f"учитель, {where}: подтверждение классов — без ошибок", len(errors) == before, errors[before:])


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
        page.fill("[data-rpts]", "9"); page.click("[data-raccept]"); settle(page)
        check(f"учитель, {where}: больше назначенных баллов поставить нельзя", "от 0 до 3" in page.inner_text("#checking") and page.locator("[data-raccept]").count() == 1)
        page.fill("[data-rpts]", "2")
        page.screenshot(path=f"/tmp/tr_{where}_review_t.png", full_page=True) if os.getenv("SHOTS") else None
        page.click("[data-raccept]"); settle(page)
        check(f"учитель, {where}: ответ принят", page.locator("[data-raccept]").count() == 0)
    # оценка ученику: ставим 5, она видна кружком
    page.click("[data-cgrade='5']"); settle(page)
    page.screenshot(path=f"/tmp/gr_{where}_work.png", full_page=True) if os.getenv("SHOTS") else None
    check(f"учитель, {where}: учитель ставит оценку", page.locator(".chk-grade .grade.g5").count() == 1)
    page.click("[data-crumb=hw]"); settle(page)
    page.screenshot(path=f"/tmp/gr_{where}_list.png", full_page=True) if os.getenv("SHOTS") else None
    check(f"учитель, {where}: оценка видна в списке класса", page.locator("[data-cstudent] .grade.g5").count() >= 1)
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
    # Настройки: пороги оценок
    open_section(page, "settings")
    page.screenshot(path=f"/tmp/gr_{where}_settings.png", full_page=True) if os.getenv("SHOTS") else None
    check(f"учитель, {where}: в настройках пороги оценок", page.locator("#scalecard [data-sc]").count() == 3)
    # Журнал
    open_section(page, "gradebook")
    check(f"учитель, {where}: журнал — таблица", page.locator(".gb tbody tr").count() == 2)
    check(f"учитель, {where}: в журнале выбор предмета", page.locator("#gbsubj option").count() == 3)
    page.select_option("#gbsubj", "Геометрия"); settle(page)  # за прошедший месяц по геометрии ничего не было
    check(f"учитель, {where}: журнал по предмету без заданий — понятная пустая страница", page.locator(".gb").count() == 0
          and "заданий нет" in page.inner_text("#gradebook"))
    page.select_option("#gbsubj", "Алгебра"); settle(page)
    check(f"учитель, {where}: журнал по алгебре — урок и ДЗ алгебры (и столбцы «Итого», «Ср. оценка»)", page.locator(".gb thead th").count() == 5)
    check(f"учитель, {where}: Excel выгружается по выбранному предмету",
          "subject=" in (page.get_attribute("a[download]", "href") or ""))
    page.select_option("#gbsubj", ""); settle(page)
    check(f"учитель, {where}: цепочки без ошибок", len(errors) == before, errors[before:])


def inside(box, size):
    return box and box["x"] >= 0 and box["y"] >= 0 and box["x"] + box["width"] <= size["width"] + 1


def calendar_flows(page, who, where, errors):
    """Календарь: сетка месяца, день со сроком «Дроби», переход к заданию."""
    before = len(errors)
    open_section(page, "calendar")
    day = DUE_DROBI
    if not page.locator(f"[data-calday='{day}']").count():  # срок в следующем месяце
        page.click("[data-calnav='1']"); settle(page)
    cells = page.locator("#calendar [data-calday]").count()
    check(f"{who}, {where}: календарь — все дни месяца", 28 <= cells <= 31, cells)
    check(f"{who}, {where}: календарь не уезжает вбок", no_sideways(page))
    page.click(f"[data-calday='{day}']"); settle(page)
    check(f"{who}, {where}: в дне срока — ДЗ «Дроби»", "Дроби" in page.inner_text("#calday"))
    check(f"{who}, {where}: есть файл для календаря телефона", page.locator("#calendar a[download][href*='calendar.ics']").count() == 1)
    if who == "ученик":
        page.locator("#calday [data-calhw]").first.click(); settle(page)
        check(f"ученик, {where}: из календаря открывается задание", page.locator("#homework.on [data-hwcard]").count() == 1)
    elif who == "учитель":
        page.select_option("#calcls", "9Б"); settle(page)
        check(f"учитель, {where}: фильтр по классу — у 9Б заданий нет", "Дроби" not in page.inner_text("#calendar"))
        page.select_option("#calcls", ""); settle(page)
        page.click(f"[data-calday='{day}']"); settle(page)
        page.locator("#calday [data-calhw]").first.click(); settle(page)
        check(f"учитель, {where}: из календаря — список класса в «Проверке»", page.locator("#checking.on [data-cstudent]").count() == 2)
    else:
        check(f"родитель, {where}: родитель только смотрит — задания не открываются", page.locator("#calday [data-calhw]").count() == 0)
    page.screenshot(path=f"/tmp/cal_{who}_{where}.png", full_page=True) if os.getenv("SHOTS") else None
    check(f"{who}, {where}: календарь без ошибок", len(errors) == before, errors[before:])


def bell_flows(page, who, where, errors, size):
    """Колокольчик: виден, не налезает на ☰, список открывается, уведомление ведёт в нужное место."""
    before = len(errors)
    open_section(page, "home")
    btn = page.locator("#bellbtn")
    check(f"{who}, {where}: колокольчик виден", btn.is_visible())
    box = btn.bounding_box()
    check(f"{who}, {where}: колокольчик в пределах экрана", inside(box, size), box)
    if page.locator("#menubtn").is_visible():
        mb = page.locator("#menubtn").bounding_box()
        check(f"{who}, {where}: колокольчик не налезает на кнопку меню", box["x"] > mb["x"] + mb["width"])
    title = page.locator("#home h1").bounding_box()
    check(f"{who}, {where}: колокольчик не закрывает заголовок", title["x"] + 60 < box["x"] or title["y"] + title["height"] < box["y"])
    btn.click(); settle(page)
    check(f"{who}, {where}: список уведомлений открывается", page.locator("#bellpanel").is_visible()
          and page.locator("#bellpanel [data-bell]").count() >= 1)
    check(f"{who}, {where}: список уведомлений в пределах экрана", inside(page.locator("#bellpanel").bounding_box(), size))
    page.screenshot(path=f"/tmp/bell_{who}_{where}.png") if os.getenv("SHOTS") else None
    if who == "ученик":
        page.locator("#bellpanel [data-bell]:has-text('Новое домашнее задание')").first.click(); settle(page)
        check(f"ученик, {where}: уведомление о ДЗ открывает само задание",
              page.locator("#homework.on [data-hwcard]").count() == 1 and page.locator("#bellpanel").is_hidden())
        check(f"ученик, {where}: прочитанное уведомление больше не считается",
              page.evaluate("fetch('/api/notifications').then(r => r.json()).then(j => j.items.find(x => x.text.includes('Новое домашнее')).read)"))
    elif who == "учитель":
        item = page.locator("#bellpanel [data-bell]:has-text('Ответы на проверку')").first
        check(f"учитель, {where}: два ответа по одному ДЗ — одно уведомление «ждут 2 учеников»", "ждут 2 учеников" in item.inner_text())
        item.click(); settle(page)
        check(f"учитель, {where}: уведомление открывает это ДЗ в «Проверке» со списком класса",
              page.locator("#checking.on [data-cstudent]").count() == 2)
    else:
        page.keyboard.press("Escape"); settle(page)
        check(f"родитель, {where}: Esc закрывает список", page.locator("#bellpanel").is_hidden())
        btn.click(); settle(page)
        if page.locator("#bellall").is_visible():
            page.click("#bellall"); settle(page)
        check(f"родитель, {where}: «Прочитать все» — красный счётчик пропадает", page.locator("#bellbtn .badge").is_hidden())
        page.mouse.click(5, size["height"] - 120); settle(page)
        check(f"родитель, {where}: нажатие мимо закрывает список", page.locator("#bellpanel").is_hidden())
    check(f"{who}, {where}: колокольчик без ошибок", len(errors) == before, errors[before:])


def parent_flows(page, where, errors):
    before = len(errors)
    open_section(page, "home")
    check(f"родитель, {where}: видна успеваемость ребёнка", page.locator("#hgrid .tile").count() == 4 and "Петров Илья" in page.inner_text("#hgrid"))
    check(f"родитель, {where}: у ДЗ указан предмет", page.locator("#hgrid .tag.subj").count() >= 1)
    page.screenshot(path=f"/tmp/gr_{where}_parent.png", full_page=True) if os.getenv("SHOTS") else None
    check(f"родитель, {where}: видна оценка, поставленная учителем", page.locator("#hgrid .grade.g5").count() >= 1)
    check(f"родитель, {where}: без ошибок", len(errors) == before, errors[before:])


try:
    with sync_playwright() as p:
        try:
            browser = p.chromium.launch()
        except PlaywrightError:
            print("ПРОПУЩЕНО: не установлен браузер для тестов. Выполните: playwright install chromium")
            print("Итого: 0 PASS, 0 FAIL (пропущено)")
            sys.exit(0)
        page = browser.new_page()
        page.goto(URL)
        page.click("[data-m='reg']")
        check("регистрация ученика: есть поле «Код класса»", page.locator("#f_code").count() == 1 and "Код класса" in page.inner_text("#afields"))
        page.click("[data-m='login']")
        check("вход ученика: код не спрашивают", page.locator("#f_code").count() == 0)
        page.close()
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
                    calendar_flows(page, who, where, errors)
                    bell_flows(page, who, where, errors, size)
                    if role == "teacher":
                        points_flows(page, where, errors)
                        roster_flows(page, where, errors)
                        approval_flows(page, where, errors)
                except PlaywrightError as e:  # элемент не нашёлся или страница зависла — это тоже поломка
                    check(f"{who}, {where}: путь пройден до конца", False, str(e).splitlines()[0][:300])
                check(f"{who}, {where}: итог — ни одной ошибки JavaScript или сервера", not errors, errors[:5])
                ctx.close()
        browser.close()
finally:
    httpd.shutdown()

print(f"\nИтого: {passed} PASS, {failed} FAIL")
sys.exit(1 if failed else 0)
