"""Админка платформы в браузере: /admin

Вход по паролю ADMIN_PASSWORD из .env (отдельно от пароля панели поддержки).
Что умеет администратор:
- видеть сводку: сколько учеников, учителей, классов, заданий;
- управлять кодом приглашения учителей: новый код, закрыть регистрацию, вернуть код из .env;
- сбрасывать пароли и удалять аккаунты учителей;
- находить ученика по фамилии и сбрасывать ему пароль или удалять аккаунт.
То же самое можно сделать в терминале командой python manage.py (см. manage.py).
"""

import hmac
import os
import secrets

from flask import Blueprint, redirect, render_template, request, session

import accounts
import ratelimit
from db import connect

bp = Blueprint("admin", __name__)

LOGIN_ATTEMPTS, LOGIN_WINDOW = 5, 15 * 60


def admin_password():
    return os.getenv("ADMIN_PASSWORD", "")


def is_admin():
    return bool(session.get("admin")) and bool(admin_password())


def new_invite_code():
    alphabet = "abcdefghjkmnpqrstuvwxyz23456789"
    return "-".join("".join(secrets.choice(alphabet) for _ in range(4)) for _ in range(4))


def stats():
    with connect() as conn:
        one = lambda q: conn.execute(q).fetchone()[0]  # noqa: E731
        return {
            "students": one("SELECT COUNT(*) FROM users WHERE role = 'student'"),
            "teachers": one("SELECT COUNT(*) FROM users WHERE role = 'teacher'"),
            "classes": one("SELECT COUNT(DISTINCT cls) FROM users WHERE role = 'student'"),
            "homework": one("SELECT COUNT(*) FROM homework"),
            "messages": one("SELECT COUNT(*) FROM messages"),
        }


def teachers():
    with connect() as conn:
        rows = conn.execute("SELECT * FROM users WHERE role = 'teacher'").fetchall()
        result = []
        for r in rows:
            result.append({"id": r["id"], "name": accounts.full_name(r) or r["login"] or "—",
                           "created": r["created"][:10], "classes": accounts.teacher_classes(r["id"])})
    return sorted(result, key=lambda t: t["name"].lower())


def find_students(query):
    query = accounts.norm(query)
    if len(query) < 2:
        return []
    with connect() as conn:
        rows = conn.execute("SELECT id, surname, name, cls, pts, created FROM users WHERE role = 'student'").fetchall()
    found = [dict(r) for r in rows if query in accounts.norm(f"{r['surname']} {r['name']}")]
    return sorted(found, key=lambda r: (r["surname"].lower(), r["name"].lower()))[:50]


def delete_user(user_id):
    """Удаляет аккаунт и всё, что принадлежит только ему."""
    with connect() as conn:
        for table, column in (("solved", "user_id"), ("points_log", "user_id"), ("extensions", "user_id"),
                              ("purchases", "user_id"), ("attempts", "user_id"), ("favorites", "user_id"), ("lesson_answers", "user_id"), ("submissions", "user_id"),
                              ("teacher_classes", "teacher_id"), ("messages", "student_id"),
                              ("messages", "teacher_id")):
            conn.execute(f"DELETE FROM {table} WHERE {column} = ?", (user_id,))
        conn.execute("DELETE FROM users WHERE id = ?", (user_id,))


def page(**extra):
    q = request.args.get("q", "")
    return render_template("admin.html", stats=stats(), teachers=teachers(), invite=accounts.invite_code(),
                           invite_from_env=not _invite_overridden(), q=q, students=find_students(q), **extra)


def _invite_overridden():
    with connect() as conn:
        return conn.execute("SELECT 1 FROM settings WHERE key = 'invite_code'").fetchone() is not None


@bp.get("/admin")
def admin():
    if not admin_password():
        return "Админка отключена: в файле .env не задан ADMIN_PASSWORD.", 503
    if not is_admin():
        return render_template("login.html", error=None, action="/admin/login", subtitle="Администратор платформы")
    return page(notice=None)


@bp.post("/admin/login")
def admin_login():
    if not admin_password():
        return redirect("/admin")
    key = f"admin-login:{request.remote_addr}"
    if ratelimit.count(key, LOGIN_WINDOW) >= LOGIN_ATTEMPTS:
        return render_template("login.html", action="/admin/login", subtitle="Администратор платформы",
                               error="Слишком много неудачных попыток. Попробуйте через 15 минут."), 429
    if hmac.compare_digest(request.form.get("password", "").encode(), admin_password().encode()):
        ratelimit.reset(key)
        session.clear()
        session["admin"] = True
        session.permanent = True
        return redirect("/admin")
    ratelimit.record(key)
    return render_template("login.html", action="/admin/login", subtitle="Администратор платформы",
                           error="Неверный пароль"), 401


@bp.post("/admin/logout")
def admin_logout():
    session.clear()
    return redirect("/admin")


@bp.post("/admin/invite")
def admin_invite():
    if not is_admin():
        return redirect("/admin")
    action = request.form.get("action")
    if action == "new":
        accounts.set_invite_code(new_invite_code())
        notice = "Новый код создан. Старый больше не действует."
    elif action == "close":
        accounts.set_invite_code("")
        notice = "Регистрация учителей закрыта."
    elif action == "env":
        accounts.set_invite_code(None)
        notice = "Снова действует код из файла .env."
    else:
        notice = None
    return page(notice=notice)


@bp.post("/admin/reset")
def admin_reset():
    if not is_admin():
        return redirect("/admin")
    try:
        user_id = int(request.form.get("user_id", 0))
        user = accounts.get_user(user_id)
        temp = accounts.reset_password(user_id, user["role"] if user else accounts.STUDENT)
    except (ValueError, TypeError, accounts.AccountError):
        return page(notice="Пользователь не найден.")
    return page(notice=None, temp={"who": accounts.display_name(user), "password": temp})


@bp.post("/admin/delete")
def admin_delete():
    if not is_admin():
        return redirect("/admin")
    try:
        user_id = int(request.form.get("user_id", 0))
    except ValueError:
        return page(notice="Пользователь не найден.")
    user = accounts.get_user(user_id)
    if user is None:
        return page(notice="Пользователь не найден.")
    if request.form.get("confirm", "").strip().lower() != "удалить":
        return page(notice="Чтобы удалить аккаунт, впишите в поле слово «удалить».")
    delete_user(user_id)
    return page(notice=f"Аккаунт удалён: {accounts.display_name(user)}.")
