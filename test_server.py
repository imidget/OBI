"""Проверка сервера: лимиты, защита панели, база обращений. Запуск: python test_server.py

Работает на отдельной временной базе, настоящие обращения не трогает.
Нейросеть не нужна: проверяются сообщения, на которые бот отвечает без неё.
"""

import os
import tempfile

os.environ["DB_FILE"] = os.path.join(tempfile.mkdtemp(), "test.db")  # временная база
os.environ["OPERATOR_PASSWORD"] = "test-password-123"
os.environ["LIMIT_CHAT_PER_SESSION_MIN"] = "10"

import server  # noqa: E402
from tickets import create_ticket, list_tickets, get_replies  # noqa: E402

client = server.app.test_client()
passed = failed = 0


def check(name, ok, detail=""):
    global passed, failed
    passed += ok
    failed += not ok
    print("PASS" if ok else "FAIL", name, "" if ok else f"\n     {detail}")


def chat(text, session_id="test-session-1", ip="10.0.0.1"):
    return client.post("/api/chat", json={"message": text, "session_id": session_id},
                       environ_base={"REMOTE_ADDR": ip})


# 1. Обычный ответ и заголовки безопасности
r = chat("😘")
check("чат отвечает", r.status_code == 200 and "словами" in r.get_json()["reply"], r.data)
check("заголовок nosniff", r.headers.get("X-Content-Type-Options") == "nosniff")
check("/health", client.get("/health").get_json() == {"status": "ok"})

# 2. Лимит: 10 сообщений в минуту из одного чата
codes = [chat("👍", session_id="spam-session").status_code for _ in range(12)]
check("11-е сообщение из одного чата отклонено", codes[:10] == [200] * 10 and codes[10] == 429, codes)
r = chat("👍", session_id="spam-session")
check("отказ понятен ученику", "слишком часто" in r.get_json()["reply"], r.get_json())
check("другой чат с того же адреса работает", chat("👍", session_id="other-session").status_code == 200)

# 3. Слишком большой запрос
r = client.post("/api/chat", data="x" * 20000, content_type="application/json")
check("запрос больше 16 КБ отклонён", r.status_code == 413, r.status_code)

# 4. Неправильный номер сессии не ломает сервер
r = client.post("/api/chat", json={"message": "😘", "session_id": "<script>"})
check("странный номер сессии — просто игнорируется", r.status_code == 200, r.status_code)

# 5. Панель сотрудника: CSRF и подбор пароля
login_page = client.get("/operator")
check("панель без входа показывает форму", "password" in login_page.get_data(as_text=True))
check("панель нельзя встроить в чужой сайт", login_page.headers.get("X-Frame-Options") == "DENY")
r = client.post("/operator/login", data={"password": "test-password-123"})
check("форма без CSRF-токена отклонена", r.status_code == 400, r.status_code)

import re  # noqa: E402
token = re.search(r'name="csrf" value="([^"]+)"', login_page.get_data(as_text=True)).group(1)
attacker = server.app.test_client()
attacker.get("/operator")  # своя сессия и свой токен
with attacker.session_transaction() as s:
    attacker_token = s["csrf"]
codes = [attacker.post("/operator/login", data={"password": f"wrong{i}", "csrf": attacker_token},
                       environ_base={"REMOTE_ADDR": "10.9.9.9"}).status_code for i in range(6)]
check("после 5 неверных паролей вход закрыт", codes[:5] == [401] * 5 and codes[5] == 429, codes)
r = attacker.post("/operator/login", data={"password": "test-password-123", "csrf": attacker_token},
                  environ_base={"REMOTE_ADDR": "10.9.9.9"})
check("даже верный пароль не принят, пока вход закрыт", r.status_code == 429, r.status_code)

r = client.post("/operator/login", data={"password": "test-password-123", "csrf": token})
check("сотрудник входит с правильным паролем", r.status_code == 302, r.status_code)

# 6. Обращения в базе: создание, ответ сотрудника, ответ доходит до виджета
create_ticket("abcdef12", "жалоба", "служба поддержки", "Не открывается курс")
page = client.get("/operator").get_data(as_text=True)
check("обращение видно в панели", "Не открывается курс" in page)
token = re.search(r'name="csrf" value="([^"]+)"', page).group(1)
client.post("/operator/reply", data={"case_id": "abcdef12", "reply": "Уже починили!", "csrf": token})
check("ответ сотрудника сохранён", get_replies(["abcdef12"]) == {"abcdef12": "Уже починили!"})
check("виджет получает ответ", client.get("/api/replies?ids=abcdef12").get_json()["replies"] == {"abcdef12": "Уже починили!"})
check("обращение закрыто", [t["status"] for t in list_tickets() if t["case_id"] == "abcdef12"] == ["закрыто"])

# 7. Оценки 👍/👎 и страница качества
r = chat("какая погода завтра?", session_id="rate-session-1", ip="10.0.0.7").get_json()
check("под ответом можно поставить оценку", r.get("can_rate") is True, r)
case = r["case_id"]
fb = client.post("/api/feedback", json={"case_id": case, "rating": -1}).get_json()
check("оценка сохранена", fb == {"ok": True}, fb)
check("неверная оценка отклонена",
      client.post("/api/feedback", json={"case_id": case, "rating": 5}).status_code == 400)
check("оценка чужого несуществующего ответа не проходит",
      client.post("/api/feedback", json={"case_id": "00000000", "rating": 1}).get_json() == {"ok": False})
chat("какая погода завтра", session_id="rate-session-2", ip="10.0.0.7")
r_mat = chat("бля", session_id="rate-session-3", ip="10.0.0.7").get_json()
check("на ответ про мат оценку не просим", r_mat.get("can_rate") is False, r_mat)
page = client.get("/operator/quality").get_data(as_text=True)
check("страница качества: вопрос с 👎 виден", "какая погода завтра?" in page and "Ответы с оценкой" in page)
check("страница качества: одинаковые вопросы сгруппированы", "<td>2</td>" in page, page[page.find("Чего нет"):][:600])
check("страница качества закрыта без входа",
      server.app.test_client().get("/operator/quality").status_code == 302)

print(f"\nИтого: {passed} PASS, {failed} FAIL")
