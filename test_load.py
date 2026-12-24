"""Проверка: медленные ответы GigaChat не останавливают сайт. python test_load.py

Запускает настоящий сервер (настройки из serve.py) на временной базе. Вместо GigaChat — «поддельный»,
который думает 3 секунды. Настоящие данные и GigaChat не используются.
"""

import os
import socket
import tempfile
import threading
import time
from concurrent.futures import ThreadPoolExecutor

tmp = tempfile.mkdtemp()
with socket.socket() as s:      # свободный порт
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
os.environ.update(DB_FILE=os.path.join(tmp, "test.db"), OPERATOR_PASSWORD="test-password-123", FLASK_SECRET_KEY="x" * 32,
                  GIGACHAT_SCOPE="GIGACHAT_API_PERS", GIGACHAT_PARALLEL="2", THREADS="16", CONNECTIONS="500", HOST="127.0.0.1",
                  PORT=str(port), TELEGRAM_BOT_TOKEN="", LIMIT_CHAT_PER_IP_MIN="1000", BEHIND_PROXY="0", PRODUCTION="0")

import logging  # noqa: E402

import requests  # noqa: E402
from waitress import serve  # noqa: E402

import journal  # noqa: E402
import llm  # noqa: E402
import serve as site  # noqa: E402

journal.LOG_FILE = os.path.join(tmp, "journal.jsonl")
logging.getLogger("waitress").setLevel(logging.CRITICAL)
passed = failed = 0


def check(name, ok, detail=""):
    global passed, failed
    ok = bool(ok)
    passed += ok
    failed += not ok
    print("PASS" if ok else "FAIL", name, "" if ok else f"\n     {detail}")


# Сколько вопросов одновременно — по типу ключа
def parallel(scope, value=""):
    old = llm.SCOPE
    llm.SCOPE, os.environ["GIGACHAT_PARALLEL"] = scope, value
    try:
        return llm._parallel()
    finally:
        llm.SCOPE = old


check("ключ физлица — 1 вопрос одновременно", parallel("GIGACHAT_API_PERS") == 1)
check("ключ юрлица — 8", parallel("GIGACHAT_API_B2B") == 8)
check("можно задать своё число", parallel("GIGACHAT_API_PERS", "3") == 3)
check("странное значение не ломает запуск", parallel("GIGACHAT_API_PERS", "abc") == 1 and parallel("GIGACHAT_API_PERS", "0") == 1)

now = most = 0
lock = threading.Lock()


def slow_answer(system_prompt, user_message, timeout):
    global now, most
    with lock:
        now += 1
        most = max(most, now)
    try:
        time.sleep(3)
        if "сбой" in user_message:
            raise llm.LLMError("проверка сбоя")
        return "Ответ нейросети."
    finally:
        with lock:
            now -= 1


llm._ask_once = slow_answer
site.prepare()
threading.Thread(target=lambda: serve(site.app, **site.options()), daemon=True).start()
URL = f"http://127.0.0.1:{port}"
for _ in range(50):
    try:
        requests.get(URL + "/health", timeout=1)
        break
    except requests.RequestException:
        time.sleep(0.1)

count = iter(range(10 ** 6))


def ask(text):
    start = time.time()
    r = requests.post(URL + "/api/chat", json={"message": text, "session_id": f"load-{next(count):06d}"}, timeout=30)
    return r.status_code, r.json()["reply"], time.time() - start


def page():
    start = time.time()
    code = requests.get(URL + "/", timeout=30).status_code
    return code, time.time() - start


HARD = "какая сегодня погода в городе"   # в базе знаний такого нет — бот спрашивает нейросеть
KNOWN = "объясни как считаются баллы за дз"
check("один вопрос — отвечает нейросеть", ask(HARD)[1] == "Ответ нейросети.")

with ThreadPoolExecutor(40) as pool:
    crowd = [pool.submit(ask, HARD) for _ in range(20)]
    time.sleep(0.7)
    pages = [f.result() for f in [pool.submit(page) for _ in range(10)]]
    danger = ask("меня травят в классе и угрожают")
    known = ask(KNOWN)
    crowd = [f.result() for f in crowd]
answered = [r for r in crowd if r[1] == "Ответ нейросети."]
busy = [r for r in crowd if "много вопросов" in r[1]]
check("20 вопросов сразу: сайт открывается без задержки", all(c == 200 and t < 1 for c, t in pages), pages)
check("нейросеть получает не больше 2 вопросов одновременно", most == 2, most)
check("каждый получил ответ: от нейросети или «много вопросов»", len(answered) + len(busy) == 20 and len(answered) >= 2 and busy,
      [r[1][:60] for r in crowd])
check("большинству отказ приходит сразу", sum(t < 1.5 for _, _, t in busy) >= 15, [round(t, 1) for _, _, t in busy])
check("никто не ждал дольше 15 секунд", max(t for _, _, t in crowd) < 15)
check("в отказе сказано, что делать, если дело срочное", "Чат с преподавателем" in busy[0][1])
check("о травле бот передаёт человеку сразу, даже когда занят", danger[2] < 1 and "много вопросов" not in danger[1] and "номер" in danger[1].lower(), danger)
check("вопрос из базы знаний получает ответ, даже когда занят", known[2] < 1 and "10 баллов" in known[1], known)

for _ in range(3):
    ask("сбой: какая погода в городе")
check("после сбоев очередь освобождается", ask(HARD)[1] == "Ответ нейросети.")
check("в журнале видно, что вопросов было много", any("Много вопросов" in e["activity"] for e in journal.read_journal()))

held = []
for _ in range(150):
    c = socket.create_connection(("127.0.0.1", port), timeout=5)
    held.append(c)
check("150 подключённых браузеров — сайт работает", page()[0] == 200)
for c in held:
    c.close()

print(f"\nИтого: {passed} PASS, {failed} FAIL", flush=True)   # os._exit сам ничего не допечатывает
os._exit(1 if failed else 0)
