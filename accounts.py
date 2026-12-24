"""Аккаунты, домашние задания и баллы платформы — на сервере.

Раньше всё это хранилось в браузере (localStorage), и любой мог:
зарегистрироваться учителем, подсмотреть ответы к ДЗ или поменять себе баллы.
Теперь браузер только показывает данные, а решает всё сервер:
- пароли хранятся как хэши (scrypt), сравниваются на сервере;
- учителем можно зарегистрироваться только с кодом приглашения из .env, учеником — с кодом класса;
- ученик получает задания БЕЗ ответов, проверка и баллы — на сервере.
"""

import hmac
import json
import os
import re
import secrets
from datetime import datetime, timedelta

from werkzeug.security import check_password_hash, generate_password_hash

import answers
from clock import MOSCOW, now_iso
from db import connect

STUDENT, TEACHER, PARENT = "student", "teacher", "parent"
MIN_PASSWORD = {STUDENT: 6, TEACHER: 10, PARENT: 8}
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


def parent_key(surname, name, patronymic):
    return f"{norm(surname)}|{norm(name)}|{norm(patronymic)}"


def full_name(row):
    """«Иванова Мария Петровна» (отчество — если есть)."""
    return " ".join(x for x in (row["surname"], row["name"], row["patronymic"]) if x)


# ---------- Предметы учителя ----------
# Подсказки при вводе. Учитель может вписать и свой предмет, которого нет в списке.
SUBJECTS = ["Математика", "Алгебра", "Геометрия", "Вероятность и статистика", "Русский язык", "Литература",
            "Литературное чтение", "Английский язык", "Немецкий язык", "Французский язык", "Китайский язык",
            "История", "Обществознание", "География", "Биология", "Химия", "Физика", "Информатика",
            "Окружающий мир", "Основы безопасности и защиты Родины", "Физическая культура", "Музыка",
            "Изобразительное искусство", "Труд (технология)", "Родной язык", "Астрономия", "Экономика", "Право",
            "Индивидуальный проект"]
SUBJECT_PATTERN = re.compile(r"^[A-Za-zА-Яа-яЁё0-9][A-Za-zА-Яа-яЁё0-9 ().,+\-]{0,59}$")
MAX_SUBJECTS = 6


def clean_subject(value):
    """Один предмет: пробелы схлопываются, первая буква заглавная. Пусто — None."""
    s = " ".join(str(value or "").split())
    if not s:
        return None
    if not SUBJECT_PATTERN.match(s):
        raise AccountError("Название предмета — буквы и цифры, до 60 символов.")
    known = {k.lower(): k for k in SUBJECTS}
    return known.get(s.lower(), s[0].upper() + s[1:])


def clean_subjects(raw):
    """Список предметов из списка или строки «Алгебра, Геометрия». Повторы убираются."""
    parts = raw if isinstance(raw, list) else re.split(r"[,;\n]", str(raw or ""))
    result = []
    for p in parts:
        s = clean_subject(p)
        if s and s.lower() not in {x.lower() for x in result}:
            result.append(s)
    if len(result) > MAX_SUBJECTS:
        raise AccountError(f"Не больше {MAX_SUBJECTS} предметов.")
    return result


def subjects_of(row):
    try:
        return json.loads(row["subjects"] or "[]") if row is not None and "subjects" in row.keys() else []
    except ValueError:
        return []


def set_subjects(teacher_id, raw):
    subjects = clean_subjects(raw)
    if not subjects:
        raise AccountError("Укажите хотя бы один предмет.")
    with connect() as conn:
        conn.execute("UPDATE users SET subjects = ? WHERE id = ?", (json.dumps(subjects, ensure_ascii=False), teacher_id))
    return subjects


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
        if row["role"] == TEACHER:
            user["subjects"] = subjects_of(row)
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

def check_class_code(cls, code):
    """Подходит ли код к классу (иначе — roster.WrongClassCode)."""
    import roster
    roster.check_code(cls, code)


