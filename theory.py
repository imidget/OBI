"""Теория: темы по программе класса. Учитель сам добавляет темы, у каждой темы есть
конспект (текст) и видеоурок (ссылка). Ученик видит темы своего класса.

Ссылку на видео сервер превращает в адрес плеера, чтобы видео играло прямо на сайте:
YouTube, RuTube, VK Видео и прямые ссылки на файлы .mp4/.webm. Ссылки на другие сайты
остаются ссылками — такое видео открывается в новой вкладке.
"""

import re
from urllib.parse import parse_qs, urlparse

import accounts
from accounts import AccountError, STUDENT
from clock import now_iso
from db import connect

MAX_TOPICS = 200
URL_PATTERN = re.compile(r"^https://[^\s<>\"']{4,500}$")
YT_ID = re.compile(r"^[A-Za-z0-9_-]{11}$")
RUTUBE_ID = re.compile(r"^[0-9a-f]{32}$")


def embed(url):
    """Адрес плеера для ссылки на видео: {"kind": "iframe"|"file", "src": ...} или None."""
    if not url or not URL_PATTERN.match(url):
        return None
    u = urlparse(url)
    host = (u.hostname or "").lower()
    if host.startswith("www."):
        host = host[4:]
    if host.startswith("m."):
        host = host[2:]
    parts = [p for p in u.path.split("/") if p]
    query = parse_qs(u.query)

    if host in ("youtube.com", "youtu.be", "youtube-nocookie.com"):
        vid = None
        if host == "youtu.be" and parts:
            vid = parts[0]
        elif parts[:1] == ["watch"]:
            vid = (query.get("v") or [None])[0]
        elif len(parts) >= 2 and parts[0] in ("embed", "shorts", "live"):
            vid = parts[1]
        if vid and YT_ID.match(vid):
            return {"kind": "iframe", "src": f"https://www.youtube-nocookie.com/embed/{vid}"}
        return None

    if host == "rutube.ru":
        vid = None
        if len(parts) >= 2 and parts[0] in ("video", "shorts"):
            vid = parts[1]
        elif len(parts) >= 3 and parts[:2] == ["play", "embed"]:
            vid = parts[2]
        if vid and RUTUBE_ID.match(vid):
            return {"kind": "iframe", "src": f"https://rutube.ru/play/embed/{vid}"}
        return None

    if host in ("vk.com", "vkvideo.ru", "vk.ru"):
        oid = vid = None
        m = re.search(r"video(-?\d+)_(\d+)", u.path + "?" + u.query)
        if m:
            oid, vid = m.group(1), m.group(2)
        elif parts[:1] == ["video_ext.php"]:
            oid, vid = (query.get("oid") or [None])[0], (query.get("id") or [None])[0]
        if oid and vid and re.fullmatch(r"-?\d+", oid) and vid.isdigit():
            src = f"https://vk.com/video_ext.php?oid={oid}&id={vid}"
            h = (query.get("hash") or [""])[0]
            if re.fullmatch(r"[0-9a-f]{4,40}", h):
                src += "&hash=" + h
            return {"kind": "iframe", "src": src}
        return None

    if re.search(r"\.(mp4|webm|ogg)$", u.path, re.I):
        return {"kind": "file", "src": url}
    return None


def _clean_video(video):
    video = (video or "").strip()
    if video and not URL_PATTERN.match(video):
        raise AccountError("Ссылка на видео должна начинаться с https://")
    return video or None


def _item(row):
    return {"id": row["id"], "title": row["title"], "position": row["position"], "subject": row["subject"] or "",
            "summary": row["summary"] or "", "video": row["video"], "embed": embed(row["video"])}


def _get(topic_id):
    with connect() as conn:
        return conn.execute("SELECT * FROM topics WHERE id = ?", (topic_id,)).fetchone()


def _own(teacher_row, topic_id):
    row = _get(topic_id)
    if row is None or not accounts.teaches(teacher_row["id"], row["cls"]):
        raise AccountError("Тема не найдена среди ваших классов.")
    return row


def _author(teacher_row, topic_id):
    """Менять и удалять тему может только тот, кто её создал."""
    row = _own(teacher_row, topic_id)
    accounts.must_manage(teacher_row["id"], row["created_by"], row["cls"], "эту тему")
    return row


def list_for(user, cls=None):
    """Темы класса по порядку программы."""
    if user["role"] == STUDENT:
        cls = user["cls"]
    elif not accounts.teaches(user["id"], cls or ""):
        raise AccountError("Этот класс не закреплён за вами.")
    with connect() as conn:
        rows = conn.execute("SELECT * FROM topics WHERE cls = ? ORDER BY COALESCE(subject, ''), position, id",
                            (accounts.normalize_class(cls),)).fetchall()
    items = [_item(r) for r in rows]
    if user["role"] != STUDENT:
        for item, r in zip(items, rows):
            item["can_edit"] = accounts.can_manage(user["id"], r["created_by"], r["cls"])
    return items


