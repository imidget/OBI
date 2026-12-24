"""Проверка кода класса и загрузки списка учеников из Excel. python test_roster.py"""

import io
import os
import tempfile
import zipfile

tmp = tempfile.mkdtemp()
os.environ["DB_FILE"] = os.path.join(tmp, "test.db")
os.environ["TEACHER_INVITE_CODE"] = "code-1"
os.environ["OPERATOR_PASSWORD"] = "test-password-123"

from openpyxl import Workbook, load_workbook  # noqa: E402

import server  # noqa: E402
import yearend  # noqa: E402
from db import connect  # noqa: E402
server.accounts.request_teacher_class = server.accounts.add_teacher_class  # подтверждение классов проверяет test_approval.py

passed = failed = 0


def check(name, ok, detail=""):
    global passed, failed
    ok = bool(ok)
    passed += ok
    failed += not ok
    print("PASS" if ok else "FAIL", name, "" if ok else f"\n     {detail}")


def client(ip):
    c = server.app.test_client()
    c.environ_base["REMOTE_ADDR"] = ip
    return c


def student(ip, surname, name, cls, code, pw="pass123"):
    c = client(ip)
    return c, c.post("/api/register", json={"role": "student", "surname": surname, "name": name, "cls": cls, "code": code, "pw": pw})


def xlsx(*rows):
    book = Workbook()
    for r in rows:
        book.active.append(r)
    out = io.BytesIO()
    book.save(out)
    return out.getvalue()


def upload(c, cls, data, headers=None):
    return c.post("/api/students/import/check", data={"cls": cls, "file": (io.BytesIO(data), "list.xlsx")},
                  headers={"X-Vektor": "1"} if headers is None else headers)


teacher, other = client("10.20.0.1"), client("10.20.0.2")
teacher.post("/api/register", json={"role": "teacher", "subjects": "Алгебра", "surname": "Иванова", "name": "Мария", "pw": "x" * 12, "code": "code-1"})
other.post("/api/register", json={"role": "teacher", "subjects": "Физика", "surname": "Ли", "name": "Анна", "pw": "y" * 12, "code": "code-1"})
for cls in ("9А", "9Б"):
    teacher.post("/api/classes", json={"cls": cls})