def register(role, data):
    """Создаёт аккаунт. Возвращает строку пользователя или поднимает AccountError."""
    password = data.get("pw") or ""
    surname, name = (data.get("surname") or "").strip(), (data.get("name") or "").strip()
    if not NAME_PATTERN.match(surname) or not NAME_PATTERN.match(name):
        raise AccountError("Фамилия и имя — только буквы, до 40 символов.")
    if role == STUDENT:
        cls = normalize_class(data.get("cls"))
        check_class_code(cls, data.get("code"))  # код класса даёт учитель: посторонний в класс не попадёт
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
        subjects = clean_subjects(data.get("subjects"))
        if not subjects:
            raise AccountError("Укажите предмет, который вы ведёте.")
        fields = {"cls": None, "patronymic": patronymic or None, "subjects": json.dumps(subjects, ensure_ascii=False)}
    elif role == PARENT:
        import parents
        parents.check_code(data.get("code"))  # родитель регистрируется только с кодом от ребёнка
        patronymic = (data.get("patronymic") or "").strip()
        if patronymic and not NAME_PATTERN.match(patronymic):
            raise AccountError("Отчество — только буквы, до 40 символов.")
        key = parent_key(surname, name, patronymic)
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
        if exists and role == STUDENT:
            raise AccountError(f"В {fields['cls']} уже есть {surname} {name}. Если это вы — перейдите во вкладку «Вход». "
                               "Если вы тёзка, впишите в поле «Имя» имя и отчество.")
        if exists:
            raise AccountError("Такой аккаунт уже есть. Перейдите во вкладку «Вход».")
        cur = conn.execute(
            "INSERT INTO users (role, key, surname, name, patronymic, cls, pw_hash, created, subjects) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (role, key, surname, name, fields["patronymic"], fields["cls"],
             generate_password_hash(password), now_iso(), fields.get("subjects")),
        )
        new_id = cur.lastrowid
    if role == PARENT:
        import parents
        try:
            parents.link(new_id, data.get("code"))
        except AccountError:
            with connect() as conn:  # код успели использовать — аккаунт без ребёнка не оставляем
                conn.execute("DELETE FROM users WHERE id = ?", (new_id,))
            raise
    return get_user(new_id)


def login_key(role, data):
    """Ключ аккаунта из формы входа (нужен и для проверки пароля, и для лимита попыток)."""
    if role == STUDENT:
        return student_key(data.get("surname"), data.get("name"), data.get("cls"))
    if role == TEACHER:
        return teacher_key(data.get("surname"), data.get("name"), data.get("patronymic"))
    if role == PARENT:
        return parent_key(data.get("surname"), data.get("name"), data.get("patronymic"))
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


LINK_PATTERN = re.compile(r"^https://[^\s<>\"']{4,500}$")


def fit(text, limit, what):
    """Текст без пробелов по краям. Слишком длинный — понятная ошибка: раньше конец молча отрезался."""
    text = str(text or "").strip()
    if len(text) > limit:
        nice = f"{limit:,}".replace(",", " ")
        raise AccountError(f"{what}: слишком длинный текст ({len(text)} символов), можно не больше {nice}.")
    return text


def _clean_tasks(tasks):
    """Задания ДЗ. type "number" — ответ проверяется автоматически, "text" — развёрнутый, проверяет учитель."""
    clean = []
    for n, t in enumerate(tasks or [], 1):
        if not isinstance(t, dict):
            continue
        q, a = str(t.get("q", "")).strip(), str(t.get("a", "")).strip()
        kind = "text" if t.get("type") == "text" else "number"
        if q and (a or kind == "text"):
            item = {"q": fit(q, 2000, f"Задание {n}"), "a": a[:100] if kind == "number" else "",
                    "s": fit(t.get("s"), 2000, f"Решение к заданию {n}"),
                    "type": kind}
            if t.get("img"):
                import images
                item["img"] = images.check_task_image(str(t["img"]))
            clean.append(item)
    if len(clean) > 50:
        raise AccountError("Не больше 50 заданий в одном ДЗ.")
    return clean


