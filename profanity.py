"""Фильтр нецензурной лексики.

Как работает:
1. Из сообщения делаются несколько «очищенных» вариантов:
   латинские буквы-двойники → русские (xyй → хуй), транслит (pizdec → пиздец),
   цифры и знаки → буквы (3аебал → заебал, 6лядь → блядь), растянутые буквы
   схлопываются (хууууй → хуй), буквы через пробел или точку склеиваются (х у й → хуй).
2. В каждом варианте ищутся корни мата в начале слова (с приставками),
   а самые однозначные корни — в любом месте слова (нупиздец).
3. Слово со звёздочками (х*й, б**дь) проверяется перебором букв вместо звёздочек.
4. Список исключений защищает обычные слова (страховать, колебание, употреблять…).
"""

import itertools
import re

RUSSIAN = "абвгдеёжзийклмнопрстуфхцчшщъыьэюя"

# Латинские буквы, которые выглядят как русские
LOOKALIKE = str.maketrans({
    "a": "а", "b": "в", "c": "с", "e": "е", "h": "н", "k": "к", "m": "м",
    "o": "о", "p": "р", "t": "т", "x": "х", "y": "у", "u": "и",
})

# Цифры и знаки вместо букв
SYMBOLS = str.maketrans({
    "0": "о", "3": "з", "4": "ч", "6": "б", "1": "и", "@": "а", "$": "с", "€": "е",
})

# Транслит: сначала сочетания из двух букв, потом одиночные
TRANSLIT_PAIRS = [("sch", "щ"), ("sh", "ш"), ("ch", "ч"), ("zh", "ж"), ("kh", "х"),
                  ("ya", "я"), ("yo", "ё"), ("yu", "ю"), ("ja", "я"), ("ju", "ю")]
TRANSLIT_SINGLE = {
    "a": "а", "b": "б", "c": "ц", "d": "д", "e": "е", "f": "ф", "g": "г", "h": "х",
    "i": "и", "j": "й", "k": "к", "l": "л", "m": "м", "n": "н", "o": "о", "p": "п",
    "q": "к", "r": "р", "s": "с", "t": "т", "u": "у", "v": "в", "w": "в", "x": "х", "z": "з",
}

# Корни, которые ищутся в начале слова (возможно, после приставки)
PREFIX = (r"(?:на|по|ни|от|отъ|за|у|вы|раз|разъ|рас|при|об|объ|до|с|съ|въ|подъ|про|пере|недо|"
          r"из|изъ|ис)?")
WORD_START_PATTERN = re.compile(
    r"(?<![а-яё])" + PREFIX + r"(?:"
    r"ху[йеёяию]"
    r"|пизд"
    r"|[её]б(?:а|у|л|ы|и|н|ет|ёт|ош|ск|ук|ырь)"
    r"|бля(?:д|т|$)"
    r"|сук(?:а|и|е|у|ой|ин|ам|ами)(?![а-яё])"
    r"|муд(?:ак|ач|ил|оз|ень)"
    r"|долб[оа][её]б"
    r"|пид[оа]р|педик|педр"
    r"|г[ао]ндон"
    r"|залуп"
    r"|шлюх|шалав"
    r"|манд(?:а|ы|е|у|ой|ятин)(?![а-яё])"
    r"|дроч"
    r"|минет"
    r")"
)

# Однозначные корни: ищутся в любом месте слова (нупиздец, тыблядь)
ANYWHERE_PATTERN = re.compile(r"пизд|бляд|хуй|хуё|хуя|ебан|еблан|ёбан|уёб|уеб(?:ок|ищ)")

# Обычные слова, внутри которых встречаются похожие буквы
WHITELIST = re.compile(
    r"страх|колеб|оскорбл|употреб|потреб|истреб|скреб|греб|погреб|хлеб|"
    r"небо|ребен|ребят|требов|учебн|себе|тебе|корабл|ансамбл|рубл|"
    r"хуан|хулиган|сукн|сукр|мудр|мандарин|мандат|мандол|"
    r"рубля|гребля|дробля|разграбля|подрубля|оскорбля|стебля|избранн"
)

LETTER_WORD = re.compile(r"[a-zа-яё0-9@$€*]+")


def _collapse_repeats(text):
    """хууууй → хуй, бляяяя → бля (две и больше одинаковых буквы подряд → одна)."""
    return re.sub(r"(.)\1+", r"\1", text)


def _join_spaced_letters(text):
    """х у й, п.и.з.д.е.ц, х-у-й → склеивает одиночные буквы, разделённые пробелами или знаками."""
    return re.sub(r"(?<!\w)(?:\w[\s.\-_,*]+){2,}\w(?!\w)",
                  lambda m: re.sub(r"[\s.\-_,*]", "", m.group()), text)


def _transliterate(word):
    """pizdec → пиздец, blyat → блят, huy → хуй."""
    for latin, russian in TRANSLIT_PAIRS:
        word = word.replace(latin, russian)
    result = []
    for i, ch in enumerate(word):
        if ch == "y":
            # «y» после гласной — это «й» (huy), иначе «ы»
            prev = result[-1] if result else ""
            result.append("й" if prev in "аеёиоуыэюя" else "ы")
        else:
            result.append(TRANSLIT_SINGLE.get(ch, ch))
    return "".join(result)


def _variants(text):
    """Все «очищенные» варианты сообщения, в которых ищем мат."""
    base = text.lower().replace("ё", "е")
    base = _join_spaced_letters(base)
    variants = set()
    for step in (base, base.translate(SYMBOLS)):
        variants.add(step)
        variants.add(step.translate(LOOKALIKE))                    # xyй → хуй
        variants.add(" ".join(_transliterate(w) if re.fullmatch(r"[a-z0-9]+", w) else w
                              for w in step.split()))              # pizdec → пиздец
    return {_collapse_repeats(v) for v in variants} | variants


def _word_is_bad(word):
    """Проверяет одно слово (уже очищенное)."""
    if WHITELIST.search(word):
        return False
    return bool(WORD_START_PATTERN.search(word) or ANYWHERE_PATTERN.search(word))


def _starred_word_is_bad(word):
    """х*й, б**дь: подставляем русские буквы вместо звёздочек (не больше двух звёздочек)."""
    stars = word.count("*")
    letters = word.replace("*", "")
    if stars > 2:
        # «б***» — почти всегда замаскированный мат, если слово начинается с типичной буквы
        return len(letters) >= 1 and letters[0] in "хпбеёсм"
    for combo in itertools.product(RUSSIAN, repeat=stars):
        candidate = word
        for letter in combo:
            candidate = candidate.replace("*", letter, 1)
        if _word_is_bad(candidate):
            return True
    return False


def _strip_markup_stars(word):
    """**Итог** — это жирный текст, а не маскировка: звёздочки по краям слова убираем.
    Оставляем их только у коротких слов вроде «б***» или «х**»: это почти всегда скрытый мат."""
    letters = word.strip("*")
    if word.endswith("*") and 1 <= len(letters) <= 2 and not word.startswith("*"):
        return word
    return letters


def contains_profanity(message):
    """True, если в сообщении есть нецензурная лексика."""
    for variant in _variants(message):
        for word in LETTER_WORD.findall(variant):
            word = _strip_markup_stars(word)
            if not word:
                continue
            if "*" in word:
                if _starred_word_is_bad(word.translate(LOOKALIKE)):
                    return True
            elif _word_is_bad(word):
                return True
    return False
