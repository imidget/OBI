"""Аккаунты, домашние задания и баллы платформы — на сервере.

Раньше всё это хранилось в браузере (localStorage), и любой мог:
зарегистрироваться учителем, подсмотреть ответы к ДЗ или поменять себе баллы.
Теперь браузер только показывает данные, а решает всё сервер:
- пароли хранятся как хэши (scrypt), сравниваются на сервере;
- учителем можно зарегистрироваться только с кодом приглашения из .env;
- ученик получает задания БЕЗ ответов, проверка и баллы — на сервере.
"""

import hmac
import json
import os
import re
import secrets
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from werkzeug.security import check_password_hash, generate_password_hash

from db import connect

MOSCOW = ZoneInfo("Europe/Moscow")
STUDENT, TEACHER = "student", "teacher"
MIN_PASSWORD = {STUDENT: 6, TEACHER: 10}
MAX_CLASS_SIZE = 40  # не больше 40 учеников в одном классе
POINTS_ON_TIME, POINTS_LATE = 10, 5  # баллы за задание: вовремя / опоздание до 24 часов

CLASS_PATTERN = re.compile(r"^(\d{1,2})([А-ЯЁ])$")
NAME_PATTERN = re.compile(r"^[A-Za-zА-ЯЁа-яё][A-Za-zА-ЯЁа-яё' -]{0,39}$")

# Подделка хэша для несуществующего аккаунта: проверка пароля занимает столько же
# времени, и по скорости ответа нельзя узнать, есть ли такой аккаунт.
_DUMMY_HASH = generate_password_hash("не-пароль")


class AccountError(Exception):
    """Ошибка, текст которой можно показать пользователю."""


# ---------- Нормализация ----------

def norm(text):
    return re.sub(r"\s+", " ", (text or "").strip().lower().replace("ё", "е"))


def normalize_class(cls):
    """«9 б», «9b», «9Б» → «9Б». Неправильный класс → AccountError."""
    text = re.sub(r"\s", "", (cls or "")).upper()
    text = text.translate(str.maketrans("ABVG", "АБВГ"))  # латинские буквы, похожие на русские
    if not CLASS_PATTERN.match(text) or not 1 <= int(text[:-1]) <= 11:
        raise AccountError("Класс укажите так: номер и буква, например 9Б.")
    return text


def student_key(surname, name, cls):
    return f"{norm(surname)}|{norm(name)}|{normalize_class(cls).lower()}"


def teacher_key(surname, name, patronymic):
    return f"{norm(surname)}|{norm(name)}|{norm(patronymic)}"


def full_name(row):
    """«Иванова Мария Петровна» (отчество — если есть)."""
    return " ".join(x for x in (row["surname"], row["name"], row["patronymic"]) if x)


def public_user(row):
    """Что о пользователе можно отдать в браузер (без хэша пароля)."""
    if row is None:
        return None
    user = {"id": row["id"], "role": row["role"]}
    if row["role"] == STUDENT:
        user.update(surname=row["surname"], name=row["name"], cls=row["cls"], pts=row["pts"],
                    emoji=row["emoji"] or "", photo=bool(row["photo"]))
    else:
        user.update(surname=row["surname"], name=row["name"], patronymic=row["patronymic"] or "")
    user["must_change"] = bool(row["must_change"])
    return user


def get_user(user_id):
    with connect() as conn:
        return conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()


def display_name(row):
    """«Иванов Пётр, 9Б» или «учитель Иванова Мария Петровна» — для панели сотрудника."""
    if row is None:
        return None
    if row["role"] == STUDENT:
        return f"{row['surname']} {row['name']}, {row['cls']}"
    return f"учитель {full_name(row)}"


# ---------- Код приглашения учителей ----------

def invite_code():
    """Действующий код: заданный администратором в админке, иначе из .env. Пусто — регистрация закрыта."""
    with connect() as conn:
        row = conn.execute("SELECT value FROM settings WHERE key = 'invite_code'").fetchone()
    return row["value"] if row else os.getenv("TEACHER_INVITE_CODE", "")


