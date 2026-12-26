"""База данных SQLite: обращения, пауза за брань, лимиты запросов.

Почему не файлы и не память:
- файл tickets.json перезаписывался целиком, и при одновременных запросах
  обращение могло потеряться; SQLite сам следит, чтобы записи не перемешались;
- данные в памяти пропадали при перезапуске сервера.

Файл базы: logs/vektor.db (папка logs не попадает в репозиторий).
SQLite встроен в Python, ничего устанавливать не нужно.
Журнал событий остаётся отдельным файлом journal.jsonl: у него своя хэш-цепочка.
"""

import json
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

-- история баллов и бонусов: каждое начисление и списание с причиной (delta — баллы, столбец bonus — бонусы; см. wallet.py)
CREATE TABLE IF NOT EXISTS points_log (
    id      INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    delta   INTEGER NOT NULL,
    reason  TEXT NOT NULL,
    created TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS points_log_user ON points_log(user_id, id);

-- личный срок сдачи ДЗ: куплен за бонусы или выдан учителем как исключение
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

-- ответы на задания ДЗ до и после кнопки «Завершить» (верно ли — ученик узнаёт только после неё) — см. handin.py
CREATE TABLE IF NOT EXISTS hw_answers (
    user_id INTEGER NOT NULL,
    hw_id   INTEGER NOT NULL,
    idx     INTEGER NOT NULL,
    answer  TEXT NOT NULL,
    photos  TEXT,                     -- фото к развёрнутому ответу (JSON-список имён)
    at      TEXT NOT NULL,
    PRIMARY KEY (user_id, hw_id, idx)
);

-- кто и когда завершил ДЗ
CREATE TABLE IF NOT EXISTS hw_finished (
    user_id INTEGER NOT NULL,
    hw_id   INTEGER NOT NULL,
    at      TEXT NOT NULL,
    PRIMARY KEY (user_id, hw_id)
);

-- развёрнутые ответы на задания ДЗ, которые проверяет учитель
CREATE TABLE IF NOT EXISTS submissions (
    user_id      INTEGER NOT NULL,
    hw_id        INTEGER NOT NULL,
    idx          INTEGER NOT NULL,
    answer       TEXT NOT NULL,
    status       TEXT NOT NULL,          -- pending / accepted / returned
    comment      TEXT,                   -- комментарий учителя
    submitted_at TEXT NOT NULL,          -- по этому времени считаются баллы за срок
    reviewed_at  TEXT,
    reviewed_by  INTEGER,
    PRIMARY KEY (user_id, hw_id, idx)
);

-- уроки: задания, которые класс решает на уроке. questions — JSON [{type: choice|number|text, q, options, correct, a}]
CREATE TABLE IF NOT EXISTS lessons (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    cls        TEXT NOT NULL,
    title      TEXT NOT NULL,
    day        TEXT,                    -- дата урока ГГГГ-ММ-ДД
    summary    TEXT,                    -- конспект (раздел «Теория»)
    video      TEXT,                    -- ссылка на видео
    questions  TEXT NOT NULL,
    created_by INTEGER NOT NULL,
    created    TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS lessons_cls ON lessons(cls, day);

-- теория: темы по программе класса, у каждой конспект и видеоурок
CREATE TABLE IF NOT EXISTS topics (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    cls        TEXT NOT NULL,
    title      TEXT NOT NULL,
    position   INTEGER NOT NULL,        -- порядок тем по программе
    summary    TEXT NOT NULL DEFAULT '', -- конспект
    video      TEXT,                    -- ссылка на видеоурок
    created_by INTEGER NOT NULL,
    created    TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS topics_cls ON topics(cls, position);

-- картинки к заданиям (учитель) и фото решений (ученик) — см. images.py
CREATE TABLE IF NOT EXISTS images (
    name     TEXT PRIMARY KEY,          -- случайное имя файла в logs/images
    owner_id INTEGER NOT NULL,
    kind     TEXT NOT NULL,             -- task | answer
    cls      TEXT,                      -- класс ученика (для фото решений)
    created  TEXT NOT NULL
);

-- родители: кто чей (ребёнок сам выдаёт код и может отвязать родителя) — см. parents.py
CREATE TABLE IF NOT EXISTS parent_links (
    parent_id  INTEGER NOT NULL,
    student_id INTEGER NOT NULL,
    created    TEXT NOT NULL,
    PRIMARY KEY (parent_id, student_id)
);
-- одноразовые коды для родителей (действуют 7 дней)
CREATE TABLE IF NOT EXISTS parent_codes (
    code       TEXT PRIMARY KEY,
    student_id INTEGER NOT NULL,
    created    TEXT NOT NULL
);

-- оценки 2–5, которые учитель поставил вручную (автоматические не хранятся — см. grading.py)
CREATE TABLE IF NOT EXISTS grades (
    kind       TEXT NOT NULL,           -- hw | lesson
    item_id    INTEGER NOT NULL,
    student_id INTEGER NOT NULL,
    grade      INTEGER NOT NULL,
    set_by     INTEGER NOT NULL,
    at         TEXT NOT NULL,
    PRIMARY KEY (kind, item_id, student_id)
);
-- пороги автоматической оценки у учителя: от скольки процентов 5, 4, 3
CREATE TABLE IF NOT EXISTS grade_scales (
    teacher_id INTEGER PRIMARY KEY,
    t5 INTEGER NOT NULL, t4 INTEGER NOT NULL, t3 INTEGER NOT NULL
);

-- уведомления на сайте (колокольчик) — см. bell.py
CREATE TABLE IF NOT EXISTS notifications (
    id       INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id  INTEGER NOT NULL,
    icon     TEXT NOT NULL,
    text     TEXT NOT NULL,
    target   TEXT NOT NULL DEFAULT '{}',  -- куда ведёт: {"go": "homework", "hw": 5, ...}
    once_key TEXT,                        -- уведомление «один раз» (например, о сроке): не повторяется
    grp      TEXT,                        -- группа (сообщения от одного человека): новое заменяет непрочитанное
    at       TEXT NOT NULL,
    read     INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS notifications_user ON notifications(user_id, read, id);
CREATE UNIQUE INDEX IF NOT EXISTS notifications_once ON notifications(user_id, once_key);

-- личные настройки (тема, уведомления) и подключённый Telegram — см. reminders.py
CREATE TABLE IF NOT EXISTS user_settings (
    user_id    INTEGER PRIMARY KEY,
    data       TEXT NOT NULL DEFAULT '{}',
    tg_chat_id TEXT
);
-- одноразовые коды подключения Telegram (живут 30 минут)
CREATE TABLE IF NOT EXISTS tg_links (
    code    TEXT PRIMARY KEY,
    user_id INTEGER NOT NULL,
    created TEXT NOT NULL
);
-- какие уведомления уже ушли, чтобы не повторять: kind = 'due:<дз>:<срок>', 'msg:<ученик>', 'sub:<ученик>'
CREATE TABLE IF NOT EXISTS sent_notes (
    user_id INTEGER NOT NULL,
    kind    TEXT NOT NULL,
    at      TEXT NOT NULL,
    PRIMARY KEY (user_id, kind)
);

-- ответы на задания урока: последний ответ ученика и число ошибок
CREATE TABLE IF NOT EXISTS lesson_answers (
    user_id   INTEGER NOT NULL,
    lesson_id INTEGER NOT NULL,
    idx       INTEGER NOT NULL,
    choice    INTEGER NOT NULL,
    correct   INTEGER NOT NULL,         -- для развёрнутого ответа всегда 0: его смотрит учитель
    at        TEXT NOT NULL,
    answer    TEXT,                     -- последний ответ: число или развёрнутый
    mistakes  INTEGER,                  -- сколько раз ошибся; пусто — ответ по старому правилу «засчитан первый»
    PRIMARY KEY (user_id, lesson_id, idx)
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

-- заявки учителей на классы: пока администратор не подтвердил, учитель класс не видит
CREATE TABLE IF NOT EXISTS class_requests (
    teacher_id INTEGER NOT NULL,
    cls        TEXT NOT NULL,
    created    TEXT NOT NULL,
    PRIMARY KEY (teacher_id, cls)
);

-- «Чат с преподавателем»: отдельная переписка ученика с каждым учителем (student_id, teacher_id).
-- read — прочитано другой стороной.
CREATE TABLE IF NOT EXISTS messages (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    student_id INTEGER NOT NULL,
    teacher_id INTEGER,                -- переписка — пара (ученик, учитель)
    sender_id  INTEGER NOT NULL,
    from_role  TEXT NOT NULL,          -- student / teacher
    text       TEXT NOT NULL,
    created    TEXT NOT NULL,
    read       INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS messages_student ON messages(student_id, id);

-- код класса: с ним ученики регистрируются сами (пусто — регистрация закрыта) — см. roster.py
CREATE TABLE IF NOT EXISTS class_codes (
    cls     TEXT PRIMARY KEY,
    code    TEXT NOT NULL,
    created TEXT NOT NULL
);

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
    _upgrade_bonus(conn)
    _upgrade_messages(conn)
    hw_columns = {row[1] for row in conn.execute("PRAGMA table_info(homework)")}
    if "link" not in hw_columns:  # ссылка на материал к заданию
        conn.execute("ALTER TABLE homework ADD COLUMN link TEXT")
    if "student_id" not in hw_columns:  # ДЗ отдельному ученику (пусто — всему классу)
        conn.execute("ALTER TABLE homework ADD COLUMN student_id INTEGER")
    if "subjects" not in user_columns:   # предметы учителя (JSON-список)
        conn.execute("ALTER TABLE users ADD COLUMN subjects TEXT")
    hw_columns = {row[1] for row in conn.execute("PRAGMA table_info(homework)")}
    if "subject" not in hw_columns:      # предмет домашнего задания
        conn.execute("ALTER TABLE homework ADD COLUMN subject TEXT")
    for table in ("lessons", "topics"):  # предмет урока и темы теории
        if "subject" not in {row[1] for row in conn.execute(f"PRAGMA table_info({table})")}:
            conn.execute(f"ALTER TABLE {table} ADD COLUMN subject TEXT")
    sub_columns = {row[1] for row in conn.execute("PRAGMA table_info(submissions)")}
    if "photos" not in sub_columns:  # фото решения к развёрнутому ответу (JSON-список имён)
        conn.execute("ALTER TABLE submissions ADD COLUMN photos TEXT")
    la_columns = {row[1] for row in conn.execute("PRAGMA table_info(lesson_answers)")}
    if "answer" not in la_columns:  # текст ответа: число или развёрнутый ответ
        conn.execute("ALTER TABLE lesson_answers ADD COLUMN answer TEXT")
    if "pts" not in la_columns:  # баллы учителя за развёрнутый ответ на уроке (пусто — ещё не проверен)
        conn.execute("ALTER TABLE lesson_answers ADD COLUMN pts INTEGER")
    if "pts" not in sub_columns:  # баллы учителя за развёрнутый ответ в ДЗ
        conn.execute("ALTER TABLE submissions ADD COLUMN pts INTEGER")
    if "max_pts" not in {row[1] for row in conn.execute("PRAGMA table_info(solved)")}:  # сколько стоило задание
        conn.execute("ALTER TABLE solved ADD COLUMN max_pts INTEGER")
    if "mistakes" not in la_columns:  # в уроке теперь можно ошибаться: считаем ошибки
        conn.execute("ALTER TABLE lesson_answers ADD COLUMN mistakes INTEGER")
    _upgrade_finished(conn)
    if "pw_ver" not in user_columns:  # растёт при каждой смене пароля: старые входы перестают действовать
        conn.execute("ALTER TABLE users ADD COLUMN pw_ver INTEGER NOT NULL DEFAULT 0")


def _upgrade_bonus(conn):
    """Раньше счёт был один. Теперь баллы (рейтинг, не тратятся) и бонусы («Подарочки») — отдельно.
    Бонусов — сколько баллов оставалось; потраченное на подарки возвращается в баллы, раз они больше не тратятся."""
    if "bonus" in {row[1] for row in conn.execute("PRAGMA table_info(users)")}:
        return
    conn.execute("BEGIN IMMEDIATE")  # всё или ничего: иначе баланс и история разойдутся
    try:
        conn.execute("ALTER TABLE users ADD COLUMN bonus INTEGER NOT NULL DEFAULT 0")
        conn.execute("ALTER TABLE points_log ADD COLUMN bonus INTEGER NOT NULL DEFAULT 0")
        conn.execute("UPDATE users SET bonus = pts")
        conn.execute("UPDATE points_log SET bonus = delta")
        conn.execute("UPDATE users SET pts = pts + COALESCE((SELECT -SUM(l.delta) FROM points_log l "
                     "WHERE l.user_id = users.id AND l.delta < 0 AND l.reason LIKE 'Покупка: %'), 0)")
        conn.execute("UPDATE points_log SET delta = 0 WHERE delta < 0 AND reason LIKE 'Покупка: %'")
        conn.execute("COMMIT")
    except Exception:
        conn.execute("ROLLBACK")
        raise


def _upgrade_finished(conn):
    """Кнопка «Завершить» появилась позже самих ДЗ: где ученик уже ответил на всё, ДЗ считаем завершённым."""
    if conn.execute("SELECT 1 FROM settings WHERE key = 'hw_finished_ready'").fetchone():
        return
    given = {}
    for table in ("solved", "submissions"):
        when = "at" if table == "solved" else "submitted_at"
        for r in conn.execute(f"SELECT user_id, hw_id, idx, {when} FROM {table}"):
            item = given.setdefault((r[0], r[1]), {})
            item[r[2]] = max(item.get(r[2], ""), r[3])
    totals = {r[0]: len(json.loads(r[1])) for r in conn.execute("SELECT id, tasks FROM homework")}
    for (user_id, hw_id), done in given.items():
        if totals.get(hw_id) and len(done) >= totals[hw_id]:
            conn.execute("INSERT OR IGNORE INTO hw_finished VALUES (?, ?, ?)", (user_id, hw_id, max(done.values())))
    conn.execute("INSERT OR IGNORE INTO settings VALUES ('hw_finished_ready', '1')")


def _upgrade_messages(conn):
    """Раньше у ученика была одна общая переписка со всеми учителями. Теперь — отдельная с каждым.
    Ответы учителей относим к их авторам, а сообщения ученика копируем каждому учителю его класса."""
    columns = {row[1] for row in conn.execute("PRAGMA table_info(messages)")}
    if "teacher_id" not in columns:
        conn.execute("ALTER TABLE messages ADD COLUMN teacher_id INTEGER")
    conn.execute("CREATE INDEX IF NOT EXISTS messages_pair ON messages(student_id, teacher_id, id)")
    if not conn.execute("SELECT 1 FROM messages WHERE teacher_id IS NULL LIMIT 1").fetchone():
        return
    conn.execute("UPDATE messages SET teacher_id = sender_id WHERE teacher_id IS NULL AND from_role = 'teacher'")
    old = conn.execute("SELECT m.*, u.cls FROM messages m JOIN users u ON u.id = m.student_id "
                       "WHERE m.teacher_id IS NULL ORDER BY m.id").fetchall()
    for m in old:
        teachers = [r[0] for r in conn.execute("SELECT teacher_id FROM teacher_classes WHERE cls = ?", (m["cls"],))]
        for tid in teachers:
            conn.execute("INSERT INTO messages (student_id, teacher_id, sender_id, from_role, text, created, read) "
                         "VALUES (?, ?, ?, ?, ?, ?, ?)",
                         (m["student_id"], tid, m["sender_id"], m["from_role"], m["text"], m["created"], m["read"]))
        conn.execute("DELETE FROM messages WHERE id = ?", (m["id"],))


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
