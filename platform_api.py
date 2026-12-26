"""API платформы для сайта (web/js/): вход, домашние задания, рейтинг.

Все адреса начинаются с /api/. Кто вошёл — хранится в подписанной cookie сессии
(session["uid"]). Права проверяет сервер: учительские действия доступны только учителю.
"""

import io
import os
import secrets
from functools import wraps

from flask import Blueprint, Response, after_this_request, current_app, jsonify, request, send_file, session
from itsdangerous import BadSignature, URLSafeTimedSerializer

import accounts
import activity
import bell
import bank
import roster
import gifts
import handin
import teacher_chat
import ratelimit
from accounts import AccountError, PARENT, STUDENT, TEACHER
from db import connect

bp = Blueprint("platform", __name__)

# Неудачных попыток входа за 15 минут. Чужие ошибки не должны закрывать вход хозяину аккаунта, поэтому:
LOGIN_FAILS_PER_ACCOUNT = 8     # в один аккаунт с одного адреса (или с одного знакомого устройства)
LOGIN_FAILS_PER_IP = 100        # во все аккаунты с одного адреса (у школы он общий)
LOGIN_FAILS_EVERYWHERE = 40     # в один аккаунт со всех адресов вместе: подбор с разных компьютеров
# Устройство, где человек уже входил, на чужие ошибки не смотрит: у него свой счётчик.
DEVICE_COOKIE, DEVICE_DAYS, DEVICE_USERS = "vektor_device", 180, 60
LOGIN_WINDOW = 15 * 60
WRONG_CLASS_CODES = 60         # неверных кодов класса с одного адреса в час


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
    remember_device(user["id"])


# ---------- Знакомые устройства ----------
# После удачного входа браузер получает подписанную cookie: номер устройства и чьи аккаунты здесь открывали.
# Войти она не помогает (пароль нужен всегда) — только не даёт чужим ошибкам закрыть вход.

def _device_signer():
    return URLSafeTimedSerializer(current_app.secret_key, salt="vektor-device")


def device():
    """(номер устройства, [кто здесь входил]); незнакомое или подделанное — (None, [])."""
    try:
        data = _device_signer().loads(request.cookies.get(DEVICE_COOKIE, ""), max_age=DEVICE_DAYS * 24 * 3600)
        return str(data["d"]), [int(u) for u in data["u"]]
    except (BadSignature, KeyError, TypeError, ValueError):
        return None, []


def remember_device(user_id):
    number, users = device()
    users = ([u for u in users if u != user_id] + [user_id])[-DEVICE_USERS:]   # в классе за одним компьютером сидят многие
    value = _device_signer().dumps({"d": number or secrets.token_hex(8), "u": users})

    @after_this_request
    def set_cookie(response):
        response.set_cookie(DEVICE_COOKIE, value, max_age=DEVICE_DAYS * 24 * 3600, httponly=True, samesite="Lax",
                            secure=current_app.config["SESSION_COOKIE_SECURE"])
        return response


def login_limits(role, key):
    """Счётчики неудачных входов для этой попытки: [(ключ, сколько можно)]."""
    with connect() as conn:
        user = conn.execute("SELECT id, pw_ver FROM users WHERE role = ? AND key = ?", (role, key)).fetchone()
    # pw_ver растёт при смене и сбросе пароля: учитель сбросил пароль — счётчики начинаются заново
    account = f"{role}:{key}:{user['pw_ver'] if user else 0}"
    number, users = device()
    if user and number and user["id"] in users:
        return [(f"pl-login-dev:{number}:{account}", LOGIN_FAILS_PER_ACCOUNT)]
    return [(f"pl-login-acc-ip:{ip()}:{account}", LOGIN_FAILS_PER_ACCOUNT),
            (f"pl-login-ip:{ip()}", LOGIN_FAILS_PER_IP),
            (f"pl-login-acc:{account}", LOGIN_FAILS_EVERYWHERE)]


def not_my_class():
    return error("Этот класс не закреплён за вами. Добавьте его в «Учениках» — администратор подтвердит.", 403)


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
            # Родитель только смотрит успеваемость ребёнка: остальные разделы ему закрыты
            if role is None and user["role"] == PARENT and view.__name__ not in PARENT_OK:
                return error("Недостаточно прав.", 403)
            return view(user, *args, **kwargs)
        return inner
    return wrap


# Что доступно родителю, кроме своих адресов /api/parent/...: только свои настройки
PARENT_OK = {"settings_get", "settings_save", "telegram_link", "telegram_unlink", "bell_count", "bell_list", "bell_read", "calendar_month", "calendar_ics"}

PHOTO_UPLOAD = "/api/profile/photo"
IMAGE_UPLOAD = "/api/images"
LIST_UPLOAD = "/api/students/import/check"

# Обычный запрос — до 16 КБ (server.py). Здесь пишут длинные тексты, а русская буква занимает
# два байта, поэтому для этих адресов размер больше. Длину самих текстов проверяют accounts, lessons и theory.
BIG_REQUESTS = {
    "homework_submit": 128 * 1024,     # развёрнутый ответ: до 10 000 символов
    "homework_save": 128 * 1024,       # он же, пока ДЗ не завершено
    "lessons_answer": 64 * 1024,       # развёрнутый ответ на уроке: до 5 000
    "homework_edit": 64 * 1024,        # описание ДЗ: до 5 000
    "topics_update": 256 * 1024,       # конспект: до 30 000
    "homework_add": 1024 * 1024,       # до 50 заданий с решениями
    "lessons_create": 1024 * 1024,     # до 30 заданий
}