def set_invite_code(value):
    """value — новый код; "" — закрыть регистрацию учителей; None — вернуть код из .env."""
    with connect() as conn:
        if value is None:
            conn.execute("DELETE FROM settings WHERE key = 'invite_code'")
        else:
            conn.execute("INSERT OR REPLACE INTO settings VALUES ('invite_code', ?)", (value,))


# ---------- Регистрация и вход ----------

def register(role, data):
    """Создаёт аккаунт. Возвращает строку пользователя или поднимает AccountError."""
    password = data.get("pw") or ""
    surname, name = (data.get("surname") or "").strip(), (data.get("name") or "").strip()
    if not NAME_PATTERN.match(surname) or not NAME_PATTERN.match(name):
        raise AccountError("Фамилия и имя — только буквы, до 40 символов.")
    if role == STUDENT:
        cls = normalize_class(data.get("cls"))
        key = student_key(surname, name, cls)
        fields = {"cls": cls, "patronymic": None}
    elif role == TEACHER:
        invite = invite_code()
        if not invite:
            raise AccountError("Регистрация учителей закрыта. Обратитесь к администратору платформы.")
        if not hmac.compare_digest((data.get("code") or "").strip().encode(), invite.encode()):
            raise AccountError("Неверный код приглашения для учителя.")
        patronymic = (data.get("patronymic") or "").strip()
        if patronymic and not NAME_PATTERN.match(patronymic):
            raise AccountError("Отчество — только буквы, до 40 символов.")
        key = teacher_key(surname, name, patronymic)
        fields = {"cls": None, "patronymic": patronymic or None}
    else:
        raise AccountError("Неизвестная роль.")

    if len(password) < MIN_PASSWORD[role]:
        raise AccountError(f"Пароль должен быть не короче {MIN_PASSWORD[role]} символов.")
    if len(password) > 200:
        raise AccountError("Слишком длинный пароль.")

    with connect() as conn:
        exists = conn.execute("SELECT 1 FROM users WHERE role = ? AND key = ?", (role, key)).fetchone()
        if role == STUDENT and not exists:
            size = conn.execute("SELECT COUNT(*) FROM users WHERE role = ? AND cls = ?",
                                (STUDENT, fields["cls"])).fetchone()[0]
            if size >= MAX_CLASS_SIZE:
                raise AccountError(f"В классе {fields['cls']} уже {MAX_CLASS_SIZE} учеников — это максимум. "
                                   "Проверьте класс или обратитесь к учителю.")
        if exists:
            raise AccountError("Такой аккаунт уже есть. Перейдите во вкладку «Вход».")
        cur = conn.execute(
            "INSERT INTO users (role, key, surname, name, patronymic, cls, pw_hash, created) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (role, key, surname, name, fields["patronymic"], fields["cls"],
             generate_password_hash(password), datetime.now().isoformat(timespec="seconds")),
        )
        return conn.execute("SELECT * FROM users WHERE id = ?", (cur.lastrowid,)).fetchone()


def login_key(role, data):
    """Ключ аккаунта из формы входа (нужен и для проверки пароля, и для лимита попыток)."""
    if role == STUDENT:
        return student_key(data.get("surname"), data.get("name"), data.get("cls"))
    if role == TEACHER:
        return teacher_key(data.get("surname"), data.get("name"), data.get("patronymic"))
    raise AccountError("Неизвестная роль.")


def login(role, data):
    """Проверяет пароль. Возвращает строку пользователя или None."""
    key = login_key(role, data)
    with connect() as conn:
        row = conn.execute("SELECT * FROM users WHERE role = ? AND key = ?", (role, key)).fetchone()
    password = data.get("pw") or ""
    if row is None:
        check_password_hash(_DUMMY_HASH, password)  # то же время, что и для настоящего аккаунта
        return None
    return row if check_password_hash(row["pw_hash"], password) else None


# ---------- Смена и сброс пароля ----------

