"""Проверка, что скрипт сайта собран правильно: python test_scripts.py.

Скрипт платформы разбит на файлы в web/js/. Здесь проверяется, что:
- каждый файл подключён в index.html ровно один раз и в порядке из web/js/README.md;
- в index.html нет ссылок на несуществующие файлы, а старого web/script.js нет;
- в каждом файле нет синтаксических ошибок (если установлен Node.js).
"""

import os
import re
import shutil
import subprocess

HERE = os.path.dirname(os.path.abspath(__file__))
WEB = os.path.join(HERE, "web")
JS = os.path.join(WEB, "js")
passed = failed = 0


def check(name, ok, detail=""):
    global passed, failed
    ok = bool(ok)
    passed += ok
    failed += not ok
    print("PASS" if ok else "FAIL", name, "" if ok else f"\n     {detail}")


html = open(os.path.join(WEB, "index.html"), encoding="utf-8").read()
linked = re.findall(r'<script src="js/([^"]+)"></script>', html)
files = sorted(f for f in os.listdir(JS) if f.endswith(".js"))
table = re.findall(r"^\| \d+ \| `([^`]+)` \|", open(os.path.join(JS, "README.md"), encoding="utf-8").read(), re.M)

check("старого web/script.js нет (его заменили файлы в web/js/)", not os.path.exists(os.path.join(WEB, "script.js")))
check("index.html не ссылается на script.js", 'src="script.js"' not in html)
check("каждый файл из web/js/ подключён", sorted(linked) == files, {"не подключены": sorted(set(files) - set(linked)),
                                                                    "нет файла": sorted(set(linked) - set(files))})
check("ни один файл не подключён дважды", len(linked) == len(set(linked)), linked)
check("порядок в index.html совпадает с web/js/README.md", linked == table, {"index.html": linked, "README": table})
check("icons.js первый, за ним core.js, start.js последний", linked[:2] == ["icons.js", "core.js"] and linked[-1:] == ["start.js"])
pos = [html.find(f'src="js/{f}"') for f in linked]
check("скрипты подключены после разметки разделов", all(p > html.find('<section id="calendar">') for p in pos))

node = shutil.which("node")
if node:
    for f in linked:
        r = subprocess.run([node, "--check", os.path.join(JS, f)], capture_output=True, text=True)
        check(f"{f}: без синтаксических ошибок", r.returncode == 0, r.stderr.strip()[:300])
else:
    print("(Node.js не установлен — синтаксис файлов проверит test_pages.py в браузере)")

print(f"\nИтого: {passed} PASS, {failed} FAIL")
