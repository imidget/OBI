"""Админка платформы в браузере: /admin

Вход по паролю ADMIN_PASSWORD из .env (отдельно от пароля панели поддержки).
Что умеет администратор:
- видеть сводку: сколько учеников, учителей, классов, заданий;
- управлять кодом приглашения учителей: новый код, закрыть регистрацию, вернуть код из .env;
- подтверждать классы, которые добавляют учителя, и убирать лишние;
- сбрасывать пароли и удалять аккаунты учителей;
- находить ученика по фамилии и сбрасывать ему пароль или удалять аккаунт.
То же самое можно сделать в терминале командой python manage.py (см. manage.py).
"""

import hmac
import os
import secrets

from flask import Blueprint, redirect, render_template, request, session

import accounts
import bell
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
            "parents": one("SELECT COUNT(*) FROM users WHERE role = 'parent'"),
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
                           "created": r["created"][:10], "classes": accounts.teacher_classes(r["id"]),
                           "subjects": ", ".join(accounts.subjects_of(r))})
    return sorted(result, key=lambda t: t["name"].lower())


def class_requests():
    """Заявки учителей на классы: кто просит, сколько в классе учеников, кто его уже ведёт."""
    with connect() as conn:
        rows = conn.execute("SELECT r.cls, r.created AS asked, u.* FROM class_requests r JOIN users u ON u.id = r.teacher_id "
                            "ORDER BY r.created").fetchall()
        return [{"teacher_id": r["id"], "cls": r[0], "name": accounts.full_name(r), "subjects": ", ".join(accounts.subjects_of(r)),
                 "asked": r["asked"][:16].replace("T", " "),
                 "students": conn.execute("SELECT COUNT(*) FROM users WHERE role = 'student' AND cls = ?", (r[0],)).fetchone()[0],
                 "teachers": ", ".join(accounts.class_teachers(r[0]))} for r in rows]


def find_students(query):
    query = accounts.norm(query)
    if len(query) < 2:
        return []
    with connect() as conn:
        rows = conn.execute("SELECT id, role, surname, name, patronymic, cls, pts, created FROM users "
                            "WHERE role IN ('student', 'parent')").fetchall()
    found = [dict(r) for r in rows if query in accounts.norm(f"{r['surname']} {r['name']}")]
    return sorted(found, key=lambda r: (r["surname"].lower(), r["name"].lower()))[:50]


def delete_user(user_id):
    """Удаляет аккаунт и всё, что принадлежит только ему."""
    with connect() as conn:
        for table, column in (("solved", "user_id"), ("points_log", "user_id"), ("extensions", "user_id"),
                              ("purchases", "user_id"), ("attempts", "user_id"), ("favorites", "user_id"), ("lesson_answers", "user_id"), ("submissions", "user_id"), ("hw_answers", "user_id"), ("hw_finished", "user_id"), ("user_settings", "user_id"), ("tg_links", "user_id"), ("sent_notes", "user_id"),
                              ("teacher_classes", "teacher_id"), ("class_requests", "teacher_id"), ("messages", "student_id"),
                              ("parent_links", "parent_id"), ("parent_links", "student_id"), ("parent_codes", "student_id"), ("grades", "student_id"), ("grade_scales", "teacher_id"), ("notifications", "user_id"),
                              ("messages", "teacher_id")):
            conn.execute(f"DELETE FROM {table} WHERE {column} = ?", (user_id,))
        # фото решений ученика удаляются вместе с аккаунтом (картинки к заданиям учителя остаются в заданиях)
        import images
        for row in conn.execute("SELECT name FROM images WHERE owner_id = ? AND kind = 'answer'", (user_id,)).fetchall():
            try:
                os.remove(images.path(row["name"]))
            except OSError:
                pass
        conn.execute("DELETE FROM images WHERE owner_id = ? AND kind = 'answer'", (user_id,))
        conn.execute("DELETE FROM users WHERE id = ?", (user_id,))


def page(**extra):
    q = request.args.get("q", "")
    import backup
    backups = [{"name": b["name"], "size": backup._size(b["size"]), "created": b["created"].strftime("%d.%m.%Y %H:%M")}
               for b in backup.list_backups()[:7]]
    import yearend
    return render_template("admin.html", stats=stats(), teachers=teachers(), requests=class_requests(), invite=accounts.invite_code(),
                           invite_from_env=not _invite_overridden(), q=q, students=find_students(q),
                           backups=backups, backup_copy=bool(backup.BACKUP_COPY_DIR),
                           year_plan=yearend.plan(), year_label=yearend.year_label(), alumni=yearend.alumni_count(), **extra)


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