@bp.before_request
def json_only():
    # Изменять данные можно только JSON-запросом: чужой сайт не может отправить такой
    # запрос от имени пользователя без разрешения браузера (защита от CSRF).
    if request.path in (PHOTO_UPLOAD, IMAGE_UPLOAD, LIST_UPLOAD) and request.method == "POST":
        # Фото отправляется файлом, а не JSON. Вместо этого требуем особый заголовок:
        # чужой сайт не может его добавить без разрешения браузера.
        if request.headers.get("X-Vektor") != "1":
            return error("Неверный запрос.", 400)
        request.max_content_length = 4 * 1024 * 1024  # фото до 3 МБ (обычно запрос — до 16 КБ)
        return None
    if request.method in ("POST", "DELETE") and not request.is_json:
        return error("Нужен JSON-запрос.", 415)
    view = (request.endpoint or "").rsplit(".", 1)[-1]
    if view in BIG_REQUESTS:
        request.max_content_length = BIG_REQUESTS[view]


# ---------- Вход ----------

@bp.get("/api/me")
def me():
    return jsonify({"ok": True, "user": accounts.public_user(current_user())})


@bp.post("/api/register")
def register():
    data = request.get_json(silent=True) or {}
    # Ученики регистрируются целыми классами с одного школьного адреса, поэтому для них лимит больше:
    # от посторонних защищает код класса, а его подбор ограничен отдельно.
    student = data.get("role") == STUDENT
    wrong = f"class-code-ip:{ip()}"
    if (ratelimit.hit(f"register-{'student' if student else 'adult'}-ip:{ip()}", 300 if student else 30, 3600)
            or (student and ratelimit.count(wrong, 3600) >= WRONG_CLASS_CODES)):
        return error("Слишком много попыток регистрации. Попробуйте через час.", 429)
    try:
        user = accounts.register(data.get("role"), data)
    except roster.WrongClassCode as e:
        ratelimit.record(wrong)
        return error(str(e))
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
    limits = login_limits(role, key)
    if any(ratelimit.count(k, LOGIN_WINDOW) >= limit for k, limit in limits):
        helper = "учителя сбросить пароль" if role == STUDENT else "администратора платформы сбросить пароль"
        return error(f"Слишком много неудачных попыток. Попробуйте через 15 минут или попросите {helper}.", 429)
    user = accounts.login(role, data)
    if user is None:
        for k, _ in limits:
            ratelimit.record(k)
        return error("Неверные данные или аккаунт не создан.", 401)
    ratelimit.reset(limits[0][0])   # свои опечатки забываем, общие счётчики по адресу и аккаунту остаются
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
        hw_id = accounts.add_homework(user["id"], data)
    except AccountError as e:
        return error(str(e))
    bell.safely(bell.new_homework, hw_id)
    import reminders
    reminders.safely(reminders.new_homework, accounts.normalize_class(data.get("cls")), str(data.get("title", "")).strip()[:200],
                     (data.get("due") or "").strip(), int(data.get("student_id") or 0) or None)
    return jsonify({"ok": True})


@bp.delete("/api/homework/<int:hw_id>")
@need(TEACHER)
def homework_delete(user, hw_id):
    hw = accounts.homework_row(hw_id)
    if hw is None:
        return error("Задание не найдено.", 404)
    if not accounts.teaches(user["id"], hw["cls"]):
        return not_my_class()
    try:
        accounts.must_manage(user["id"], hw["created_by"], hw["cls"], "это задание")
    except AccountError as e:
        return error(str(e), 403)
    accounts.delete_homework(hw_id)
    return jsonify({"ok": True})


@bp.post("/api/homework/<int:hw_id>/edit")
@need(TEACHER)
def homework_edit(user, hw_id):
    hw = accounts.homework_row(hw_id)
    if hw is None:
        return error("Задание не найдено.", 404)
    if not accounts.teaches(user["id"], hw["cls"]):
        return not_my_class()
    try:
        accounts.must_manage(user["id"], hw["created_by"], hw["cls"], "это задание")
    except AccountError as e:
        return error(str(e), 403)
    try:
        accounts.update_homework(hw_id, request.get_json(silent=True) or {})
    except AccountError as e:
        return error(str(e))
    return jsonify({"ok": True})


@bp.post("/api/homework/submit")
@need(STUDENT)
def homework_submit(user):
    """Исправленный развёрнутый ответ, который учитель вернул, — снова уходит на проверку."""
    data = request.get_json(silent=True) or {}
    if ratelimit.hit(f"submit:{user['id']}", 20, 60):
        return error("Слишком много отправок подряд. Подождите минуту.", 429)
    try:
        accounts.submit_text(user, int(data.get("hw_id", 0)), int(data.get("idx", -1)), data.get("answer"), data.get("photos"))
    except (AccountError, ValueError, TypeError) as e:
        return error(str(e) if isinstance(e, AccountError) else "Неверный запрос.")
    import reminders
    reminders.safely(reminders.submission, user, int(data.get("hw_id", 0)))
    bell.safely(bell.submission, user, int(data.get("hw_id", 0)))
    return jsonify({"ok": True})


@bp.get("/api/submissions")
@need(TEACHER)
def submissions(user):
    try:
        return jsonify({"ok": True, "items": accounts.pending_submissions(user["id"], request.args.get("cls", ""))})
    except AccountError as e:
        return error(str(e), 403)


