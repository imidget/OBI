"""Как ученик попадает в класс: код класса и загрузка списка из Excel.

Код класса
- Ученик регистрируется сам, но только с кодом своего класса. Код учитель видит в «Учениках»
  и сообщает классу. Посторонний без кода в класс не попадёт и список учеников не увидит.
- Учитель может сменить код (старый перестаёт действовать) или закрыть регистрацию.
- После перевода классов в новый учебный год все коды новые (yearend.py).

Список из Excel
- Учитель загружает таблицу .xlsx с фамилиями и именами, проверяет, что прочиталось, и создаёт аккаунты.
- Каждому ученику выдаётся временный пароль: его показывают один раз, листок можно распечатать.
  При первом входе ученик придумывает свой пароль.
- Полных тёзок в одном классе различает отчество: имя такого ученика пишется «Иван Сергеевич».
"""

import hmac
import io
import re
import secrets
import zipfile

import accounts
from accounts import AccountError, MAX_CLASS_SIZE, NAME_PATTERN, STUDENT
from clock import now_iso
from db import connect

_ALPHABET = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"   # без похожих 0/O, 1/I/L
MAX_FILE = 2 * 1024 * 1024
MAX_UNPACKED = 40 * 1024 * 1024   # .xlsx — это архив: не даём распаковать из маленького файла гигабайты
MAX_ROWS, MAX_COLS = 400, 30


class WrongClassCode(AccountError):
    """Неверный код класса (такие попытки считаются отдельно: защита от подбора)."""


# ---------- Код класса ----------

def _norm_code(code):
    return "".join(ch for ch in str(code or "").upper() if ch.isalnum())


def _new_raw():
    return "".join(secrets.choice(_ALPHABET) for _ in range(8))


def _own_class(teacher_row, cls):
    if not accounts.teaches(teacher_row["id"], cls or ""):
        raise AccountError("Этот класс не закреплён за вами.")
    return accounts.normalize_class(cls)


def class_code(teacher_row, cls):
    """Код класса «ABCD-2345» для учителя (создаётся при первом обращении). Пусто — регистрация закрыта."""
    cls = _own_class(teacher_row, cls)
    with connect() as conn:
        conn.execute("INSERT OR IGNORE INTO class_codes VALUES (?, ?, ?)", (cls, _new_raw(), now_iso()))
        raw = conn.execute("SELECT code FROM class_codes WHERE cls = ?", (cls,)).fetchone()["code"]
    return f"{raw[:4]}-{raw[4:]}" if raw else ""


def change_code(teacher_row, cls, close=False):
    """Новый код класса или закрытая регистрация (close=True)."""
    cls = _own_class(teacher_row, cls)
    with connect() as conn:
        conn.execute("INSERT OR REPLACE INTO class_codes VALUES (?, ?, ?)", (cls, "" if close else _new_raw(), now_iso()))
    return class_code(teacher_row, cls)


def check_code(cls, code):
    """Подходит ли код к классу. Один и тот же ответ, есть такой класс или нет, — чтобы не подсказывать."""
    with connect() as conn:
        row = conn.execute("SELECT code FROM class_codes WHERE cls = ?", (cls,)).fetchone()
    right = row["code"] if row else ""
    if not right or not hmac.compare_digest(_norm_code(code).encode(), right.encode()):
        raise WrongClassCode(f"Код не подошёл к классу {cls}. Проверьте класс и код — его даёт учитель.")


# ---------- Чтение Excel ----------

def _cell(value):
    return " ".join(str(value).split()) if value is not None else ""


def _nice(name):
    """ПЕТРОВ и петров → Петров. Обычную запись не трогаем."""
    return name.title() if name.isupper() or name.islower() else name


def _split_fio(text):
    parts = text.split()
    return (parts + ["", ""])[0], (parts + ["", ""])[1], " ".join(parts[2:])


