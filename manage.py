"""Команды администратора платформы (запускаются в терминале сервера).

    python manage.py teachers                 — список учителей
    python manage.py reset-teacher ID         — временный пароль учителю
    python manage.py reset-student ID         — временный пароль ученику
    python manage.py delete-user ID           — удалить аккаунт (с баллами и решениями)

Номер (ID) показывает команда teachers, у учеников — раздел «Ученики» в панели учителя.
"""

import sys

from dotenv import load_dotenv

load_dotenv()

import accounts  # noqa: E402
from db import connect  # noqa: E402


def teachers():
    with connect() as conn:
        rows = conn.execute("SELECT * FROM users WHERE role = 'teacher' ORDER BY surname").fetchall()
    if not rows:
        print("Учителей пока нет.")
    for r in rows:
        print(f"{r['id']:>5}  {accounts.full_name(r) or r['login']}  (создан {r['created'][:10]})")


def reset(user_id, role):
    temp = accounts.reset_password(user_id, role)
    print(f"Временный пароль: {temp}")
    print("Сообщите его лично. При входе нужно будет придумать новый пароль.")


def delete(user_id):
    user = accounts.get_user(user_id)
    if user is None:
        sys.exit("Пользователь не найден.")
    name = accounts.display_name(user)
    if input(f"Удалить {name}? Это нельзя отменить. Напишите «да»: ").strip().lower() != "да":
        sys.exit("Отменено.")
    with connect() as conn:
        conn.execute("DELETE FROM solved WHERE user_id = ?", (user_id,))
        conn.execute("DELETE FROM users WHERE id = ?", (user_id,))
    print("Удалено.")


if __name__ == "__main__":
    args = sys.argv[1:]
    try:
        if args == ["teachers"]:
            teachers()
        elif len(args) == 2 and args[0] == "reset-teacher":
            reset(int(args[1]), accounts.TEACHER)
        elif len(args) == 2 and args[0] == "reset-student":
            reset(int(args[1]), accounts.STUDENT)
        elif len(args) == 2 and args[0] == "delete-user":
            delete(int(args[1]))
        else:
            print(__doc__)
    except (accounts.AccountError, ValueError) as e:
        sys.exit(f"Ошибка: {e}")