@bp.post("/api/submissions/review")
@need(TEACHER)
def submissions_review(user):
    data = request.get_json(silent=True) or {}
    try:
        awarded = accounts.review_submission(user, int(data.get("student_id", 0)), int(data.get("hw_id", 0)),
                                             int(data.get("idx", -1)), bool(data.get("accept")), data.get("comment"), data.get("points"))
    except (AccountError, ValueError, TypeError) as e:
        return error(str(e) if isinstance(e, AccountError) else "Неверный запрос.")
    bell.safely(bell.reviewed, int(data.get("student_id", 0)), int(data.get("hw_id", 0)), int(data.get("idx", -1)),
                bool(data.get("accept")), awarded)
    return jsonify({"ok": True, "awarded": awarded})


@bp.post("/api/homework/save")
@need(STUDENT)
def homework_save(user):
    """Сохранить ответ на задание ДЗ. Верно или нет — не говорим: это видно только после «Завершить»."""
    data = request.get_json(silent=True) or {}
    if ratelimit.hit(f"hwsave:{user['id']}", 120, 60):
        return error("Слишком много сохранений подряд. Подождите минуту.", 429)
    try:
        return jsonify({"ok": True, **handin.save(user, int(data.get("hw_id", 0)), int(data.get("idx", -1)),
                                                  data.get("answer"), data.get("photos"))})
    except (AccountError, ValueError, TypeError) as e:
        return error(str(e) if isinstance(e, AccountError) else "Неверный запрос.")


@bp.post("/api/homework/finish")
@need(STUDENT)
def homework_finish(user):
    """«Завершить»: все ответы проверяются разом, развёрнутые уходят учителю."""
    data = request.get_json(silent=True) or {}
    try:
        hw_id = int(data.get("hw_id", 0))
        result = handin.finish(user, hw_id)
    except (AccountError, ValueError, TypeError) as e:
        return error(str(e) if isinstance(e, AccountError) else "Неверный запрос.")
    if result["sent"]:
        import reminders
        reminders.safely(reminders.submission, user, hw_id)
        bell.safely(bell.submission, user, hw_id)
    return jsonify({"ok": True, **result})


@bp.post("/api/homework/check")
@need(STUDENT)
def homework_check(user):
    """Дорешать ошибку из завершённого ДЗ («Работа над ошибками», «Избранное») — по правилам «Практики», без баллов."""
    data = request.get_json(silent=True) or {}
    if not str(data.get("answer") or "").strip():
        return error("Введите ответ.")
    if ratelimit.hit(f"check:{user['id']}", 60, 60):  # не больше 60 проверок в минуту: защита от перебора
        return error("Слишком много попыток подряд. Подождите минуту.", 429)
    try:
        return jsonify({"ok": True, **handin.retry(user, int(data.get("hw_id", 0)), int(data.get("idx", -1)), data.get("answer"))})
    except (AccountError, ValueError, TypeError) as e:
        return error(str(e) if isinstance(e, AccountError) else "Неверный запрос.")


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
    """Классы, которые ведёт учитель, и заявки, которые ждут администратора."""
    return jsonify({"ok": True, "classes": accounts.teacher_classes(user["id"]), "pending": accounts.pending_classes(user["id"])})


@bp.post("/api/classes")
@need(TEACHER)
def classes_add(user):
    """Заявка на класс: учеников учитель увидит, когда администратор её подтвердит."""
    try:
        cls = accounts.request_teacher_class(user["id"], (request.get_json(silent=True) or {}).get("cls"))
    except AccountError as e:
        return error(str(e))
    return jsonify({"ok": True, "cls": cls, "classes": accounts.teacher_classes(user["id"]), "pending": accounts.pending_classes(user["id"])})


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
    """Ученику: имена учителей его класса («Мария Петровна»)."""
    return jsonify({"ok": True, "teachers": accounts.class_teachers(user["cls"])})


@bp.get("/api/students")
@need(TEACHER)
def students(user):
    return jsonify({"ok": True, "students": accounts.students(user["id"])})


# ---------- Код класса и список из Excel ----------

@bp.get("/api/class-code")
@need(TEACHER)
def class_code(user):
    try:
        return jsonify({"ok": True, "code": roster.class_code(user, request.args.get("cls", ""))})
    except AccountError as e:
        return error(str(e), 403)


@bp.post("/api/class-code")
@need(TEACHER)
def class_code_change(user):
    """{"cls": "9А", "action": "new" | "close"} — новый код или закрыть регистрацию в класс."""
    data = request.get_json(silent=True) or {}
    if data.get("action") not in ("new", "close"):
        return error("Неверный запрос.")
    try:
        return jsonify({"ok": True, "code": roster.change_code(user, str(data.get("cls", "")), data["action"] == "close")})
    except AccountError as e:
        return error(str(e), 403)


@bp.post(LIST_UPLOAD)
@need(TEACHER)
def students_import_check(user):
    """Читает список из Excel и показывает, что получится. Аккаунты ещё не создаются."""
    if ratelimit.hit(f"import:{user['id']}", 60, 3600):
        return error("Слишком много загрузок. Попробуйте через час.", 429)
    file = request.files.get("file")
    if file is None:
        return error("Выберите файл.")
    try:
        return jsonify({"ok": True, **roster.preview(user, request.form.get("cls", ""), file.read(roster.MAX_FILE + 1))})
    except AccountError as e:
        return error(str(e))


@bp.post("/api/students/import")
@need(TEACHER)
def students_import(user):
    """Создаёт аккаунты отмеченным ученикам. Временные пароли возвращаются один раз."""
    if ratelimit.hit(f"import-create:{user['id']}", 20, 3600):
        return error("Слишком много загрузок. Попробуйте через час.", 429)
    data = request.get_json(silent=True) or {}
    try:
        return jsonify({"ok": True, "students": roster.create(user, str(data.get("cls", "")), data.get("rows"))})
    except AccountError as e:
        return error(str(e))