def _clean_link(link):
    link = (link or "").strip()
    if link and not LINK_PATTERN.match(link):
        raise AccountError("Ссылка на материал должна начинаться с https://")
    return link or None


def _check_due(due):
    if due:
        try:
            datetime.strptime(due, "%Y-%m-%d")
        except ValueError:
            raise AccountError("Неверная дата срока сдачи.")
    return due


def add_homework(teacher_id, data):
    cls = normalize_class(data.get("cls"))
    title = (data.get("title") or "").strip()[:200]
    text = fit(data.get("text"), 5000, "Описание")
    due = (data.get("due") or "").strip()
    tasks = _clean_tasks(data.get("tasks"))
    link = _clean_link(data.get("link"))
    if not title:
        raise AccountError("Введите название задания.")
    if not tasks and not text:
        raise AccountError("Отметьте задания из банка или напишите описание.")
    _check_due(due)
    subject = _homework_subject(teacher_id, data.get("subject"))
    student_id = data.get("student_id") or None
    if student_id:  # ДЗ отдельному ученику — он должен быть из этого класса
        student = get_user(int(student_id))
        if student is None or student["role"] != STUDENT or student["cls"] != cls:
            raise AccountError("Ученик не из этого класса.")
        student_id = student["id"]
    with connect() as conn:
        return conn.execute(
            "INSERT INTO homework (cls, title, text, due, tasks, created_by, created, link, student_id, subject) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (cls, title, text, due, json.dumps(tasks, ensure_ascii=False), teacher_id,
             now_iso(), link, student_id, subject),
        ).lastrowid


def _homework_subject(teacher_id, wanted):
    return pick_subject(teacher_id, wanted)


def pick_subject(teacher_id, wanted):
    """Предмет ДЗ, урока или темы — один из предметов учителя. Если предмет у учителя один, он подставляется сам."""
    mine = subjects_of(get_user(teacher_id))
    if not mine:
        return clean_subject(wanted)  # старый аккаунт без предметов — как указано (или без предмета)
    if not wanted:
        if len(mine) == 1:
            return mine[0]
        raise AccountError("Выберите предмет.")
    s = clean_subject(wanted)
    match = next((m for m in mine if m.lower() == (s or "").lower()), None)
    if match is None:
        raise AccountError("Это не ваш предмет. Добавить предмет можно в «Профиле».")
    return match


def update_homework(hw_id, data):
    """Учитель исправляет выданное ДЗ: название, описание, срок, ссылку — то, что пришло.
    Сами задания не меняются, чтобы не испортить уже проверенные ответы."""
    fields = {}
    if "title" in data:
        title = (data.get("title") or "").strip()[:200]
        if not title:
            raise AccountError("Введите название задания.")
        fields["title"] = title
    if "text" in data:
        fields["text"] = fit(data.get("text"), 5000, "Описание")
    if "due" in data:
        fields["due"] = _check_due((data.get("due") or "").strip())
    if "link" in data:
        fields["link"] = _clean_link(data.get("link"))
    if not fields:
        return
    with connect() as conn:
        conn.execute(f"UPDATE homework SET {', '.join(k + ' = ?' for k in fields)} WHERE id = ?", (*fields.values(), hw_id))


def delete_homework(hw_id):
    with connect() as conn:
        conn.execute("DELETE FROM homework WHERE id = ?", (hw_id,))
        conn.execute("DELETE FROM solved WHERE hw_id = ?", (hw_id,))
        conn.execute("DELETE FROM extensions WHERE hw_id = ?", (hw_id,))
        conn.execute("DELETE FROM submissions WHERE hw_id = ?", (hw_id,))


