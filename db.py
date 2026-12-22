"""База данных SQLite: обращения, пауза за брань, лимиты запросов.

Почему не файлы и не память:
- файл tickets.json перезаписывался целиком, и при одновременных запросах
  обращение могло потеряться; SQLite сам следит, чтобы записи не перемешались;
- данные в памяти пропадали при перезапуске сервера.

Файл базы: logs/vektor.db (папка logs не попадает в репозиторий).
SQLite встроен в Python, ничего устанавливать не нужно.
Журнал событий остаётся отдельным файлом journal.jsonl: у него своя хэш-цепочка.
"""

import os
import sqlite3
from contextlib import contextmanager

from journal import LOG_DIR

DB_FILE = os.getenv("DB_FILE") or os.path.join(LOG_DIR, "vektor.db")

SCHEMA = """
CREATE TABLE IF NOT EXISTS tickets (
    case_id    TEXT PRIMARY KEY,
    created    TEXT NOT NULL,
    category   TEXT,
    handoff_to TEXT,
    text       TEXT NOT NULL,
    status     TEXT NOT NULL,
    reply      TEXT
);
CREATE INDEX IF NOT EXISTS tickets_created ON tickets(created);

-- сообщения с матом: номер сессии и время каждого
CREATE TABLE IF NOT EXISTS strikes (
    session_id TEXT NOT NULL,
    at         REAL NOT NULL
);
CREATE INDEX IF NOT EXISTS strikes_session ON strikes(session_id, at);

-- приостановленные чаты: до какого момента
CREATE TABLE IF NOT EXISTS mutes (
    session_id  TEXT PRIMARY KEY,
    muted_until REAL NOT NULL
);

-- диалоги для оценки качества: вопрос (уже без личных данных) и ответ бота.
-- Хранятся DIALOG_DAYS дней (см. feedback.py), потом удаляются.
CREATE TABLE IF NOT EXISTS dialogs (
    case_id  TEXT PRIMARY KEY,
    created  TEXT NOT NULL,
    question TEXT NOT NULL,
    reply    TEXT NOT NULL,
    category TEXT,
    action   TEXT,
    gap      INTEGER NOT NULL DEFAULT 0,  -- 1: бот не знал ответа
    rating   INTEGER                      -- 1: полезно, -1: не помогло, NULL: не оценили
);
CREATE INDEX IF NOT EXISTS dialogs_created ON dialogs(created);

-- аккаунты платформы. key — по нему ищем при входе:
-- у ученика «фамилия|имя|класс», у учителя — логин (всё в нижнем регистре)
CREATE TABLE IF NOT EXISTS users (
    id       INTEGER PRIMARY KEY AUTOINCREMENT,
    role     TEXT NOT NULL,            -- student / teacher
    key      TEXT NOT NULL,
    surname  TEXT,
    name     TEXT,
    cls      TEXT,                     -- класс ученика, например «9Б»
    login    TEXT,                     -- логин учителя (старая версия, больше не используется)
    patronymic TEXT,                   -- отчество (у учителя; может быть пустым)
    pw_hash  TEXT NOT NULL,            -- пароль хранится только в виде хэша
    pts      INTEGER NOT NULL DEFAULT 0,
    created  TEXT NOT NULL,
    UNIQUE (role, key)
);

-- домашние задания: tasks — JSON со списком {q, a, s} (вопрос, ответ, решение)
CREATE TABLE IF NOT EXISTS homework (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    cls        TEXT NOT NULL,
    title      TEXT NOT NULL,
    text       TEXT,
    due        TEXT,                   -- ГГГГ-ММ-ДД или пусто
    tasks      TEXT NOT NULL,
    created_by INTEGER,
    created    TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS homework_cls ON homework(cls);

-- решённые задания: кто, какое задание ДЗ, сколько баллов получил
CREATE TABLE IF NOT EXISTS solved (
    user_id INTEGER NOT NULL,
    hw_id   INTEGER NOT NULL,
    idx     INTEGER NOT NULL,
    pts     INTEGER NOT NULL,
    at      TEXT NOT NULL,
    PRIMARY KEY (user_id, hw_id, idx)
);

-- история баллов: каждое начисление и списание с причиной
CREATE TABLE IF NOT EXISTS points_log (
    id      INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    delta   INTEGER NOT NULL,
    reason  TEXT NOT NULL,
    created TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS points_log_user ON points_log(user_id, id);

-- личный срок сдачи ДЗ: куплен за баллы или выдан учителем как исключение
CREATE TABLE IF NOT EXISTS extensions (
    hw_id   INTEGER NOT NULL,
    user_id INTEGER NOT NULL,
    due     TEXT NOT NULL,            -- новый срок, ГГГГ-ММ-ДД
    source  TEXT NOT NULL,            -- gift / teacher
    created TEXT NOT NULL,
    PRIMARY KEY (hw_id, user_id)
);

-- бонусы, которые учитель добавил своему классу
CREATE TABLE IF NOT EXISTS bonuses (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    cls        TEXT NOT NULL,
    title      TEXT NOT NULL,
    price      INTEGER NOT NULL,
    created_by INTEGER NOT NULL,
    created    TEXT NOT NULL
);

-- покупки в «Подарочках»
CREATE TABLE IF NOT EXISTS purchases (
    id       INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id  INTEGER NOT NULL,
    item     TEXT NOT NULL,           -- smile / photo / extension / course / bonus
    title    TEXT NOT NULL,
    price    INTEGER NOT NULL,
    bonus_id INTEGER,
    hw_id    INTEGER,
    created  TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS purchases_user ON purchases(user_id);

-- попытки ответа: ошибки в ДЗ и все ответы в «Практике» — для «Работы над ошибками» и «Мотивации»
CREATE TABLE IF NOT EXISTS attempts (
    id      INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    kind    TEXT NOT NULL,            -- hw / practice
    hw_id   INTEGER,                  -- для ДЗ
    idx     INTEGER NOT NULL,         -- номер задания в ДЗ или в банке
    answer  TEXT,
    correct INTEGER NOT NULL,
    at      TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS attempts_user ON attempts(user_id, kind, hw_id, idx);

-- «Избранное»: задания, отмеченные звёздочкой
CREATE TABLE IF NOT EXISTS favorites (
    user_id INTEGER NOT NULL,
    kind    TEXT NOT NULL,            -- hw / practice
    hw_id   INTEGER NOT NULL DEFAULT 0,
    idx     INTEGER NOT NULL,
    created TEXT NOT NULL,
    PRIMARY KEY (user_id, kind, hw_id, idx)
);

-- настройки, которые меняет администратор (например, код приглашения учителей)
CREATE TABLE IF NOT EXISTS settings (
    key   TEXT PRIMARY KEY,
    value TEXT NOT NULL
);

-- какие классы ведёт учитель (один класс могут вести несколько учителей)
CREATE TABLE IF NOT EXISTS teacher_classes (
    teacher_id INTEGER NOT NULL,
    cls        TEXT NOT NULL,
    PRIMARY KEY (teacher_id, cls)
);
CREATE INDEX IF NOT EXISTS teacher_classes_cls ON teacher_classes(cls);

-- «Чат с преподавателем»: у каждого ученика одна переписка (student_id),
-- отвечать может любой учитель. read — прочитано другой стороной.
CREATE TABLE IF NOT EXISTS messages (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    student_id INTEGER NOT NULL,
    sender_id  INTEGER NOT NULL,
    from_role  TEXT NOT NULL,          -- student / teacher
    text       TEXT NOT NULL,
    created    TEXT NOT NULL,
    read       INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS messages_student ON messages(student_id, id);

-- лимиты запросов: ключ (например «chat-ip:1.2.3.4») и время каждого запроса
CREATE TABLE IF NOT EXISTS hits (
    key TEXT NOT NULL,
    at  REAL NOT NULL
);
CREATE INDEX IF NOT EXISTS hits_key ON hits(key, at);
"""