def _check_new_password(role, password):
    if len(password) < MIN_PASSWORD[role]:
        raise AccountError(f"Пароль должен быть не короче {MIN_PASSWORD[role]} символов.")
    if len(password) > 200:
        raise AccountError("Слишком длинный пароль.")


def change_password(user_row, old_password, new_password):
    """Смена пароля. Старый не спрашиваем, только если человек вошёл по временному паролю."""
    if not user_row["must_change"] and not check_password_hash(user_row["pw_hash"], old_password or ""):
        raise AccountError("Текущий пароль введён неверно.")
    _check_new_password(user_row["role"], new_password or "")
    if check_password_hash(user_row["pw_hash"], new_password):
        raise AccountError("Новый пароль должен отличаться от старого.")
    with connect() as conn:
        conn.execute("UPDATE users SET pw_hash = ?, must_change = 0, pw_ver = pw_ver + 1 WHERE id = ?",
                     (generate_password_hash(new_password), user_row["id"]))
    return get_user(user_row["id"])


# Без похожих символов (0/О, 1/l/I), чтобы временный пароль было легко продиктовать
_TEMP_ALPHABET = "abcdefghjkmnpqrstuvwxyz23456789"


def temp_password():
    return "-".join("".join(secrets.choice(_TEMP_ALPHABET) for _ in range(4)) for _ in range(3))


def reset_password(user_id, role=STUDENT):
    """Ставит временный пароль. Возвращает его — показать один раз и сообщить человеку лично."""
    password = temp_password()
    with connect() as conn:
        cur = conn.execute(
            "UPDATE users SET pw_hash = ?, must_change = 1, pw_ver = pw_ver + 1 WHERE id = ? AND role = ?",
            (generate_password_hash(password), user_id, role))
        if cur.rowcount != 1:
            raise AccountError("Пользователь не найден.")
    return password


# ---------- Домашние задания ----------

def points_for(due, now=None):
    """Баллы за задание: срок — конец указанного дня по Москве (23:59:59)."""
    if not due:
        return POINTS_ON_TIME
    now = now or datetime.now(MOSCOW)
    deadline = datetime.fromisoformat(due + "T23:59:59").replace(tzinfo=MOSCOW)
    if now <= deadline:
        return POINTS_ON_TIME
    if now <= deadline + timedelta(hours=24):
        return POINTS_LATE
    return 0


def _clean_tasks(tasks):
    clean = []
    for t in tasks or []:
        if not isinstance(t, dict):
            continue
        q, a = str(t.get("q", "")).strip(), str(t.get("a", "")).strip()
        if q and a:
            clean.append({"q": q[:2000], "a": a[:100], "s": str(t.get("s", "")).strip()[:2000]})
    return clean[:50]


def add_homework(teacher_id, data):
    cls = normalize_class(data.get("cls"))
    title = (data.get("title") or "").strip()[:200]
    text = (data.get("text") or "").strip()[:5000]
    due = (data.get("due") or "").strip()
    tasks = _clean_tasks(data.get("tasks"))
    if not title:
        raise AccountError("Введите название задания.")
    if not tasks and not text:
        raise AccountError("Отметьте задания из банка или напишите описание.")
    if due:
        try:
            datetime.strptime(due, "%Y-%m-%d")
        except ValueError:
            raise AccountError("Неверная дата срока сдачи.")
    with connect() as conn:
        conn.execute(
            "INSERT INTO homework (cls, title, text, due, tasks, created_by, created) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (cls, title, text, due, json.dumps(tasks, ensure_ascii=False), teacher_id,
             datetime.now().isoformat(timespec="seconds")),
        )


def delete_homework(hw_id):
    with connect() as conn:
        conn.execute("DELETE FROM homework WHERE id = ?", (hw_id,))
        conn.execute("DELETE FROM solved WHERE hw_id = ?", (hw_id,))
        conn.execute("DELETE FROM extensions WHERE hw_id = ?", (hw_id,))