def personal_due(conn, hw_row, user_id):
    """Срок сдачи для ученика: личный (продление), если есть, иначе общий."""
    ext = conn.execute("SELECT due, source FROM extensions WHERE hw_id = ? AND user_id = ?",
                       (hw_row["id"], user_id)).fetchone()
    return (ext["due"], ext["source"]) if ext else (hw_row["due"], None)


def list_homework(cls, with_answers, user_id=None):
    """Задания класса. Ученику — без ответов и решений, зато с отметкой, что решено, и личным сроком."""
    cls = normalize_class(cls)
    with connect() as conn:
        if user_id:  # ученик видит ДЗ всему классу и выданные лично ему
            rows = conn.execute("SELECT * FROM homework WHERE cls = ? AND (student_id IS NULL OR student_id = ?) "
                                "ORDER BY id DESC", (cls, user_id)).fetchall()
        else:
            rows = conn.execute("SELECT h.*, u.surname AS s_surname, u.name AS s_name FROM homework h "
                                "LEFT JOIN users u ON u.id = h.student_id WHERE h.cls = ? ORDER BY h.id DESC", (cls,)).fetchall()
        teacher_ids = {r["created_by"] for r in rows if r["created_by"]}
        teacher_names = {t["id"]: full_name(t) for t in conn.execute(
            f"SELECT * FROM users WHERE id IN ({','.join('?' * len(teacher_ids))})", tuple(teacher_ids))} if teacher_ids else {}
        solved, dues, subs = set(), {}, {}
        if user_id:
            solved = {(r["hw_id"], r["idx"]) for r in conn.execute(
                "SELECT hw_id, idx FROM solved WHERE user_id = ?", (user_id,))}
            dues = {r["id"]: personal_due(conn, r, user_id) for r in rows}
            subs = {(r["hw_id"], r["idx"]): dict(r) for r in conn.execute(
                "SELECT hw_id, idx, answer, status, comment, photos FROM submissions WHERE user_id = ?", (user_id,))}
    result = []
    for r in rows:
        tasks = json.loads(r["tasks"])
        if not with_answers:
            view = []
            for i, t in enumerate(tasks):
                item = {"q": t["q"], "type": t.get("type", "number"), "solved": (r["id"], i) in solved}
                if t.get("img"):
                    item["img"] = t["img"]
                sub = subs.get((r["id"], i))
                if sub:  # развёрнутый ответ: что отправил и что сказал учитель
                    item.update(answer=sub["answer"], status=sub["status"], comment=sub["comment"],
                                photos=json.loads(sub["photos"] or "[]"))
                view.append(item)
            tasks = view
        item = {"id": r["id"], "title": r["title"], "text": r["text"], "due": r["due"], "tasks": tasks,
                "link": r["link"], "personal": r["student_id"] is not None,
                "subject": r["subject"] or "", "teacher": teacher_names.get(r["created_by"], ""),
                "teacher_id": r["created_by"], "created": r["created"]}
        if user_id:
            item["due"], item["extended"] = dues[r["id"]]
            item.update(_student_grade(r, tasks, item["due"], user_id))
        elif r["student_id"]:
            item["for_student"] = {"id": r["student_id"], "name": f"{r['s_surname']} {r['s_name']}"}
        result.append(item)
    return result


def _student_grade(hw, tasks, due, user_id):
    """Оценка ученика за ДЗ (ручная или по порогам), когда работа закончена."""
    import grading
    total, done = len(tasks), sum(1 for t in tasks if t["solved"])
    pending = sum(1 for t in tasks if t.get("status") == "pending" and not t["solved"])
    overdue = bool(due) and due < datetime.now(MOSCOW).date().isoformat()
    with connect() as conn:
        mg = grading.manual(conn, "hw", hw["id"], user_id)
    g = grading.homework_grade(done, total, pending, overdue, mg, grading.scale(hw["created_by"]))
    return {"grade": g["grade"], "grade_manual": g["manual"]}


