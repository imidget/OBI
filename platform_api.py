"""API платформы для script.js: вход, домашние задания, рейтинг.

Все адреса начинаются с /api/. Кто вошёл — хранится в подписанной cookie сессии
(session["uid"]). Права проверяет сервер: учительские действия доступны только учителю.
"""

from functools import wraps

from flask import Blueprint, jsonify, request, session

import accounts
import bank
import teacher_chat
import ratelimit
from accounts import AccountError, STUDENT, TEACHER

bp = Blueprint("platform", __name__)

LOGIN_FAILS_PER_IP = 20       # неудачных входов с одного адреса за 15 минут (в школе один адрес на класс)
LOGIN_FAILS_PER_ACCOUNT = 8   # неудачных входов в один аккаунт за 15 минут
LOGIN_WINDOW = 15 * 60


def ip():
    return request.remote_addr or "unknown"


def error(text, code=400):
    return jsonify({"ok": False, "error": text}), code


def current_user():
    uid = session.get("uid")
    if not uid:
        return None
    user = accounts.get_user(uid)
    # Пароль сменили или сбросили — вход на этом устройстве больше не действует
    if user is None or user["pw_ver"] != session.get("pw_ver"):
        session.pop("uid", None)
        return None
    return user


def start_session(user):
    session.clear()  # новая сессия после входа
    session["uid"] = user["id"]
    session["pw_ver"] = user["pw_ver"]


def not_my_class():
    return error("Этот класс не закреплён за вами. Добавьте его на главной странице.", 403)


def need(role=None):
    """Декоратор: адрес доступен только вошедшему пользователю (и только с нужной ролью)."""
    def wrap(view):
        @wraps(view)
        def inner(*args, **kwargs):
            user = current_user()
            if user is None:
                return error("Войдите в аккаунт.", 401)
            if user["must_change"]:  # вошёл по временному паролю — сначала новый пароль
                return error("Сначала придумайте новый пароль.", 403)
            if role and user["role"] != role:
                return error("Недостаточно прав.", 403)
            return view(user, *args, **kwargs)
        return inner
    return wrap


@bp.before_request
def json_only():
    # Изменять данные можно только JSON-запросом: чужой сайт не может отправить такой
    # запрос от имени пользователя без разрешения браузера (защита от CSRF).
    if request.method in ("POST", "DELETE") and not request.is_json:
        return error("Нужен JSON-запрос.", 415)


# ---------- Вход ----------

@bp.get("/api/me")
def me():
    return jsonify({"ok": True, "user": accounts.public_user(current_user())})


@bp.post("/api/register")
def register():
    data = request.get_json(silent=True) or {}
    if ratelimit.hit(f"register-ip:{ip()}", 30, 3600):  # не больше 30 регистраций в час с адреса
        return error("Слишком много регистраций. Попробуйте позже.", 429)
    try:
        user = accounts.register(data.get("role"), data)
    except AccountError as e:
        return error(str(e))
    start_session(user)
    return jsonify({"ok": True, "user": accounts.public_user(user)})


@bp.post("/api/login")
def login():
    data = request.get_json(silent=True) or {}
    role = data.get("role")
    try:
        key = accounts.login_key(role, data)
    except AccountError as e:
        return error(str(e))
    ip_key, acc_key = f"pl-login-ip:{ip()}", f"pl-login-acc:{role}:{key}"
    if (ratelimit.count(ip_key, LOGIN_WINDOW) >= LOGIN_FAILS_PER_IP
            or ratelimit.count(acc_key, LOGIN_WINDOW) >= LOGIN_FAILS_PER_ACCOUNT):
        return error("Слишком много неудачных попыток. Попробуйте через 15 минут "
                     "или попросите учителя помочь со входом.", 429)
    user = accounts.login(role, data)
    if user is None:
        ratelimit.record(ip_key)
        ratelimit.record(acc_key)
        return error("Неверные данные или аккаунт не создан.", 401)
    ratelimit.reset(acc_key)
    start_session(user)
    return jsonify({"ok": True, "user": accounts.public_user(user)})