@bp.post("/admin/class")
def admin_class():
    """Заявка учителя на класс: подтвердить, отклонить; или убрать у учителя уже подтверждённый класс."""
    if not is_admin():
        return redirect("/admin")
    action, cls = request.form.get("action"), request.form.get("cls", "")
    try:
        teacher = accounts.get_user(int(request.form.get("teacher_id", 0)))
    except ValueError:
        teacher = None
    if teacher is None or teacher["role"] != accounts.TEACHER:
        return page(notice="Учитель не найден.")
    name = accounts.full_name(teacher)
    if action in ("approve", "reject"):
        try:
            found = accounts.answer_class_request(teacher["id"], cls, action == "approve")
        except accounts.AccountError as e:
            return page(notice=str(e))
        if not found:
            return page(notice="Этой заявки уже нет.")
        if action == "approve":
            bell.safely(bell.class_answer, teacher["id"], cls, f"Класс {cls} подтверждён. Теперь вам видны его ученики, код класса и задания.")
            return page(notice=f"Готово: {name} ведёт {cls}.")
        bell.safely(bell.class_answer, teacher["id"], cls, f"Администратор не подтвердил класс {cls}. Если это ошибка, свяжитесь с ним.")
        return page(notice=f"Заявка отклонена: {name}, {cls}.")
    if action == "remove" and accounts.teaches(teacher["id"], cls):
        accounts.remove_teacher_class(teacher["id"], cls)
        bell.safely(bell.class_answer, teacher["id"], cls, f"Администратор убрал у вас класс {cls}.")
        return page(notice=f"{name} больше не ведёт {cls}. Задания класса остались.")
    return page(notice="Класс не найден.")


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


@bp.post("/admin/backup")
def admin_backup():
    """Сделать резервную копию сейчас."""
    if not is_admin():
        return redirect("/admin")
    import backup
    try:
        info = backup.make("admin")
    except Exception as e:
        return page(notice=f"Копию сделать не удалось: {e}")
    return page(notice=f"Копия создана: {info['name']} ({backup._size(info['size'])}, пользователей: {info['users']}).")


@bp.get("/admin/backup/<name>")
def admin_backup_download(name):
    """Скачать копию к себе на компьютер — на случай, если сломается сам сервер."""
    if not is_admin():
        return redirect("/admin")
    import backup
    from flask import send_file
    path = backup.path_of(name)
    if path is None:
        return "Копия не найдена.", 404
    response = send_file(path, as_attachment=True, download_name=name, mimetype="application/zip")
    response.headers["Cache-Control"] = "no-store"
    return response


# ---------- Новый учебный год ----------

@bp.post("/admin/year")
def admin_year():
    """Перевод всех классов в следующий. Перед этим — резервная копия."""
    if not is_admin():
        return redirect("/admin")
    import backup
    import yearend
    if request.form.get("confirm", "").strip().lower() != "перевести":
        return page(notice="Чтобы перевести классы, впишите в поле слово «перевести».")
    try:
        copy = backup.make("перед переводом классов")
    except Exception as e:
        return page(notice=f"Перевод не начат: не получилось сделать резервную копию ({e}).")
    try:
        r = yearend.run()
    except accounts.AccountError as e:
        return page(notice=f"Перевод не выполнен, ничего не изменилось: {e}")
    lines = ", ".join(f"{c['from']} → {c['to'] or 'выпуск'}" for c in r["classes"])
    return page(notice=f"Готово: {lines}. Переведено учеников: {r['moved']}, выпускников: {r['graduated']}. "
                       f"В архив ушло ДЗ: {r['archived_homework']}, уроков: {r['archived_lessons']}. "
                       f"Резервная копия до перевода: {copy['name']}. Сообщите ученикам, что входить нужно с новым классом.")


@bp.post("/admin/student-class")
def admin_student_class():
    """Перевести одного ученика в другой класс (второй год, переход в параллель)."""
    if not is_admin():
        return redirect("/admin")
    import yearend
    try:
        student, cls = yearend.change_class(int(request.form.get("user_id", 0)), request.form.get("cls", ""))
    except (ValueError, accounts.AccountError) as e:
        return page(notice=str(e) if isinstance(e, accounts.AccountError) else "Ученик не найден.")
    return page(notice=f"{student['surname']} {student['name']} теперь в {cls}. Входить нужно с новым классом.")


@bp.post("/admin/alumni-delete")
def admin_alumni_delete():
    if not is_admin():
        return redirect("/admin")
    import yearend
    if request.form.get("confirm", "").strip().lower() != "удалить":
        return page(notice="Чтобы удалить аккаунты выпускников, впишите в поле слово «удалить».")
    n = yearend.delete_alumni(delete_user)
    return page(notice=f"Удалено аккаунтов выпускников: {n}.")