def check_answer(user_row, hw_id, idx, answer):
    """Проверяет ответ ученика и начисляет баллы (один раз за задание)."""
    with connect() as conn:
        hw = conn.execute("SELECT * FROM homework WHERE id = ?", (hw_id,)).fetchone()
        if hw is None or hw["cls"] != user_row["cls"] or hw["student_id"] not in (None, user_row["id"]):
            raise AccountError("Задание не найдено.")
        tasks = json.loads(hw["tasks"])
        if not 0 <= idx < len(tasks):
            raise AccountError("Задание не найдено.")
        task = tasks[idx]
        if task.get("type") == "text":
            raise AccountError("Это задание с развёрнутым ответом — его проверяет учитель.")
        if not answers.same(answer, task["a"]):
            hint = task["s"].split(".")[0].split(":")[0] if task["s"] else ""
            return {"correct": False, "hint": hint}

        # Отметка «решено» и баллы сохраняются вместе. INSERT OR IGNORE не даст начислить
        # баллы дважды, даже если ученик нажмёт «Проверить» два раза одновременно.
        conn.execute("BEGIN IMMEDIATE")
        try:
            pts_for_task = points_for(personal_due(conn, hw, user_row["id"])[0])
            cur = conn.execute("INSERT OR IGNORE INTO solved VALUES (?, ?, ?, ?, ?)",
                               (user_row["id"], hw_id, idx, pts_for_task,
                                now_iso()))
            already = cur.rowcount == 0
            awarded = 0 if already else pts_for_task
            if awarded:
                conn.execute("UPDATE users SET pts = pts + ? WHERE id = ?", (awarded, user_row["id"]))
                conn.execute("INSERT INTO points_log (user_id, delta, reason, created) VALUES (?, ?, ?, ?)",
                             (user_row["id"], awarded, f"Домашнее задание «{hw['title']}», задание {idx + 1}",
                              now_iso()))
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


def request_teacher_class(teacher_id, cls):
    """Учитель просит добавить класс. Доступ к ученикам появится, когда заявку подтвердит администратор."""
    cls = normalize_class(cls)
    if teaches(teacher_id, cls):
        return cls
    with connect() as conn:
        count = conn.execute("SELECT (SELECT COUNT(*) FROM teacher_classes WHERE teacher_id = ?) + "
                             "(SELECT COUNT(*) FROM class_requests WHERE teacher_id = ?)", (teacher_id, teacher_id)).fetchone()[0]
        if count >= 40:
            raise AccountError("Слишком много классов: не больше 40.")
        conn.execute("INSERT OR IGNORE INTO class_requests VALUES (?, ?, ?)", (teacher_id, cls, now_iso()))
    return cls


def pending_classes(teacher_id):
    """Классы, которые ждут подтверждения администратора."""
    with connect() as conn:
        rows = conn.execute("SELECT cls FROM class_requests WHERE teacher_id = ?", (teacher_id,)).fetchall()
    return sorted((r["cls"] for r in rows), key=_class_order)


def answer_class_request(teacher_id, cls, approve):
    """Администратор подтверждает или отклоняет заявку. False — такой заявки уже нет (учитель передумал)."""
    with connect() as conn:
        found = conn.execute("DELETE FROM class_requests WHERE teacher_id = ? AND cls = ?", (teacher_id, cls)).rowcount == 1
    if found and approve:
        add_teacher_class(teacher_id, cls)
    return found


def can_manage(teacher_id, created_by, cls):
    """Может ли учитель изменить или удалить ДЗ, урок или тему: только автор.
    Если автора больше нет или он не ведёт этот класс — любой учитель класса, чтобы задание не осталось без хозяина."""
    if not teaches(teacher_id, cls):
        return False
    return created_by == teacher_id or not created_by or not teaches(created_by, cls)