@bp.post("/api/logout")
def logout():
    session.pop("uid", None)
    return jsonify({"ok": True})


# ---------- Пароли ----------

@bp.post("/api/password")
def password_change():
    """Смена своего пароля (и обязательная смена после временного)."""
    user = current_user()
    if user is None:
        return error("Войдите в аккаунт.", 401)
    key = f"pw-change:{user['id']}"
    if ratelimit.count(key, LOGIN_WINDOW) >= LOGIN_FAILS_PER_ACCOUNT:
        return error("Слишком много неудачных попыток. Попробуйте через 15 минут.", 429)
    data = request.get_json(silent=True) or {}
    try:
        user = accounts.change_password(user, data.get("old"), data.get("new"))
    except AccountError as e:
        ratelimit.record(key)
        return error(str(e))
    start_session(user)  # это устройство остаётся в аккаунте, остальные выходят
    return jsonify({"ok": True, "user": accounts.public_user(user)})


@bp.post("/api/students/<int:student_id>/reset-password")
@need(TEACHER)
def password_reset(user, student_id):
    """Учитель сбрасывает пароль ученику и получает временный — один раз."""
    if not accounts.teaches_student(user["id"], student_id):
        return error("Этот ученик не из ваших классов.", 403)
    try:
        temp = accounts.reset_password(student_id, STUDENT)
    except AccountError as e:
        return error(str(e), 404)
    return jsonify({"ok": True, "temp_password": temp})


# ---------- Домашние задания ----------

@bp.get("/api/homework")
@need()
def homework(user):
    try:
        if user["role"] == TEACHER:
            cls = request.args.get("cls", "")
            if not accounts.teaches(user["id"], cls):
                return not_my_class()
            items = accounts.list_homework(cls, with_answers=True)
        else:  # ученик видит только свой класс и без ответов
            items = accounts.list_homework(user["cls"], with_answers=False, user_id=user["id"])
    except AccountError as e:
        return error(str(e))
    return jsonify({"ok": True, "homework": items})


@bp.post("/api/homework")
@need(TEACHER)
def homework_add(user):
    data = request.get_json(silent=True) or {}
    if not accounts.teaches(user["id"], data.get("cls", "")):
        return not_my_class()
    try:
        accounts.add_homework(user["id"], data)
    except AccountError as e:
        return error(str(e))
    return jsonify({"ok": True})


@bp.delete("/api/homework/<int:hw_id>")
@need(TEACHER)
def homework_delete(user, hw_id):
    cls = accounts.homework_class(hw_id)
    if cls is None:
        return error("Задание не найдено.", 404)
    if not accounts.teaches(user["id"], cls):
        return not_my_class()
    accounts.delete_homework(hw_id)
    return jsonify({"ok": True})


@bp.post("/api/homework/check")
@need(STUDENT)
def homework_check(user):
    data = request.get_json(silent=True) or {}
    if ratelimit.hit(f"check:{user['id']}", 60, 60):  # не больше 60 проверок в минуту: защита от перебора
        return error("Слишком много попыток подряд. Подождите минуту.", 429)
    try:
        result = accounts.check_answer(user, int(data.get("hw_id", 0)), int(data.get("idx", -1)), data.get("answer"))
    except (AccountError, ValueError, TypeError) as e:
        return error(str(e) if isinstance(e, AccountError) else "Неверный запрос.")
    return jsonify({"ok": True, **result})


# ---------- Рейтинг, классы, ученики ----------

@bp.get("/api/rating")
@need()
def rating(user):
    cls = user["cls"] if user["role"] == STUDENT else request.args.get("cls", "")
    if user["role"] == TEACHER and not accounts.teaches(user["id"], cls):
        return not_my_class()
    try:
        return jsonify({"ok": True, "cls": accounts.normalize_class(cls), "rating": accounts.rating(cls)})
    except AccountError as e:
        return error(str(e))