def _columns(rows):
    """Ищет строку заголовков. Возвращает (номер строки, {поле: столбец}) или (None, {})."""
    for n, row in enumerate(rows[:20]):
        found = {}
        for k, cell in enumerate(row):
            t = accounts.norm(cell)
            if not t or len(t) > 60:
                continue
            words = set(re.findall(r"[а-я]+", t))
            if t in ("фио", "ф.и.о.", "ф. и. о.", "ученик", "учащийся", "обучающийся", "ребенок") or "фио" in words \
                    or {"фамилия", "имя"} <= words:
                found.setdefault("fio", k)
            elif "фамилия" in words:
                found.setdefault("surname", k)
            elif "имя" in words:
                found.setdefault("name", k)
            elif "отчество" in words:
                found.setdefault("patronymic", k)
            elif t == "класс":
                found.setdefault("cls", k)
        if "fio" in found or {"surname", "name"} <= set(found):
            return n, found
    return None, {}


def read_xlsx(data):
    """[{surname, name, patronymic, cls}] из первого листа. Понимает столбцы «Фамилия», «Имя», «Отчество»
    или один столбец «ФИО»; без заголовков — фамилия и имя в первых двух столбцах с текстом."""
    if len(data) > MAX_FILE:
        raise AccountError("Файл слишком большой: не больше 2 МБ.")
    bad = AccountError("Не получилось прочитать файл. Нужна таблица Excel в формате .xlsx: "
                       "в Excel или Google Таблицах выберите «Сохранить как» или «Скачать» → .xlsx.")
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            if sum(i.file_size for i in z.infolist()) > MAX_UNPACKED:
                raise AccountError("Файл слишком большой. Оставьте в нём только список класса.")
        from openpyxl import load_workbook
        book = load_workbook(io.BytesIO(data), read_only=True, data_only=True)
        rows = [[_cell(v) for v in row] for row in book.worksheets[0].iter_rows(max_row=MAX_ROWS, max_col=MAX_COLS, values_only=True)]
        book.close()
    except AccountError:
        raise
    except Exception:  # openpyxl на испорченных файлах падает по-разному
        raise bad from None
    start, cols = _columns(rows)
    get = lambda row, key: row[cols[key]] if key in cols and cols[key] < len(row) else ""  # noqa: E731
    people = []
    for row in rows[start + 1 if start is not None else 0:]:
        if start is None:
            texts = [c for c in row if re.search(r"[A-Za-zА-Яа-яЁё]", c)]
            surname, name, patronymic = _split_fio(" ".join(texts[:3])) if texts else ("", "", "")
        elif "surname" in cols and "name" in cols:
            surname, name, patronymic = get(row, "surname"), get(row, "name"), get(row, "patronymic")
        else:
            surname, name, patronymic = _split_fio(get(row, "fio"))
        if surname or name:
            people.append({"surname": _nice(surname), "name": _nice(name), "patronymic": _nice(patronymic), "cls": get(row, "cls")})
    if not people:
        raise AccountError("В первом листе файла не нашлось учеников. Нужны столбцы «Фамилия» и «Имя» или один столбец «ФИО».")
    return people


# ---------- Проверка списка перед созданием ----------

def _existing(conn, cls):
    return {r["key"]: r["name"] for r in conn.execute("SELECT key, name FROM users WHERE role = ? AND cls = ?", (STUDENT, cls))}