def personal_due(conn, hw_row, user_id):
    """Срок сдачи для ученика: личный (продление), если есть, иначе общий."""
    ext = conn.execute("SELECT due, source FROM extensions WHERE hw_id = ? AND user_id = ?",
                       (hw_row["id"], user_id)).fetchone()
    return (ext["due"], ext["source"]) if ext else (hw_row["due"], None)


def list_homework(cls, with_answers, user_id=None):
    """Задания класса. Ученику — без ответов и решений, зато с отметкой, что решено, и личным сроком."""
    cls = normalize_class(cls)
    with connect() as conn:
        rows = conn.execute("SELECT * FROM homework WHERE cls = ? ORDER BY id DESC", (cls,)).fetchall()
        solved, dues = set(), {}
        if user_id:
            solved = {(r["hw_id"], r["idx"]) for r in conn.execute(
                "SELECT hw_id, idx FROM solved WHERE user_id = ?", (user_id,))}
            dues = {r["id"]: personal_due(conn, r, user_id) for r in rows}
    result = []
    for r in rows:
        tasks = json.loads(r["tasks"])
        if not with_answers:
            tasks = [{"q": t["q"], "solved": (r["id"], i) in solved} for i, t in enumerate(tasks)]
        item = {"id": r["id"], "title": r["title"], "text": r["text"], "due": r["due"], "tasks": tasks}
        if user_id:
            item["due"], item["extended"] = dues[r["id"]]
        result.append(item)
    return result


def check_answer(user_row, hw_id, idx, answer):
    """Проверяет ответ ученика и начисляет баллы (один раз за задание)."""
    with connect() as conn:
        hw = conn.execute("SELECT * FROM homework WHERE id = ?", (hw_id,)).fetchone()
        if hw is None or hw["cls"] != user_row["cls"]:
            raise AccountError("Задание не найдено.")
        tasks = json.loads(hw["tasks"])
        if not 0 <= idx < len(tasks):
            raise AccountError("Задание не найдено.")
        task = tasks[idx]
        given = str(answer or "").replace(",", ".").strip()
        expected = task["a"].replace(",", ".").strip()
        if given != expected:
            hint = task["s"].split(".")[0].split(":")[0] if task["s"] else ""
            return {"correct": False, "hint": hint}

        # Отметка «решено» и баллы сохраняются вместе. INSERT OR IGNORE не даст начислить
        # баллы дважды, даже если ученик нажмёт «Проверить» два раза одновременно.
        conn.execute("BEGIN IMMEDIATE")
        try:
            pts_for_task = points_for(personal_due(conn, hw, user_row["id"])[0])
            cur = conn.execute("INSERT OR IGNORE INTO solved VALUES (?, ?, ?, ?, ?)",
                               (user_row["id"], hw_id, idx, pts_for_task,
                                datetime.now().isoformat(timespec="seconds")))
            already = cur.rowcount == 0
            awarded = 0 if already else pts_for_task
            if awarded:
                conn.execute("UPDATE users SET pts = pts + ? WHERE id = ?", (awarded, user_row["id"]))
                conn.execute("INSERT INTO points_log (user_id, delta, reason, created) VALUES (?, ?, ?, ?)",
                             (user_row["id"], awarded, f"Домашнее задание «{hw['title']}», задание {idx + 1}",
                              datetime.now().isoformat(timespec="seconds")))
            conn.execute("COMMIT")
        except Exception:
            conn.execute("ROLLBACK")
            raise
        pts = conn.execute("SELECT pts FROM users WHERE id = ?", (user_row["id"],)).fetchone()["pts"]
    return {"correct": True, "solution": task["s"], "already": bool(already), "awarded": awarded, "pts": pts}


# ---------- Рейтинг, ученики, прогресс ----------

def rating(cls):
    cls = normalize_class(cls)
    with connect() as conn:
        rows = conn.execute(
            "SELECT id, surname, name, pts, emoji, photo FROM users WHERE role = ? AND cls = ? "
            "ORDER BY pts DESC, surname COLLATE NOCASE", (STUDENT, cls)).fetchall()
    rows = sorted(rows, key=lambda r: (-r["pts"], r["surname"].lower()))  # NOCASE не знает русских букв
    return [{"id": r["id"], "surname": r["surname"], "name": r["name"], "pts": r["pts"],
             "emoji": r["emoji"] or "", "photo": bool(r["photo"])} for r in rows]