# 1. Код класса
code = teacher.get("/api/class-code?cls=9А").get_json()["code"]
check("у класса есть код", len(code) == 9 and code[4] == "-", code)
check("код не меняется сам", teacher.get("/api/class-code?cls=9а").get_json()["code"] == code)
check("у другого класса другой код", teacher.get("/api/class-code?cls=9Б").get_json()["code"] != code)
check("чужой учитель код не видит", other.get("/api/class-code?cls=9А").status_code == 403)
check("чужой учитель код не меняет", other.post("/api/class-code", json={"cls": "9А", "action": "new"}).status_code == 403)
c, r = student("10.20.1.1", "Чужой", "Некто", "9А", "")
check("без кода не зарегистрироваться", r.status_code == 400 and "Код не подошёл" in r.get_json()["error"], r.get_json())
check("и рейтинг класса не виден", c.get("/api/rating").status_code == 401)
check("неверный код — отказ", student("10.20.1.1", "Чужой", "Некто", "9А", "AAAA-AAAA")[1].status_code == 400)
check("код другого класса — отказ", student("10.20.1.1", "Чужой", "Некто", "9Б", code)[1].status_code == 400)
check("класс без кода — такой же ответ", "Код не подошёл" in student("10.20.1.1", "Чужой", "Некто", "7В", "")[1].get_json()["error"])
ilya, r = student("10.20.1.2", "Петров", "Илья", "9 а", code.lower().replace("-", " "))
check("с кодом — получилось (регистр и дефис не важны)", r.status_code == 200, r.get_json())
check("ученик код класса не видит", ilya.get("/api/class-code?cls=9А").status_code == 403)
r = student("10.20.1.3", "Петров", "Илья", "9А", code)[1]
check("тёзке подсказывают вписать отчество", r.status_code == 400 and "отчество" in r.get_json()["error"], r.get_json())
check("тёзка с отчеством регистрируется", student("10.20.1.3", "Петров", "Илья Сергеевич", "9А", code)[1].status_code == 200)
new = teacher.post("/api/class-code", json={"cls": "9А", "action": "new"}).get_json()["code"]
check("новый код отменяет старый", new != code and student("10.20.1.4", "Поздний", "Ученик", "9А", code)[1].status_code == 400)
check("уже записанный ученик остался", ilya.get("/api/me").get_json()["user"]["cls"] == "9А")
check("регистрацию можно закрыть", teacher.post("/api/class-code", json={"cls": "9А", "action": "close"}).get_json()["code"] == "")
check("закрыто: ни старый, ни пустой код не подходит", all(student("10.20.1.4", "Поздний", "Ученик", "9А", x)[1].status_code == 400 for x in (new, "", "-")))
check("закрытый класс сам не открывается", teacher.get("/api/class-code?cls=9А").get_json()["code"] == "")
new = teacher.post("/api/class-code", json={"cls": "9А", "action": "new"}).get_json()["code"]
codes = [student("10.20.9.9", "Подбор", "Кода", "9А", "WRONG")[1].status_code for _ in range(62)]
check("подбор кода останавливается", codes[59] == 400 and codes[60] == 429, codes[-4:])
L = "абвгдежзиклмнопрстуфхцчшэюя"
b_code = teacher.get("/api/class-code?cls=9Б").get_json()["code"]
ok = [student("10.20.8.8", "Уч" + L[i % 27] + L[i // 27], "Имя", "9Б", b_code)[1].status_code for i in range(35)]
check("больше 30 учеников с одного школьного адреса — можно", ok == [200] * 35, ok)

# 2. Чтение Excel
r = upload(teacher, "9А", xlsx(["Список 9А класса"], [], ["№", "Фамилия", "Имя", "Отчество"], [1, "СИДОРОВ", "ОЛЕГ", "Иванович"], [2, "Орлова", "Анна-Мария", None],
                               [3, "Петров", "Илья", ""], [4, "Ким", "Ли", "А"], [5, "Ким", "Ли", "Б"], [6, "Белов", "Ян"], [7, "Белов", "Ян"], [8, "123", "Имя"])).get_json()
rows = {(x["surname"], x["name"]): x["status"] for x in r["rows"]}
check("заголовки найдены не в первой строке, номера пропущены", len(r["rows"]) == 8 and ("Орлова", "Анна-Мария") in rows, r)
check("ЗАГЛАВНЫЕ приведены к обычному виду", rows.get(("Сидоров", "Олег")) == "new", rows)
check("кто уже зарегистрирован — отмечен", rows.get(("Петров", "Илья")) == "exists", rows)
check("тёзки различаются отчеством", rows.get(("Ким", "Ли А")) == "new" and rows.get(("Ким", "Ли Б")) == "new", rows)
check("тёзка без отчества — повтор", [x["status"] for x in r["rows"] if x["surname"] == "Белов"] == ["new", "bad"], r["rows"])
check("цифры вместо фамилии — ошибка в строке", rows.get(("123", "Имя")) == "bad", rows)
r = upload(teacher, "9А", xlsx(["ФИО ребёнка", "Класс"], ["Зуев Лев Петрович", "9А"], ["Юдин Марк", "9Б"])).get_json()["rows"]
check("один столбец ФИО", (r[0]["surname"], r[0]["name"], r[0]["status"]) == ("Зуев", "Лев", "new"), r)
check("ученик другого класса не добавится", r[1]["status"] == "bad" and "9Б" in r[1]["note"], r)
r = upload(teacher, "9А", xlsx([1, "Зуев", "Лев"], [2, "Юдин Марк Олегович"])).get_json()["rows"]
check("таблица без заголовков", [(x["surname"], x["name"]) for x in r] == [("Зуев", "Лев"), ("Юдин", "Марк")], r)
check("пустой файл — понятная ошибка", "не нашлось" in upload(teacher, "9А", xlsx(["", ""])).get_json()["error"])
check("не Excel — понятная ошибка", ".xlsx" in upload(teacher, "9А", b"hello").get_json()["error"])
z = io.BytesIO()
with zipfile.ZipFile(z, "w", zipfile.ZIP_DEFLATED) as f:
    f.writestr("xl/workbook.xml", b"0" * (41 * 1024 * 1024))
check("архив-«бомба» отклонён", "слишком большой" in upload(teacher, "9А", z.getvalue()).get_json()["error"])
check("чужой класс — нельзя", upload(other, "9А", xlsx(["Зуев", "Лев"])).status_code == 400)
check("ученику — нельзя", upload(ilya, "9А", xlsx(["Зуев", "Лев"])).status_code == 403)
check("без особого заголовка (CSRF) — нельзя", upload(teacher, "9А", xlsx(["Зуев", "Лев"]), headers={}).status_code == 400)
t = teacher.get("/api/students/template.xlsx")
check("образец скачивается", [c.value for c in load_workbook(io.BytesIO(t.data)).active[1]] == ["Фамилия", "Имя", "Отчество"])

# 3. Создание аккаунтов
names = [{"surname": "Зуев", "name": "Лев"}, {"surname": "Ким", "name": "Ли А"}]
check("после проверки файла аккаунты ещё не созданы", not any(s["surname"] == "Зуев" for s in teacher.get("/api/students").get_json()["students"]))
check("чужой учитель не создаёт", other.post("/api/students/import", json={"cls": "9А", "rows": names}).status_code == 400)
r = teacher.post("/api/students/import", json={"cls": "9А", "rows": names}).get_json()
check("аккаунты созданы, у каждого свой пароль", r["ok"] and len({s["password"] for s in r["students"]}) == 2, r)
lev = client("10.20.2.1")
r2 = lev.post("/api/login", json={"role": "student", "surname": "Зуев", "name": "Лев", "cls": "9А", "pw": r["students"][0]["password"]}).get_json()
check("вход по временному паролю", r2["ok"] and r2["user"]["must_change"], r2)
check("до смены пароля платформа закрыта", lev.get("/api/homework").status_code == 403)
check("после смены — открыта", lev.post("/api/password", json={"new": "мой-пароль-1"}).get_json()["ok"] and lev.get("/api/homework").status_code == 200)
r = teacher.post("/api/students/import", json={"cls": "9А", "rows": [{"surname": "Новый", "name": "Первый"}, names[0]]})
have = [s["surname"] for s in teacher.get("/api/students").get_json()["students"]]
check("если один уже есть — не создаётся никто", r.status_code == 400 and "Новый" not in have, r.get_json())
r = teacher.post("/api/students/import", json={"cls": "9Б", "rows": [{"surname": "Лишний", "name": "Уч" + x} for x in L[:6]]})
check("больше 40 в классе — нельзя", r.status_code == 400 and "40" in r.get_json()["error"], r.get_json())
check("странные данные — ошибка, а не сбой", all(teacher.post("/api/students/import", json={"cls": "9А", "rows": x}).status_code == 400
                                                 for x in (None, [], "abc", [1], [{"surname": "<b>", "name": "x"}])))

# 4. Новый учебный год
yearend.run()
with connect() as conn:
    check("после перевода классов старые коды не действуют", conn.execute("SELECT COUNT(*) FROM class_codes").fetchone()[0] == 0)
check("у 10А новый код", teacher.get("/api/class-code?cls=10А").get_json()["code"] not in ("", new))

print(f"\nИтого: {passed} PASS, {failed} FAIL")
raise SystemExit(1 if failed else 0)