@bp.get("/api/students/template.xlsx")
@need(TEACHER)
def students_template(user):
    return send_file(io.BytesIO(roster.template()), as_attachment=True, download_name="Список класса.xlsx",
                     mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")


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
    """Учителю — с ответами (чтобы выдавать ДЗ), ученику — только условия. tries — что уже видно по начатым задачам."""
    return jsonify({"ok": True, "bank": bank.public_bank(with_answers=user["role"] == TEACHER),
                    "tries": activity.practice_states(user["id"])})


@bp.post("/api/practice/check")
@need()
def practice_check(user):
    data = request.get_json(silent=True) or {}
    if not str(data.get("answer") or "").strip():
        return error("Введите ответ.")
    if ratelimit.hit(f"practice:{user['id']}", 60, 60):
        return error("Слишком много попыток подряд. Подождите минуту.", 429)
    try:
        result = activity.practice(user["id"], int(data.get("idx", -1)), data.get("answer"))
    except (ValueError, TypeError):
        result = None
    if result is None:
        return error("Задание не найдено.")
    return jsonify({"ok": True, **result})


# ---------- Чат с преподавателем ----------
# Переписка — пара (ученик, учитель). Ученик указывает ?teacher=ID, учитель — ?student=ID.

def _other_id(user, source):
    key = "student" if user["role"] == TEACHER else "teacher"
    return int(source.get(key) or source.get(key + "_id") or 0)


@bp.get("/api/messages")
@need()
def messages(user):
    """Переписка с учителем (?teacher=ID) или с учеником (?student=ID). ?after=ID — только новые."""
    try:
        after = int(request.args.get("after", 0))
        other = _other_id(user, request.args)
    except ValueError:
        return error("Неверный запрос.")
    if not other:
        return error("Выберите, с кем переписка.")
    try:
        msgs = teacher_chat.thread(user, other, after)
        bell.safely(bell.read_group, user["id"], f"msg:{other}")  # переписку открыли — уведомление прочитано
        return jsonify({"ok": True, "messages": msgs})
    except AccountError as e:
        return error(str(e), 403)


@bp.post("/api/messages")
@need()
def message_send(user):
    if ratelimit.hit(f"msg:{user['id']}", 20, 60):  # не больше 20 сообщений в минуту
        return error("Вы отправляете сообщения слишком часто. Подождите минуту.", 429)
    data = request.get_json(silent=True) or {}
    try:
        other = _other_id(user, data)
        teacher_chat.send(user, data.get("text"), other)
    except (AccountError, ValueError) as e:
        return error(str(e) if isinstance(e, AccountError) else "Неверный запрос.")
    if user["role"] == STUDENT:
        import reminders
        reminders.safely(reminders.student_message, user, other)
    bell.safely(bell.message, user, other)
    return jsonify({"ok": True})


@bp.get("/api/messages/unread")
@need()
def messages_unread(user):
    return jsonify({"ok": True, "unread": teacher_chat.unread_count(user)})


@bp.get("/api/chat/teachers")
@need(STUDENT)
def chat_teachers(user):
    """Ученику: его учителя для выбора, с кем переписываться."""
    return jsonify({"ok": True, "teachers": teacher_chat.my_teachers(user)})


@bp.get("/api/chat/classes")
@need(TEACHER)
def chat_classes(user):
    """Учителю: его классы с непрочитанными — первый шаг выбора в чате."""
    return jsonify({"ok": True, "classes": teacher_chat.class_unread(user["id"])})


@bp.get("/api/chat/students")
@need(TEACHER)
def chat_students(user):
    """Учителю: ученики выбранного класса с непрочитанными — второй шаг."""
    try:
        return jsonify({"ok": True, "students": teacher_chat.class_students(user["id"], request.args.get("cls", ""))})
    except AccountError as e:
        return error(str(e), 403)


# ---------- Подарочки, история баллов, продления ----------

def notify_class_teachers(student_row, text):
    """Сообщение от ученика в «Чат с преподавателем» — каждому учителю класса в его переписку."""
    try:
        teacher_chat.send_to_class_teachers(student_row, text)
    except AccountError:
        pass


@bp.get("/api/gifts")
@need(STUDENT)
def gifts_list(user):
    return jsonify({"ok": True, "bonus": user["bonus"], "items": gifts.catalog(user), "emojis": gifts.EMOJIS,
                    "extendable": gifts.extendable_homework(user), "extension_days": gifts.EXTENSION_DAYS})


@bp.post("/api/gifts/buy")
@need(STUDENT)
def gifts_buy(user):
    if ratelimit.hit(f"buy:{user['id']}", 10, 60):
        return error("Слишком много покупок подряд. Подождите минуту.", 429)
    try:
        message, for_teacher = gifts.buy(user, request.get_json(silent=True) or {})
    except (AccountError, ValueError) as e:
        return error(str(e) if isinstance(e, AccountError) else "Неверный запрос.")
    if for_teacher:
        notify_class_teachers(user, for_teacher)
    return jsonify({"ok": True, "message": message, "user": accounts.public_user(accounts.get_user(user["id"]))})


@bp.post("/api/profile/emoji")
@need(STUDENT)
def profile_emoji(user):
    try:
        gifts.set_emoji(user, (request.get_json(silent=True) or {}).get("emoji"))
    except AccountError as e:
        return error(str(e))
    return jsonify({"ok": True})


@bp.post(PHOTO_UPLOAD)
@need(STUDENT)
def profile_photo(user):
    if ratelimit.hit(f"photo:{user['id']}", 10, 3600):
        return error("Слишком много загрузок. Попробуйте через час.", 429)
    file = request.files.get("photo")
    if file is None:
        return error("Выберите фото.")
    try:
        gifts.set_photo(user, file.read(gifts.PHOTO_MAX_BYTES + 1))
    except AccountError as e:
        return error(str(e))
    return jsonify({"ok": True})


@bp.get("/api/photo/<int:user_id>")
@need()
def photo(user, user_id):
    """Фото профиля видят сам ученик, его одноклассники и учителя его класса."""
    target = accounts.get_user(user_id)
    if target is None or target["role"] != STUDENT:
        return error("Нет фото.", 404)
    allowed = (user["id"] == user_id
               or (user["role"] == STUDENT and user["cls"] == target["cls"])
               or (user["role"] == TEACHER and accounts.teaches(user["id"], target["cls"])))
    path = gifts.photo_path(user_id)
    if not allowed or not path:
        return error("Нет фото.", 404)
    response = send_file(path, mimetype="image/jpeg", max_age=300)
    response.headers["Cache-Control"] = "private, max-age=300"
    return response


@bp.get("/api/points/history")
@need()
def points_history(user):
    student_id = user["id"]
    if user["role"] == TEACHER:
        try:
            student_id = int(request.args.get("student", 0))
        except ValueError:
            return error("Неверный запрос.")
        if not accounts.teaches_student(user["id"], student_id):
            return error("Этот ученик не из ваших классов.", 403)
    return jsonify({"ok": True, "history": gifts.history(student_id)})


@bp.post("/api/students/<int:student_id>/points")
@need(TEACHER)
def points_adjust(user, student_id):
    data = request.get_json(silent=True) or {}
    try:
        gifts.adjust_points(user, student_id, data.get("delta") or 0, data.get("bonus") or 0, data.get("reason"))
    except AccountError as e:
        return error(str(e))
    return jsonify({"ok": True})


@bp.post("/api/homework/<int:hw_id>/extend")
@need(TEACHER)
def homework_extend(user, hw_id):
    data = request.get_json(silent=True) or {}
    try:
        gifts.teacher_extend(user, hw_id, int(data.get("student_id") or 0), data.get("due"))
    except (AccountError, ValueError) as e:
        return error(str(e) if isinstance(e, AccountError) else "Неверный запрос.")
    return jsonify({"ok": True})


@bp.get("/api/extensions")
@need(TEACHER)
def extensions(user):
    cls = request.args.get("cls", "")
    if not accounts.teaches(user["id"], cls):
        return not_my_class()
    return jsonify({"ok": True, "extensions": gifts.extensions_for_class(accounts.normalize_class(cls))})


@bp.get("/api/bonuses")
@need(TEACHER)
def bonuses(user):
    cls = request.args.get("cls", "")
    if not accounts.teaches(user["id"], cls):
        return not_my_class()
    cls = accounts.normalize_class(cls)
    return jsonify({"ok": True, "bonuses": gifts.class_bonuses(cls), "purchases": gifts.class_purchases(cls)})


@bp.post("/api/bonuses")
@need(TEACHER)
def bonuses_add(user):
    data = request.get_json(silent=True) or {}
    try:
        gifts.add_bonus(user, data.get("cls", ""), data.get("title"), data.get("price"))
    except AccountError as e:
        return error(str(e))
    return jsonify({"ok": True})


@bp.delete("/api/bonuses/<int:bonus_id>")
@need(TEACHER)
def bonuses_delete(user, bonus_id):
    try:
        gifts.delete_bonus(user, bonus_id)
    except AccountError as e:
        return error(str(e), 404)
    return jsonify({"ok": True})


# ---------- Работа над ошибками, мотивация, избранное ----------

@bp.get("/api/review")
@need(STUDENT)
def review(user):
    return jsonify({"ok": True, "items": activity.review(user)})


@bp.get("/api/mistakes")
@need(TEACHER)
def mistakes(user):
    cls = request.args.get("cls", "")
    if not accounts.teaches(user["id"], cls):
        return not_my_class()
    return jsonify({"ok": True, "items": activity.class_mistakes(accounts.normalize_class(cls))})


@bp.get("/api/motivation")
@need(STUDENT)
def motivation(user):
    return jsonify({"ok": True, **activity.motivation(user)})


@bp.get("/api/favorites")
@need(STUDENT)
def favorites(user):
    return jsonify({"ok": True, "items": activity.favorites(user)})


@bp.post("/api/favorites")
@need(STUDENT)
def favorites_set(user):
    data = request.get_json(silent=True) or {}
    try:
        activity.set_favorite(user, data.get("kind"), int(data.get("idx", -1)), data.get("hw_id"), bool(data.get("on")))
    except (ValueError, TypeError):
        return error("Неверный запрос.")
    return jsonify({"ok": True})


# ---------- Главная-сводка ----------

@bp.get("/api/dashboard")
@need()
def dashboard_view(user):
    import dashboard
    data = dashboard.student(user) if user["role"] == STUDENT else dashboard.teacher(user)
    return jsonify({"ok": True, **data})


# ---------- Уроки и теория ----------

@bp.get("/api/lessons")
@need()
def lessons_list(user):
    import lessons
    try:
        return jsonify({"ok": True, "lessons": lessons.list_for(user, request.args.get("cls"))})
    except AccountError as e:
        return error(str(e), 403)


@bp.post("/api/lessons")
@need(TEACHER)
def lessons_create(user):
    import lessons
    try:
        lesson_id = lessons.create(user, request.get_json(silent=True) or {})
    except AccountError as e:
        return error(str(e))
    bell.safely(bell.new_lesson, lesson_id)
    return jsonify({"ok": True, "id": lesson_id})


@bp.get("/api/lessons/<int:lesson_id>")
@need()
def lessons_detail(user, lesson_id):
    import lessons
    try:
        return jsonify({"ok": True, "lesson": lessons.detail(user, lesson_id)})
    except AccountError as e:
        return error(str(e), 404)


@bp.delete("/api/lessons/<int:lesson_id>")
@need(TEACHER)
def lessons_delete(user, lesson_id):
    import lessons
    try:
        lessons.delete(user, lesson_id)
    except AccountError as e:
        return error(str(e), 404)
    return jsonify({"ok": True})


@bp.post("/api/lessons/<int:lesson_id>/answer")
@need(STUDENT)
def lessons_answer(user, lesson_id):
    import lessons
    if ratelimit.hit(f"lesson:{user['id']}", 60, 60):
        return error("Слишком много ответов подряд. Подождите минуту.", 429)
    data = request.get_json(silent=True) or {}
    try:
        return jsonify({"ok": True, **lessons.answer(user, lesson_id, int(data.get("idx", -1)),
                                                     data.get("choice"), data.get("answer"))})
    except (AccountError, ValueError, TypeError) as e:
        return error(str(e) if isinstance(e, AccountError) else "Неверный запрос.")


@bp.post("/api/lessons/<int:lesson_id>/review")
@need(TEACHER)
def lessons_review(user, lesson_id):
    """Баллы за развёрнутый ответ на уроке."""
    import lessons
    data = request.get_json(silent=True) or {}
    try:
        student_id, idx = int(data.get("student_id", 0)), int(data.get("idx", -1))
        result = lessons.review_text(user, student_id, lesson_id, idx, data.get("points"))
    except (AccountError, ValueError, TypeError) as e:
        return error(str(e) if isinstance(e, AccountError) else "Неверный запрос.")
    bell.safely(bell.lesson_reviewed, student_id, lesson_id, idx, result["pts"], result["max"])
    return jsonify({"ok": True, **result})


@bp.get("/api/lessons/<int:lesson_id>/progress")
@need(TEACHER)
def lessons_progress(user, lesson_id):
    import lessons
    try:
        return jsonify({"ok": True, "students": lessons.progress(user, lesson_id)})
    except AccountError as e:
        return error(str(e), 404)


@bp.get("/api/topics")
@need()
def topics_list(user):
    """Теория: темы класса (ученику — его класса, учителю — ?cls=)."""
    import theory
    try:
        return jsonify({"ok": True, "topics": theory.list_for(user, request.args.get("cls"))})
    except AccountError as e:
        return error(str(e), 403)


@bp.post("/api/topics")
@need(TEACHER)
def topics_create(user):
    import theory
    data = request.get_json(silent=True) or {}
    try:
        return jsonify({"ok": True, "id": theory.create(user, str(data.get("cls", "")), str(data.get("title", "")), data.get("subject"))})
    except AccountError as e:
        return error(str(e))


@bp.post("/api/topics/<int:topic_id>")
@need(TEACHER)
def topics_update(user, topic_id):
    """Изменить тему: title, summary (конспект), video (ссылка) — что пришло."""
    import theory
    data = request.get_json(silent=True) or {}
    try:
        return jsonify({"ok": True, "topic": theory.update(user, topic_id, data)})
    except AccountError as e:
        return error(str(e))


@bp.post("/api/topics/<int:topic_id>/move")
@need(TEACHER)
def topics_move(user, topic_id):
    import theory
    data = request.get_json(silent=True) or {}
    try:
        theory.move(user, topic_id, -1 if data.get("dir") == "up" else 1)
    except AccountError as e:
        return error(str(e), 404)
    return jsonify({"ok": True})


@bp.delete("/api/topics/<int:topic_id>")
@need(TEACHER)
def topics_delete(user, topic_id):
    import theory
    try:
        theory.delete(user, topic_id)
    except AccountError as e:
        return error(str(e), 404)
    return jsonify({"ok": True})


@bp.get("/api/lessons/<int:lesson_id>/live")
@need(TEACHER)
def lessons_live(user, lesson_id):
    """Урок в реальном времени: страница учителя спрашивает раз в несколько секунд."""
    import lessons
    try:
        return jsonify({"ok": True, **lessons.live(user, lesson_id)})
    except AccountError as e:
        return error(str(e), 404)


@bp.post("/api/lessons/<int:lesson_id>/copy")
@need(TEACHER)
def lessons_copy(user, lesson_id):
    import lessons
    data = request.get_json(silent=True) or {}
    try:
        return jsonify({"ok": True, "id": lessons.copy(user, lesson_id, str(data.get("cls", "")))})
    except AccountError as e:
        return error(str(e))


@bp.post("/api/topics/copy")
@need(TEACHER)
def topics_copy(user):
    """Темы теории из одного своего класса в другой: все или выбранные (ids)."""
    import theory
    data = request.get_json(silent=True) or {}
    ids = data.get("ids") if isinstance(data.get("ids"), list) else None
    try:
        copied, skipped = theory.copy(user, str(data.get("from_cls", "")), str(data.get("to_cls", "")), ids)
    except (AccountError, ValueError, TypeError) as e:
        return error(str(e) if isinstance(e, AccountError) else "Неверный запрос.")
    return jsonify({"ok": True, "copied": copied, "skipped": skipped})


@bp.post("/api/homework/<int:hw_id>/copy")
@need(TEACHER)
def homework_copy(user, hw_id):
    data = request.get_json(silent=True) or {}
    try:
        cls, title, due, new_id = accounts.copy_homework(user["id"], hw_id, str(data.get("cls", "")))
    except AccountError as e:
        return error(str(e))
    bell.safely(bell.new_homework, new_id)
    import reminders
    reminders.safely(reminders.new_homework, cls, title, due or "")
    return jsonify({"ok": True})


@bp.get("/api/lesson-of-day")
@need()
def lesson_of_day(user):
    """Урок дня: ученику — его класса, учителю — класса ?cls=."""
    import lessons
    cls = user["cls"] if user["role"] == STUDENT else request.args.get("cls", "")
    if user["role"] != STUDENT and not accounts.teaches(user["id"], cls):
        return not_my_class()
    return jsonify({"ok": True, "lesson": lessons.lesson_of_day(accounts.normalize_class(cls))})


# ---------- Настройки и Telegram ----------

@bp.get("/api/settings")
@need()
def settings_get(user):
    import reminders
    return jsonify({"ok": True, "settings": reminders.get_settings(user)})


@bp.post("/api/settings")
@need()
def settings_save(user):
    import reminders
    return jsonify({"ok": True, "settings": reminders.save_settings(user, request.get_json(silent=True) or {})})


@bp.post("/api/settings/telegram")
@need()
def telegram_link(user):
    """Одноразовая ссылка на бота для подключения уведомлений."""
    import reminders
    if ratelimit.hit(f"tglink:{user['id']}", 10, 3600):
        return error("Слишком много попыток. Попробуйте через час.", 429)
    try:
        return jsonify({"ok": True, **reminders.link_start(user)})
    except AccountError as e:
        return error(str(e))


@bp.delete("/api/settings/telegram")
@need()
def telegram_unlink(user):
    import reminders
    reminders.unlink(user)
    return jsonify({"ok": True})


# ---------- Журнал успеваемости ----------

@bp.get("/api/gradebook")
@need(TEACHER)
def gradebook_view(user):
    import gradebook
    a = request.args
    try:
        return jsonify({"ok": True, **gradebook.build(user, a.get("cls", ""), a.get("from"), a.get("to"), a.get("subject"))})
    except AccountError as e:
        return error(str(e))


@bp.get("/api/gradebook.xlsx")
@need(TEACHER)
def gradebook_excel(user):
    """Журнал файлом Excel (открывается ссылкой, поэтому GET; данные только читаются)."""
    import gradebook
    a = request.args
    if ratelimit.hit(f"xlsx:{user['id']}", 30, 3600):
        return error("Слишком много выгрузок. Попробуйте через час.", 429)
    try:
        content, name = gradebook.xlsx(user, a.get("cls", ""), a.get("from"), a.get("to"), a.get("subject"))
    except AccountError as e:
        return error(str(e))
    response = send_file(io.BytesIO(content), as_attachment=True, download_name=name,
                         mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
    response.headers["Cache-Control"] = "no-store"
    return response


# ---------- Картинки в заданиях и фото решений ----------

@bp.post(IMAGE_UPLOAD)
@need()
def image_upload(user):
    """Учитель — картинка к заданию, ученик — фото решения. Возвращает имя картинки."""
    import images
    if ratelimit.hit(f"img:{user['id']}", 60, 3600):
        return error("Слишком много загрузок. Попробуйте через час.", 429)
    file = request.files.get("image")
    if file is None:
        return error("Выберите картинку.")
    try:
        return jsonify({"ok": True, "name": images.save(user, file.read(images.MAX_BYTES + 1))})
    except AccountError as e:
        return error(str(e))


@bp.get("/api/images/<name>")
@need()
def image_get(user, name):
    import images
    row = images.can_view(user, name)
    if row is None or not os.path.exists(images.path(name)):
        return error("Картинка не найдена.", 404)
    response = send_file(images.path(name), mimetype="image/png" if name.endswith(".png") else "image/jpeg", max_age=3600)
    response.headers["Cache-Control"] = "private, max-age=3600"
    return response


# ---------- Родители ----------

@bp.post("/api/parent-code")
@need(STUDENT)
def parent_code(user):
    """Ученик получает одноразовый код для родителя (7 дней)."""
    import parents
    if ratelimit.hit(f"pcode:{user['id']}", 10, 3600):
        return error("Слишком много кодов подряд. Попробуйте через час.", 429)
    return jsonify({"ok": True, **parents.new_code(user)})


@bp.get("/api/parents")
@need(STUDENT)
def my_parents(user):
    import parents
    return jsonify({"ok": True, "parents": parents.parents_of(user)})


@bp.delete("/api/parents/<int:parent_id>")
@need(STUDENT)
def unlink_parent(user, parent_id):
    """Ребёнок может отвязать родителя — тот перестанет видеть его успеваемость."""
    import parents
    parents.unlink(user, parent_id)
    return jsonify({"ok": True})


@bp.get("/api/parent/children")
@need(PARENT)
def parent_children(user):
    import parents
    return jsonify({"ok": True, "children": parents.children(user)})


@bp.post("/api/parent/link")
@need(PARENT)
def parent_link(user):
    import parents
    if ratelimit.hit(f"plink:{user['id']}", 10, 3600) or ratelimit.hit(f"plink-ip:{ip()}", 30, 3600):
        return error("Слишком много попыток. Попробуйте через час.", 429)
    try:
        parents.link(user["id"], (request.get_json(silent=True) or {}).get("code"))
    except AccountError as e:
        return error(str(e))
    return jsonify({"ok": True})


@bp.get("/api/parent/child/<int:child_id>")
@need(PARENT)
def parent_child(user, child_id):
    import parents
    try:
        return jsonify({"ok": True, **parents.summary(user, child_id)})
    except AccountError as e:
        return error(str(e), 404)


# ---------- Предметы учителя ----------

@bp.get("/api/subjects")
def subjects_list():
    """Подсказки для поля «Предмет» (учитель может вписать и свой)."""
    return jsonify({"ok": True, "subjects": accounts.SUBJECTS})


@bp.post("/api/profile/subjects")
@need(TEACHER)
def subjects_save(user):
    try:
        subjects = accounts.set_subjects(user["id"], (request.get_json(silent=True) or {}).get("subjects"))
    except AccountError as e:
        return error(str(e))
    return jsonify({"ok": True, "subjects": subjects})


# ---------- Раздел «Проверка» (учитель) ----------

@bp.get("/api/check/overview")
@need(TEACHER)
def check_overview(user):
    import checking
    return jsonify({"ok": True, **checking.overview(user)})


@bp.get("/api/check/homework")
@need(TEACHER)
def check_homework_list(user):
    import checking
    try:
        return jsonify({"ok": True, "homework": checking.class_homework(user, request.args.get("cls", ""),
                                                                         request.args.get("subject", ""))})
    except AccountError as e:
        return error(str(e))


@bp.get("/api/check/hw/<int:hw_id>")
@need(TEACHER)
def check_homework_students(user, hw_id):
    import checking
    try:
        return jsonify({"ok": True, **checking.homework_students(user, hw_id)})
    except AccountError as e:
        return error(str(e), 404)


@bp.get("/api/check/hw/<int:hw_id>/student/<int:student_id>")
@need(TEACHER)
def check_student_work(user, hw_id, student_id):
    import checking
    try:
        return jsonify({"ok": True, **checking.student_work(user, hw_id, student_id)})
    except AccountError as e:
        return error(str(e), 404)


# ---------- Оценки 2–5 ----------

@bp.post("/api/grades")
@need(TEACHER)
def grade_set(user):
    """Учитель ставит оценку за ДЗ или урок (grade: 2–5) или убирает её (grade: null — снова автоматическая)."""
    import grading
    data = request.get_json(silent=True) or {}
    try:
        grade = grading.set_grade(user, str(data.get("kind", "")), int(data.get("item_id", 0)),
                                  int(data.get("student_id", 0)), data.get("grade"))
    except (AccountError, ValueError, TypeError) as e:
        return error(str(e) if isinstance(e, AccountError) else "Неверный запрос.")
    bell.safely(bell.graded, str(data.get("kind", "")), int(data.get("item_id", 0)), int(data.get("student_id", 0)), grade)
    return jsonify({"ok": True, "grade": grade})


@bp.get("/api/grades/scale")
@need(TEACHER)
def grade_scale_get(user):
    import grading
    t5, t4, t3 = grading.scale(user["id"])
    return jsonify({"ok": True, "scale": {"t5": t5, "t4": t4, "t3": t3}, "default": dict(zip(("t5", "t4", "t3"), grading.DEFAULT_SCALE))})


@bp.post("/api/grades/scale")
@need(TEACHER)
def grade_scale_set(user):
    """Пороги автоматической оценки: от скольки процентов 5, 4 и 3."""
    import grading
    data = request.get_json(silent=True) or {}
    try:
        return jsonify({"ok": True, "scale": grading.set_scale(user["id"], data.get("t5"), data.get("t4"), data.get("t3"))})
    except AccountError as e:
        return error(str(e))


# ---------- Уведомления на сайте (колокольчик) ----------

@bp.get("/api/notifications/count")
@need()
def bell_count(user):
    return jsonify({"ok": True, "unread": bell.unread(user)})


@bp.get("/api/notifications")
@need()
def bell_list(user):
    return jsonify({"ok": True, **bell.list_for(user)})


@bp.post("/api/notifications/read")
@need()
def bell_read(user):
    """{"ids": [1, 2]} — отметить эти; {"all": true} — все."""
    data = request.get_json(silent=True) or {}
    try:
        n = bell.mark_read(user, None if data.get("all") else list(data.get("ids") or []))
    except (ValueError, TypeError):
        return error("Неверный запрос.")
    return jsonify({"ok": True, "marked": n})


# ---------- Календарь сроков ----------

@bp.get("/api/calendar")
@need()
def calendar_month(user):
    import calendar_page
    try:
        return jsonify({"ok": True, **calendar_page.month(user, request.args.get("month", ""), request.args.get("cls", ""),
                                                          request.args.get("child", ""))})
    except (AccountError, ValueError) as e:
        return error(str(e) if isinstance(e, AccountError) else "Неверный запрос.")


@bp.get("/api/calendar.ics")
@need()
def calendar_ics(user):
    import calendar_page
    try:
        text = calendar_page.ics(user, request.args.get("child", ""), request.args.get("cls", ""))
    except (AccountError, ValueError) as e:
        return error(str(e) if isinstance(e, AccountError) else "Неверный запрос.")
    return Response(text, mimetype="text/calendar",
                    headers={"Content-Disposition": 'attachment; filename="vektor-deadlines.ics"', "Cache-Control": "no-store"})
