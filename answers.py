"""Сравнение короткого ответа ученика с правильным: ДЗ, «Практика» и уроки.

Одно и то же число можно записать по-разному, и всё это верный ответ:
- 0,5 = 0.5 = 0,50 = ,5
- −3 = -3 = – 3 (на телефоне и в тексте с сайтов минус бывает длинным)
- 1000 = 1 000 = 1000,0 = +1000

Обыкновенные дроби (1/2) числом не считаются: если в задании просят «сократите дробь»,
ответ 2/4 не должен приниматься вместо 1/2. Единицы измерения («12 см») тоже не отбрасываются.
Если правильный ответ — не число, сравнивается текст без учёта регистра и лишних пробелов.
"""

import re
from decimal import Decimal

_MINUS = re.compile("[\u2212\u2010\u2011\u2012\u2013\u2014\uFE63\uFF0D]")   # − ‐ ‑ ‒ – — ﹣ -
_NUMBER = re.compile(r"[+-]?(?:(?:0|[1-9][0-9]*)(?:\.[0-9]*)?|\.[0-9]+)")
_THOUSANDS = re.compile(r"([+-]?[1-9][0-9]{0,2}(?: [0-9]{3})+)(\.[0-9]*)?")   # 1 000 или 12 500 000.5


def tidy(text):
    """Обычный минус вместо длинного, одиночные пробелы (в том числе вместо неразрывных)."""
    return " ".join(_MINUS.sub("-", str(text if text is not None else "")).split())


def _number(text):
    """Число или None."""
    s = re.sub(r"^([+-]) ", r"\1", tidy(text).replace(",", "."))   # «- 3» → «-3»
    if _THOUSANDS.fullmatch(s):
        s = s.replace(" ", "")
    return Decimal(s) if _NUMBER.fullmatch(s) else None


def _text(text):
    # пробел важен только между цифрами: «1 2» — это не 12
    return re.sub(r"(?<![0-9]) | (?![0-9])", "", tidy(text).replace(",", ".")).lower()


def same(given, expected):
    """Верен ли ответ."""
    if not tidy(given) or not tidy(expected):
        return False
    a, b = _number(given), _number(expected)
    if a is not None and b is not None:
        return a == b
    return _text(given) == _text(expected)