@bp.get("/api/classes")
@need(TEACHER)
def classes(user):
    """Классы, которые ведёт учитель."""
    return jsonify({"ok": True, "classes": accounts.teacher_classes(user["id"])})


@bp.post("/api/classes")
@need(TEACHER)
def classes_add(user):
    try:
        cls = accounts.add_teacher_class(user["id"], (request.get_json(silent=True) or {}).get("cls"))
    except AccountError as e:
        return error(str(e))
    return jsonify({"ok": True, "cls": cls, "classes": accounts.teacher_classes(user["id"])})


@bp.delete("/api/classes")
@need(TEACHER)
def classes_remove(user):
    try:
        accounts.remove_teacher_class(user["id"], (request.get_json(silent=True) or {}).get("cls"))
    except AccountError as e:
        return error(str(e))
    return jsonify({"ok": True, "classes": accounts.teacher_classes(user["id"])})


@bp.get("/api/my-teachers")
@need(STUDENT)
def my_teachers(user):
    """Ученику: учителя его класса («Мария Петровна»)."""
    return jsonify({"ok": True, "teachers": accounts.class_teachers(user["cls"])})


@bp.get("/api/students")
@need(TEACHER)
def students(user):
    return jsonify({"ok": True, "students": accounts.students(user["id"])})


@bp.get("/api/progress")
@need(TEACHER)
def progress(user):
    if not accounts.teaches(user["id"], request.args.get("cls", "")):
        return not_my_class()
    try:
        return jsonify({"ok": True, "students": accounts.progress(request.args.get("cls", ""))})
    except AccountError as e:
        return error(str(e))


# ---------- Банк заданий и практика ----------

@bp.get("/api/bank")
@need()
def bank_list(user):
    """Учителю — с ответами (чтобы выдавать ДЗ), ученику — только условия."""
    return jsonify({"ok": True, "bank": bank.public_bank(with_answers=user["role"] == TEACHER)})


@bp.post("/api/practice/check")
@need()
def practice_check(user):
    data = request.get_json(silent=True) or {}
    if ratelimit.hit(f"practice:{user['id']}", 60, 60):
        return error("Слишком много попыток подряд. Подождите минуту.", 429)
    try:
        result = bank.check_practice(int(data.get("idx", -1)), data.get("answer"))
    except (ValueError, TypeError):
        result = None
    if result is None:
        return error("Задание не найдено.")
    return jsonify({"ok": True, **result})


# ---------- Чат с преподавателем ----------

@bp.get("/api/messages")
@need()
def messages(user):
    """Ученик — своя переписка; учитель — переписка ученика ?student=ID. ?after=ID — только новые."""
    try:
        after = int(request.args.get("after", 0))
        student_id = int(request.args.get("student", 0)) if user["role"] == TEACHER else None
    except ValueError:
        return error("Неверный запрос.")
    if user["role"] == TEACHER and not student_id:
        return error("Выберите ученика.")
    try:
        return jsonify({"ok": True, "messages": teacher_chat.thread(user, student_id, after)})
    except AccountError as e:
        return error(str(e), 403)


@bp.post("/api/messages")
@need()
def message_send(user):
    if ratelimit.hit(f"msg:{user['id']}", 20, 60):  # не больше 20 сообщений в минуту
        return error("Вы отправляете сообщения слишком часто. Подождите минуту.", 429)
    data = request.get_json(silent=True) or {}
    try:
        student_id = int(data.get("student_id") or 0)
        teacher_chat.send(user, data.get("text"), student_id)
    except (AccountError, ValueError) as e:
        return error(str(e) if isinstance(e, AccountError) else "Неверный запрос.")
    return jsonify({"ok": True})


@bp.get("/api/messages/unread")
@need()
def messages_unread(user):
    return jsonify({"ok": True, "unread": teacher_chat.unread_count(user)})


@bp.get("/api/threads")
@need(TEACHER)
def threads(user):
    return jsonify({"ok": True, "threads": teacher_chat.threads(user["id"])})