_ready = False


def _upgrade(conn):
    """Добавляет новые столбцы в таблицы, созданные старой версией программы."""
    columns = {row[1] for row in conn.execute("PRAGMA table_info(tickets)")}
    if "author" not in columns:
        conn.execute("ALTER TABLE tickets ADD COLUMN author TEXT")  # кто написал: «Иванов Пётр, 9Б»
    user_columns = {row[1] for row in conn.execute("PRAGMA table_info(users)")}
    if "patronymic" not in user_columns:
        conn.execute("ALTER TABLE users ADD COLUMN patronymic TEXT")
    if "must_change" not in user_columns:  # 1 — вошёл по временному паролю, нужно придумать свой
        conn.execute("ALTER TABLE users ADD COLUMN must_change INTEGER NOT NULL DEFAULT 0")
    if "emoji" not in user_columns:  # смайлик рядом с ником (куплен в «Подарочках»)
        conn.execute("ALTER TABLE users ADD COLUMN emoji TEXT")
    if "photo" not in user_columns:  # имя файла фото профиля (куплено в «Подарочках»)
        conn.execute("ALTER TABLE users ADD COLUMN photo TEXT")
    # История баллов появилась позже самих баллов: переносим в неё уже решённые задания
    if conn.execute("SELECT COUNT(*) FROM points_log").fetchone()[0] == 0:
        conn.execute(
            "INSERT INTO points_log (user_id, delta, reason, created) "
            "SELECT s.user_id, s.pts, 'Домашнее задание «' || h.title || '», задание ' || (s.idx + 1), s.at "
            "FROM solved s JOIN homework h ON h.id = s.hw_id WHERE s.pts > 0")
    if "pw_ver" not in user_columns:  # растёт при каждой смене пароля: старые входы перестают действовать
        conn.execute("ALTER TABLE users ADD COLUMN pw_ver INTEGER NOT NULL DEFAULT 0")


@contextmanager
def connect():
    """Открывает соединение с базой и закрывает его после блока with.

    Каждый запрос открывает своё соединение — так безопасно, когда сервер
    обрабатывает несколько запросов одновременно. Каждая команда сохраняется сразу.
    """
    global _ready
    os.makedirs(os.path.dirname(DB_FILE) or ".", exist_ok=True)
    conn = sqlite3.connect(DB_FILE, timeout=10, isolation_level=None)  # isolation_level=None: каждая команда сохраняется сразу
    conn.row_factory = sqlite3.Row  # строки можно читать как словари: row["status"]
    conn.execute("PRAGMA busy_timeout = 10000")  # если база занята, ждём до 10 с, а не падаем
    if not _ready:
        conn.execute("PRAGMA journal_mode = WAL")  # чтение не блокирует запись
        conn.executescript(SCHEMA)
        _upgrade(conn)
        _ready = True
    try:
        yield conn
    finally:
        conn.close()
