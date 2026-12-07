import hmac
import os
import re
import secrets

from dotenv import load_dotenv
from flask import (Flask, request, jsonify, send_from_directory, session,
                   redirect, render_template)

from agent import handle_message
from journal import log_event
from tickets import (list_tickets, set_status, set_reply, get_replies,
                     STATUSES, IN_PROGRESS, CLOSED)

load_dotenv()

app = Flask(__name__, static_folder="web", static_url_path="")
# Секретный ключ подписывает cookie сессии, чтобы её нельзя было подделать.
# Если его нет в .env, создаём случайный (тогда после перезапуска сервера придётся войти заново).
app.secret_key = os.getenv("FLASK_SECRET_KEY") or secrets.token_hex(32)
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"  # защита от запросов с чужих сайтов

OPERATOR_PASSWORD = os.getenv("OPERATOR_PASSWORD")  # пароль сотрудника, хранится в .env


@app.route("/")
def index():
    return send_from_directory("web", "index.html")


@app.route("/api/chat", methods=["POST"])
def chat():
    data = request.get_json(silent=True) or {}
    message = data.get("message", "")
    if not isinstance(message, str):
        message = ""  # защита от запроса, где вместо текста пришло что-то другое
    result = handle_message(message)  # агент решает, что ответить
    return jsonify({
        "reply": result["reply"],
        "case_id": result["case_id"],
        "handed_off": result["handoff_to"] is not None,  # виджет будет ждать ответ сотрудника
    })


CASE_ID_PATTERN = re.compile(r"^[0-9a-f]{8}$")  # номер обращения: 8 символов 0–9 и a–f


@app.route("/api/replies")
def replies():
    """Виджет спрашивает: есть ли ответы сотрудника по этим обращениям? (?ids=номер1,номер2)"""
    ids = request.args.get("ids", "").split(",")
    ids = [i for i in ids if CASE_ID_PATTERN.match(i)][:20]  # только правильные номера, не больше 20
    return jsonify({"replies": get_replies(ids)})


# ---------- Панель сотрудника ----------

@app.route("/operator")
def operator():
    """Страница сотрудника: форма входа или список обращений."""
    if not OPERATOR_PASSWORD:
        return "Панель отключена: в файле .env не задан OPERATOR_PASSWORD.", 503
    if not session.get("operator"):
        return render_template("login.html", error=None)

    tickets = list_tickets()
    counts = {status: sum(t["status"] == status for t in tickets) for status in STATUSES}
    return render_template("operator.html", tickets=tickets, counts=counts,
                           IN_PROGRESS=IN_PROGRESS, CLOSED=CLOSED)


@app.route("/operator/login", methods=["POST"])
def operator_login():
    """Проверка пароля сотрудника."""
    password = request.form.get("password", "")
    # compare_digest сравнивает строки за одинаковое время — так пароль нельзя подобрать по скорости ответа
    if OPERATOR_PASSWORD and hmac.compare_digest(password, OPERATOR_PASSWORD):
        session["operator"] = True
        return redirect("/operator")
    return render_template("login.html", error="Неверный пароль"), 401


@app.route("/operator/logout", methods=["POST"])
def operator_logout():
    session.clear()
    return redirect("/operator")


@app.route("/operator/status", methods=["POST"])
def operator_status():
    """Сотрудник меняет статус обращения: «в работе» или «закрыто»."""
    if not session.get("operator"):
        return redirect("/operator")
    case_id = request.form.get("case_id", "")
    status = request.form.get("status", "")
    if set_status(case_id, status):
        # Шаг процесса для журнала и анализа: сколько обращение ждало сотрудника
        activity = "Взято в работу" if status == IN_PROGRESS else "Обращение закрыто"
        log_event(case_id, activity)
    return redirect("/operator")


@app.route("/operator/reply", methods=["POST"])
def operator_reply():
    """Сотрудник отвечает на обращение: ответ уйдёт ученику в виджет, обращение закрывается."""
    if not session.get("operator"):
        return redirect("/operator")
    case_id = request.form.get("case_id", "")
    if set_reply(case_id, request.form.get("reply", "")):
        log_event(case_id, "Ответ сотрудника отправлен")
    return redirect("/operator")


if __name__ == "__main__":
    app.run(port=8000, debug=True)