def preview(teacher_row, cls, data):
    """Что прочиталось из файла: [{surname, name, status: new | exists | check | bad, note}]. Ничего не создаёт."""
    cls = _own_class(teacher_row, cls)
    people = read_xlsx(data)
    base = lambda p: (accounts.norm(p["surname"]), accounts.norm(p["name"]))  # noqa: E731
    counts = {}
    for p in people:
        counts[base(p)] = counts.get(base(p), 0) + 1
    with connect() as conn:
        existing = _existing(conn, cls)
    seen, result = set(), []
    for p in people:
        namesake = counts[base(p)] > 1
        name = f"{p['name']} {p['patronymic']}" if namesake and p["patronymic"] else p["name"]
        item = {"surname": p["surname"], "name": name, "status": "new", "note": ""}
        other_cls = ""
        if p["cls"]:
            try:
                other_cls = accounts.normalize_class(p["cls"])
            except AccountError:
                pass   # в столбце что-то своё — не мешаем
        if not NAME_PATTERN.match(p["surname"]) or not NAME_PATTERN.match(name):
            item.update(status="bad", note="нужны фамилия и имя, только буквы, до 40 символов")
        elif other_cls and other_cls != cls:
            item.update(status="bad", note=f"в файле указан класс {other_cls}")
        else:
            key = accounts.student_key(p["surname"], name, cls)
            if key in existing:
                item.update(status="exists", note="уже зарегистрирован")
            elif key in seen:
                item.update(status="bad", note="повтор. Если это тёзки, добавьте в файл отчества")
            elif accounts.student_key(p["surname"], p["name"], cls) in existing:
                item.update(status="check", note="в классе уже есть ученик с таким именем — проверьте, не он ли это")
            elif namesake and p["patronymic"]:
                item["note"] = "есть тёзка: входить нужно с именем и отчеством"
            elif namesake:
                item["note"] = "в файле есть ещё один такой же ученик"
            seen.add(key)
        result.append(item)
    return {"cls": cls, "rows": result, "free": max(0, MAX_CLASS_SIZE - len(existing))}


def create(teacher_row, cls, rows):
    """Создаёт аккаунты с временными паролями. Или все, или ни одного. Возвращает [{surname, name, password}]."""
    cls = _own_class(teacher_row, cls)
    if not isinstance(rows, list) or not rows:
        raise AccountError("Отметьте хотя бы одного ученика.")
    if len(rows) > MAX_CLASS_SIZE:
        raise AccountError(f"В классе может быть не больше {MAX_CLASS_SIZE} учеников.")
    people, keys = [], set()
    for r in rows:
        r = r if isinstance(r, dict) else {}
        surname, name = _cell(r.get("surname")), _cell(r.get("name"))
        if not NAME_PATTERN.match(surname) or not NAME_PATTERN.match(name):
            raise AccountError("Фамилия и имя — только буквы, до 40 символов.")
        key = accounts.student_key(surname, name, cls)
        if key in keys:
            raise AccountError(f"{surname} {name} — в списке дважды.")
        keys.add(key)
        people.append((key, surname, name))
    # сначала дешёвая проверка: хэши паролей считаются несколько секунд
    _check_room(cls, people)
    ready = []
    for key, surname, name in people:
        password = accounts.temp_password()
        ready.append((key, surname, name, password, accounts.generate_password_hash(password)))
    with connect() as conn:
        conn.execute("BEGIN IMMEDIATE")
        try:
            _check_room(cls, people, conn)
            conn.executemany("INSERT INTO users (role, key, surname, name, cls, pw_hash, must_change, created) VALUES (?, ?, ?, ?, ?, ?, 1, ?)",
                             [(STUDENT, key, surname, name, cls, pw_hash, now_iso()) for key, surname, name, _, pw_hash in ready])
            conn.execute("COMMIT")
        except Exception:
            conn.execute("ROLLBACK")
            raise
    return [{"surname": surname, "name": name, "password": password} for _, surname, name, password, _ in ready]


def _check_room(cls, people, conn=None):
    if conn is None:
        with connect() as c:
            return _check_room(cls, people, c)
    existing = _existing(conn, cls)
    for key, surname, name in people:
        if key in existing:
            raise AccountError(f"{surname} {name} уже есть в {cls}. Загрузите файл ещё раз — список обновится.")
    if len(existing) + len(people) > MAX_CLASS_SIZE:
        raise AccountError(f"В {cls} сейчас учеников: {len(existing)}. Вместе с новыми получится больше {MAX_CLASS_SIZE} — это максимум.")


def template():
    """Пустая таблица-образец для учителя."""
    from openpyxl import Workbook
    from openpyxl.styles import Font
    book = Workbook()
    ws = book.active
    ws.title = "Список класса"
    ws.append(["Фамилия", "Имя", "Отчество"])
    for col, width in zip("ABC", (24, 18, 24)):
        ws[f"{col}1"].font = Font(bold=True)
        ws.column_dimensions[col].width = width
    ws.freeze_panes = "A2"
    out = io.BytesIO()
    book.save(out)
    return out.getvalue()
