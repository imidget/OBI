import hmac
import os
import re
import secrets
import sys

from dotenv import load_dotenv
from flask import (Flask, request, jsonify, send_from_directory, session,
                   redirect, render_template, abort)
from werkzeug.middleware.proxy_fix import ProxyFix

load_dotenv()

import ratelimit  # noqa: E402  (импорт после load_dotenv: модули читают настройки из .env)
from agent import handle_message  # noqa: E402
from journal import log_event  # noqa: E402
from feedback import rate, quality_report  # noqa: E402
from platform_api import bp as platform_bp, current_user  # noqa: E402
import accounts  # noqa: E402
from admin import bp as admin_bp  # noqa: E402
from tickets import (list_tickets, count_by_status, set_status, set_reply,  # noqa: E402
                     get_replies, IN_PROGRESS, CLOSED)


def env_flag(name):
    """True, если в .env стоит 1 / true / yes."""
    return os.getenv(name, "").strip().lower() in ("1", "true", "yes")


def env_int(name, default):
    """Число из .env или значение по умолчанию."""
    try:
        return int(os.getenv(name, default))
    except ValueError:
        return default


# ---------- Настройки ----------
# PRODUCTION=1 — настоящий запуск: строгие проверки, cookie только по HTTPS.
# Без него — режим разработки на своём компьютере.
PRODUCTION = env_flag("PRODUCTION")

app = Flask(__name__, static_folder="web", static_url_path="")

# Секретный ключ подписывает cookie сессии, чтобы её нельзя было подделать.
secret_key = os.getenv("FLASK_SECRET_KEY")
if not secret_key:
    if PRODUCTION:
        sys.exit("Ошибка: в .env не задан FLASK_SECRET_KEY. Без него запускать на сервере нельзя.")
    secret_key = secrets.token_hex(32)  # для разработки: после перезапуска придётся войти заново
app.secret_key = secret_key

app.config.update(
    SESSION_COOKIE_SAMESITE="Lax",     # cookie не уходят с запросами с чужих сайтов
    SESSION_COOKIE_HTTPONLY=True,      # скрипты на странице не могут прочитать cookie
    SESSION_COOKIE_SECURE=PRODUCTION,  # на сервере cookie передаются только по HTTPS
    PERMANENT_SESSION_LIFETIME=8 * 3600,  # сотрудник остаётся в панели не дольше 8 часов
    MAX_CONTENT_LENGTH=16 * 1024,      # запрос больше 16 КБ отклоняется сразу (для длинных текстов — больше, см. platform_api.py)
)

app.register_blueprint(platform_bp)  # вход, домашние задания, рейтинг (platform_api.py)
app.register_blueprint(admin_bp)     # админка /admin (admin.py)

# За Caddy/nginx адрес ученика приходит в заголовке X-Forwarded-For.
# BEHIND_PROXY=1 включаем ТОЛЬКО если сервер стоит за прокси, иначе адрес можно подделать.
if env_flag("BEHIND_PROXY"):
    app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1)

OPERATOR_PASSWORD = os.getenv("OPERATOR_PASSWORD")  # пароль сотрудника, хранится в .env
if PRODUCTION and (not OPERATOR_PASSWORD or len(OPERATOR_PASSWORD) < 12):
    sys.exit("Ошибка: OPERATOR_PASSWORD в .env должен быть не короче 12 символов.")
if PRODUCTION and os.getenv("ADMIN_PASSWORD") and len(os.getenv("ADMIN_PASSWORD")) < 16:
    sys.exit("Ошибка: ADMIN_PASSWORD в .env должен быть не короче 16 символов.")