def must_manage(teacher_id, created_by, cls, what):
    if not can_manage(teacher_id, created_by, cls):
        author = get_user(created_by)
        raise AccountError(f"Изменить или удалить {what} может только автор: {full_name(author)}.")


def add_teacher_class(teacher_id, cls):
    """Закрепляет класс за учителем сразу (так делает администратор; учитель — через request_teacher_class)."""
    cls = normalize_class(cls)
    with connect() as conn:
        count = conn.execute("SELECT COUNT(*) FROM teacher_classes WHERE teacher_id = ?", (teacher_id,)).fetchone()[0]
        if count >= 40:
            raise AccountError("Слишком много классов: не больше 40.")
        conn.execute("INSERT OR IGNORE INTO teacher_classes VALUES (?, ?)", (teacher_id, cls))
    return cls


def remove_teacher_class(teacher_id, cls):
    with connect() as conn:
        for table in ("teacher_classes", "class_requests"):
            conn.execute(f"DELETE FROM {table} WHERE teacher_id = ? AND cls = ?", (teacher_id, normalize_class(cls)))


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


def copy_homework(teacher_id, hw_id, to_cls):
    """Копия ДЗ для другого своего класса: название, описание, срок, задания (с картинками).
    Личное ДЗ копируется как задание всему классу. Возвращает (класс, название, срок, id копии)."""
    if not teaches(teacher_id, to_cls or ""):
        raise AccountError("Этот класс не закреплён за вами.")
    to_cls = normalize_class(to_cls)
    with connect() as conn:
        hw = conn.execute("SELECT * FROM homework WHERE id = ?", (hw_id,)).fetchone()
        if hw is None or not teaches(teacher_id, hw["cls"]):
            raise AccountError("Задание не найдено.")
        if hw["cls"] == to_cls:
            raise AccountError("Выберите другой класс.")
        new_id = conn.execute("INSERT INTO homework (cls, title, text, due, tasks, created_by, created, link, student_id, subject) "
                     "VALUES (?, ?, ?, ?, ?, ?, ?, ?, NULL, ?)",
                     (to_cls, hw["title"], hw["text"], hw["due"], hw["tasks"], teacher_id,
                      now_iso(), hw["link"], hw["subject"])).lastrowid
    return to_cls, hw["title"], hw["due"], new_id


def homework_row(hw_id):
    with connect() as conn:
        return conn.execute("SELECT * FROM homework WHERE id = ?", (hw_id,)).fetchone()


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


# ---------- Развёрнутые ответы: ученик отправляет, учитель проверяет ----------

def submit_text(user_row, hw_id, idx, answer, photos=None):
    """Развёрнутый ответ: текст, фото решения (до трёх) или и то и другое."""
    import images
    answer = (answer or "").strip()
    photos = images.check_answer_photos(user_row, photos if isinstance(photos, list) else [])
    if not answer and not photos:
        raise AccountError("Напишите ответ или прикрепите фото решения.")
    if len(answer) > 10000:
        raise AccountError("Ответ слишком длинный: не больше 10 000 символов.")
    with connect() as conn:
        hw = conn.execute("SELECT * FROM homework WHERE id = ?", (hw_id,)).fetchone()
        if hw is None or hw["cls"] != user_row["cls"] or hw["student_id"] not in (None, user_row["id"]):
            raise AccountError("Задание не найдено.")
        tasks = json.loads(hw["tasks"])
        if not 0 <= idx < len(tasks) or tasks[idx].get("type") != "text":
            raise AccountError("Задание не найдено.")
        old = conn.execute("SELECT status FROM submissions WHERE user_id = ? AND hw_id = ? AND idx = ?",
                           (user_row["id"], hw_id, idx)).fetchone()
        if old and old["status"] == "accepted":
            raise AccountError("Ответ уже принят учителем.")
        conn.execute("INSERT OR REPLACE INTO submissions (user_id, hw_id, idx, answer, status, comment, submitted_at, photos) "
                     "VALUES (?, ?, ?, ?, 'pending', NULL, ?, ?)",
                     (user_row["id"], hw_id, idx, answer, datetime.now(MOSCOW).isoformat(timespec="seconds"),
                      json.dumps(photos)))