def create(teacher_row, cls, title, subject=None):
    if not accounts.teaches(teacher_row["id"], cls or ""):
        raise AccountError("Этот класс не закреплён за вами.")
    title = (title or "").strip()[:200]
    if not title:
        raise AccountError("Напишите название темы.")
    cls = accounts.normalize_class(cls)
    subject = accounts.pick_subject(teacher_row["id"], subject)
    with connect() as conn:
        count = conn.execute("SELECT COUNT(*) FROM topics WHERE cls = ?", (cls,)).fetchone()[0]
        last = conn.execute("SELECT COALESCE(MAX(position), 0) FROM topics WHERE cls = ? AND COALESCE(subject, '') = ?",
                            (cls, subject or "")).fetchone()[0]
        if count >= MAX_TOPICS:
            raise AccountError(f"В классе не больше {MAX_TOPICS} тем.")
        cur = conn.execute("INSERT INTO topics (cls, title, position, created_by, created, subject) VALUES (?, ?, ?, ?, ?, ?)",
                           (cls, title, last + 1, teacher_row["id"], now_iso(), subject))
        return cur.lastrowid


def update(teacher_row, topic_id, data):
    """Меняет то, что пришло: название, конспект, видео. Возвращает тему."""
    _author(teacher_row, topic_id)
    fields = {}
    if "title" in data:
        title = str(data.get("title") or "").strip()[:200]
        if not title:
            raise AccountError("Напишите название темы.")
        fields["title"] = title
    if "summary" in data:
        fields["summary"] = accounts.fit(data.get("summary"), 30000, "Конспект")
    if "video" in data:
        fields["video"] = _clean_video(str(data.get("video") or ""))
    if fields:
        with connect() as conn:
            conn.execute(f"UPDATE topics SET {', '.join(k + ' = ?' for k in fields)} WHERE id = ?",
                         (*fields.values(), topic_id))
    return _item(_get(topic_id))


def move(teacher_row, topic_id, direction):
    """Сдвигает тему вверх (-1) или вниз (+1) в программе."""
    row = _own(teacher_row, topic_id)
    op, order = ("<", "DESC") if direction < 0 else (">", "ASC")
    with connect() as conn:
        other = conn.execute(f"SELECT id, position FROM topics WHERE cls = ? AND COALESCE(subject, '') = ? AND position {op} ? "
                             f"ORDER BY position {order} LIMIT 1",
                             (row["cls"], row["subject"] or "", row["position"])).fetchone()
        if other:
            conn.execute("UPDATE topics SET position = ? WHERE id = ?", (other["position"], row["id"]))
            conn.execute("UPDATE topics SET position = ? WHERE id = ?", (row["position"], other["id"]))


def delete(teacher_row, topic_id):
    _author(teacher_row, topic_id)
    with connect() as conn:
        conn.execute("DELETE FROM topics WHERE id = ?", (topic_id,))


def copy(teacher_row, from_cls, to_cls, ids=None):
    """Копирует темы (с конспектом и видео) из одного своего класса в другой.
    ids — какие темы; пусто — все. Темы с таким же названием в классе-получателе пропускаются.
    Возвращает (скопировано, пропущено)."""
    for c in (from_cls, to_cls):
        if not accounts.teaches(teacher_row["id"], c or ""):
            raise AccountError("Этот класс не закреплён за вами.")
    from_cls, to_cls = accounts.normalize_class(from_cls), accounts.normalize_class(to_cls)
    if from_cls == to_cls:
        raise AccountError("Выберите другой класс.")
    with connect() as conn:
        rows = conn.execute("SELECT * FROM topics WHERE cls = ? ORDER BY position, id", (from_cls,)).fetchall()
        if ids:
            wanted = {int(i) for i in ids}
            rows = [r for r in rows if r["id"] in wanted]
        # повтор — та же тема того же предмета; программа каждого предмета идёт своим порядком
        existing = {((r["subject"] or ""), r["title"].strip().lower())
                    for r in conn.execute("SELECT title, subject FROM topics WHERE cls = ?", (to_cls,))}
        count = conn.execute("SELECT COUNT(*) FROM topics WHERE cls = ?", (to_cls,)).fetchone()[0]
        last = {(r[0] or ""): r[1] for r in conn.execute(
            "SELECT subject, MAX(position) FROM topics WHERE cls = ? GROUP BY COALESCE(subject, '')", (to_cls,))}
        copied = skipped = 0
        for r in rows:
            subj = r["subject"] or ""
            if (subj, r["title"].strip().lower()) in existing:
                skipped += 1
                continue
            if count + copied >= MAX_TOPICS:
                raise AccountError(f"В классе не больше {MAX_TOPICS} тем.")
            last[subj] = last.get(subj, 0) + 1
            conn.execute("INSERT INTO topics (cls, title, position, summary, video, created_by, created, subject) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                         (to_cls, r["title"], last[subj], r["summary"], r["video"], teacher_row["id"],
                          now_iso(), r["subject"]))
            copied += 1
    return copied, skipped