# Лимиты (можно поменять в .env)
CHAT_PER_SESSION_MIN = env_int("LIMIT_CHAT_PER_SESSION_MIN", 10)  # сообщений в минуту из одного чата
CHAT_PER_IP_MIN = env_int("LIMIT_CHAT_PER_IP_MIN", 120)  # в минуту с одного адреса (в школе весь класс за одним адресом)
CHAT_PER_IP_DAY = env_int("LIMIT_CHAT_PER_IP_DAY", 3000)  # в сутки с одного адреса: бережём лимит GigaChat
LOGIN_ATTEMPTS = env_int("LIMIT_LOGIN_ATTEMPTS", 5)  # неудачных попыток входа
LOGIN_WINDOW = 15 * 60  # за 15 минут

CASE_ID_PATTERN = re.compile(r"^[0-9a-f]{8}$")  # номер обращения: 8 символов 0–9 и a–f
SESSION_ID_PATTERN = re.compile(r"^[A-Za-z0-9-]{8,64}$")  # анонимный номер чата из виджета


def client_ip():
    return request.remote_addr or "unknown"


def wait_text(seconds):
    if seconds < 60:
        return f"{seconds} с"
    return f"{(seconds + 59) // 60} мин."


# ---------- Заголовки безопасности для всех ответов ----------

@app.after_request
def security_headers(response):
    response.headers["X-Content-Type-Options"] = "nosniff"  # браузер не «угадывает» тип файла
    response.headers["Referrer-Policy"] = "same-origin"
    response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
    if request.path.startswith(("/operator", "/admin")):
        response.headers["X-Frame-Options"] = "DENY"  # панель нельзя встроить в чужой сайт
        response.headers["Cache-Control"] = "no-store"  # обращения не сохраняются в кэше браузера
    if PRODUCTION:
        response.headers["Strict-Transport-Security"] = "max-age=31536000"  # только HTTPS
    return response


# ---------- Защита форм сотрудника (CSRF) ----------
# В каждую форму панели вставляется случайный токен из сессии. Чужой сайт его не знает,
# поэтому не сможет отправить форму от имени сотрудника.

def csrf_token():
    if "csrf" not in session:
        session["csrf"] = secrets.token_urlsafe(32)
    return session["csrf"]


app.jinja_env.globals["csrf_token"] = csrf_token


@app.before_request
def check_csrf():
    if request.method == "POST" and request.path.startswith(("/operator", "/admin")):
        sent = request.form.get("csrf", "")
        if not sent or not hmac.compare_digest(sent, session.get("csrf", "")):
            abort(400)


# ---------- Ошибки: виджет (reply) и страницы платформы (error) получают понятный ответ ----------

@app.errorhandler(413)
def too_large(_error):
    return jsonify({"ok": False, "error": "Слишком большой текст или файл. Сократите его и попробуйте ещё раз.",
                    "reply": "Сообщение слишком большое.", "case_id": None, "handed_off": False}), 413


@app.errorhandler(500)
def server_error(_error):
    if request.path.startswith("/api/"):
        return jsonify({"ok": False, "error": "Что-то пошло не так. Попробуйте ещё раз через минуту.",
                        "reply": "Что-то пошло не так. Попробуйте ещё раз через минуту.",
                        "case_id": None, "handed_off": False}), 500
    return "Внутренняя ошибка сервера", 500


# ---------- Сайт и чат ----------

@app.route("/")
def index():
    return send_from_directory("web", "index.html")


@app.route("/health")
def health():
    """Проверка, что сервер жив (для мониторинга)."""
    return jsonify({"status": "ok"})