def pending_submissions(teacher_id, cls):
    """Ответы учеников класса, которые ждут проверки."""
    if not teaches(teacher_id, cls):
        raise AccountError("Этот класс не закреплён за вами.")
    cls = normalize_class(cls)
    with connect() as conn:
        rows = conn.execute(
            "SELECT s.*, u.surname, u.name, h.title, h.tasks FROM submissions s "
            "JOIN users u ON u.id = s.user_id JOIN homework h ON h.id = s.hw_id "
            "WHERE h.cls = ? AND s.status = 'pending' ORDER BY s.submitted_at", (cls,)).fetchall()
    result = []
    for r in rows:
        tasks = json.loads(r["tasks"])
        q = tasks[r["idx"]]["q"] if r["idx"] < len(tasks) else ""
        result.append({"student_id": r["user_id"], "student": f"{r['surname']} {r['name']}", "hw_id": r["hw_id"],
                       "idx": r["idx"], "title": r["title"], "q": q, "answer": r["answer"], "submitted_at": r["submitted_at"],
                       "photos": json.loads(r["photos"] or "[]")})
    return result


def pending_count(teacher_id):
    with connect() as conn:
        return conn.execute(
            "SELECT COUNT(*) FROM submissions s JOIN homework h ON h.id = s.hw_id "
            "JOIN teacher_classes tc ON tc.cls = h.cls AND tc.teacher_id = ? WHERE s.status = 'pending'",
            (teacher_id,)).fetchone()[0]


def review_submission(teacher_row, student_id, hw_id, idx, accept, comment):
    """Учитель принимает ответ (баллы — по времени отправки) или возвращает с комментарием."""
    comment = (comment or "").strip()[:2000]
    if not accept and not comment:
        raise AccountError("Напишите, что нужно исправить.")
    with connect() as conn:
        sub = conn.execute("SELECT s.*, h.cls, h.title, h.due, h.id AS hid FROM submissions s JOIN homework h ON h.id = s.hw_id "
                           "WHERE s.user_id = ? AND s.hw_id = ? AND s.idx = ?", (student_id, hw_id, idx)).fetchone()
        if sub is None or not teaches(teacher_row["id"], sub["cls"]):
            raise AccountError("Ответ не найден.")
        if sub["status"] != "pending":
            raise AccountError("Этот ответ уже проверен.")
        now = now_iso()
        conn.execute("BEGIN IMMEDIATE")
        try:
            awarded = 0
            if accept:
                hw = conn.execute("SELECT * FROM homework WHERE id = ?", (hw_id,)).fetchone()
                due = personal_due(conn, hw, student_id)[0]
                awarded = points_for(due, datetime.fromisoformat(sub["submitted_at"]))
                cur = conn.execute("INSERT OR IGNORE INTO solved VALUES (?, ?, ?, ?, ?)", (student_id, hw_id, idx, awarded, now))
                if cur.rowcount == 1 and awarded:
                    conn.execute("UPDATE users SET pts = pts + ? WHERE id = ?", (awarded, student_id))
                    conn.execute("INSERT INTO points_log (user_id, delta, reason, created) VALUES (?, ?, ?, ?)",
                                 (student_id, awarded, f"Домашнее задание «{sub['title']}», задание {idx + 1} (проверил учитель)", now))
            conn.execute("UPDATE submissions SET status = ?, comment = ?, reviewed_at = ?, reviewed_by = ? "
                         "WHERE user_id = ? AND hw_id = ? AND idx = ?",
                         ("accepted" if accept else "returned", comment or None, now, teacher_row["id"], student_id, hw_id, idx))
            conn.execute("COMMIT")
        except Exception:
            conn.execute("ROLLBACK")
            raise
    return awarded