# ---------- Классы учителя ----------

def _class_order(c):
    return (int(c[:-1]), c[-1])


def teacher_classes(teacher_id):
    """Классы, которые ведёт учитель, по порядку: 5А, 5Б, 10А…"""
    with connect() as conn:
        rows = conn.execute("SELECT cls FROM teacher_classes WHERE teacher_id = ?", (teacher_id,)).fetchall()
    return sorted((r["cls"] for r in rows), key=_class_order)


def teaches(teacher_id, cls):
    """Ведёт ли учитель этот класс."""
    try:
        cls = normalize_class(cls)
    except AccountError:
        return False
    with connect() as conn:
        return conn.execute("SELECT 1 FROM teacher_classes WHERE teacher_id = ? AND cls = ?",
                            (teacher_id, cls)).fetchone() is not None


def add_teacher_class(teacher_id, cls):
    cls = normalize_class(cls)
    with connect() as conn:
        count = conn.execute("SELECT COUNT(*) FROM teacher_classes WHERE teacher_id = ?", (teacher_id,)).fetchone()[0]
        if count >= 40:
            raise AccountError("Слишком много классов: не больше 40.")
        conn.execute("INSERT OR IGNORE INTO teacher_classes VALUES (?, ?)", (teacher_id, cls))
    return cls


def remove_teacher_class(teacher_id, cls):
    with connect() as conn:
        conn.execute("DELETE FROM teacher_classes WHERE teacher_id = ? AND cls = ?",
                     (teacher_id, normalize_class(cls)))


def class_teachers(cls):
    """Учителя класса — для ученика: «Мария Петровна»."""
    with connect() as conn:
        rows = conn.execute(
            "SELECT u.* FROM teacher_classes tc JOIN users u ON u.id = tc.teacher_id WHERE tc.cls = ?",
            (cls,)).fetchall()
    return sorted(" ".join(x for x in (r["name"], r["patronymic"]) if x) for r in rows)


def students(teacher_id):
    """Ученики классов, которые ведёт учитель."""
    with connect() as conn:
        rows = conn.execute(
            "SELECT u.id, u.surname, u.name, u.cls FROM users u "
            "JOIN teacher_classes tc ON tc.cls = u.cls AND tc.teacher_id = ? "
            "WHERE u.role = ?", (teacher_id, STUDENT)).fetchall()
    return sorted((dict(r) for r in rows),
                  key=lambda r: (_class_order(r["cls"]), r["surname"].lower(), r["name"].lower()))


def teaches_student(teacher_id, student_id):
    student = get_user(student_id)
    return student is not None and student["role"] == STUDENT and teaches(teacher_id, student["cls"])


def homework_class(hw_id):
    with connect() as conn:
        row = conn.execute("SELECT cls FROM homework WHERE id = ?", (hw_id,)).fetchone()
    return row["cls"] if row else None


def progress(cls):
    """Для учителя: какие задания ДЗ решил каждый ученик класса."""
    cls = normalize_class(cls)
    with connect() as conn:
        studs = conn.execute("SELECT id, surname, name FROM users WHERE role = ? AND cls = ?",
                             (STUDENT, cls)).fetchall()
        done = {}
        for r in conn.execute(
                "SELECT s.user_id, s.hw_id, s.idx FROM solved s JOIN users u ON u.id = s.user_id WHERE u.cls = ?",
                (cls,)):
            done.setdefault(r["user_id"], []).append(f"{r['hw_id']}_{r['idx']}")
    studs = sorted(studs, key=lambda r: (r["surname"].lower(), r["name"].lower()))
    return [{"surname": s["surname"], "name": s["name"], "done": done.get(s["id"], [])} for s in studs]