@app.route("/api/chat", methods=["POST"])
def chat():
    data = request.get_json(silent=True) or {}
    message = data.get("message", "")
    if not isinstance(message, str):
        message = ""  # защита от запроса, где вместо текста пришло что-то другое
    session_id = data.get("session_id", "")
    if not isinstance(session_id, str) or not SESSION_ID_PATTERN.match(session_id):
        session_id = ""  # номер сессии — только короткая строка из букв и цифр

    # Лимиты: из одного чата, с одного адреса в минуту и в сутки
    ip = client_ip()
    checks = [(f"chat-ip-day:{ip}", CHAT_PER_IP_DAY, 24 * 3600),
              (f"chat-ip:{ip}", CHAT_PER_IP_MIN, 60)]
    if session_id:
        checks.append((f"chat-session:{session_id}", CHAT_PER_SESSION_MIN, 60))
    for key, limit, window in checks:
        wait = ratelimit.hit(key, limit, window)
        if wait:
            return jsonify({
                "reply": f"Вы отправляете сообщения слишком часто. Подождите {wait_text(wait)} и попробуйте снова.",
                "case_id": None, "handed_off": False,
            }), 429

    # Если ученик вошёл в аккаунт, паузу за брань привязываем к аккаунту:
    # её не обойти, очистив данные браузера. А сотрудник видит, кто написал.
    user = current_user()
    if user is not None:
        session_id = f"user-{user['id']}"
    author = accounts.display_name(user)

    result = handle_message(message, session_id or None, author=author, user=user)  # агент решает, что ответить
    return jsonify({
        "reply": result["reply"],
        "case_id": result["case_id"],
        # виджет будет ждать ответ сотрудника (если вопрос ушёл в чат учителей — ответ придёт туда)
        "handed_off": result["handoff_to"] is not None and not result.get("to_chat"),
        # под ответом показываем 👍/👎 (кроме передачи человеку и ответов на мат)
        "can_rate": result["handoff_to"] is None and not result.get("profanity")
                    and result["category"] is not None,
    })


@app.route("/api/feedback", methods=["POST"])
def feedback():
    """Ученик оценил ответ бота: {"case_id": "...", "rating": 1 или -1}."""
    data = request.get_json(silent=True) or {}
    case_id, rating = data.get("case_id", ""), data.get("rating")
    if not isinstance(case_id, str) or not CASE_ID_PATTERN.match(case_id) or rating not in (1, -1):
        return jsonify({"ok": False}), 400
    if ratelimit.hit(f"feedback-ip:{client_ip()}", 60, 60):
        return jsonify({"ok": False}), 429
    ok = rate(case_id, rating)
    if ok:
        log_event(case_id, "Ответ оценён: полезно" if rating == 1 else "Ответ оценён: не помогло")
    return jsonify({"ok": ok})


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

    return render_template("operator.html", tickets=list_tickets(), counts=count_by_status(),
                           IN_PROGRESS=IN_PROGRESS, CLOSED=CLOSED)


@app.route("/operator/quality")
def operator_quality():
    """Качество бота: оценки, ответы с 👎 и вопросы, на которые бот не знал ответа."""
    if not session.get("operator"):
        return redirect("/operator")
    days = request.args.get("days", "30")
    days = int(days) if days in ("7", "30") else 30
    return render_template("quality.html", q=quality_report(days))


@app.route("/operator/login", methods=["POST"])
def operator_login():
    """Проверка пароля сотрудника. После 5 неудачных попыток вход закрыт на 15 минут."""
    if not OPERATOR_PASSWORD:
        abort(503)
    key = f"login-ip:{client_ip()}"
    if ratelimit.count(key, LOGIN_WINDOW) >= LOGIN_ATTEMPTS:
        return render_template("login.html",
                               error="Слишком много неудачных попыток. Попробуйте через 15 минут."), 429

    password = request.form.get("password", "")
    # compare_digest сравнивает строки за одинаковое время — так пароль нельзя подобрать по скорости ответа
    if hmac.compare_digest(password.encode(), OPERATOR_PASSWORD.encode()):
        ratelimit.reset(key)
        session.clear()  # новая сессия после входа: старый токен нельзя использовать
        session["operator"] = True
        session.permanent = True
        return redirect("/operator")

    ratelimit.record(key)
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
    # Только для разработки на своём компьютере. На сервере запускаем через waitress (см. DEPLOY.md).
    if PRODUCTION:
        sys.exit("Для настоящего запуска используйте: python serve.py")
    if os.environ.get("WERKZEUG_RUN_MAIN") == "true":  # при debug сервер запускается дважды — поток нужен один
        import backup
        import reminders
        reminders.start_background()
        backup.start_background()
    app.run(port=8000, debug=True)
