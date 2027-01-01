"""Local word normalization. Identifiers remain exact even under fuzzy matching."""

import re
import unicodedata
from threading import local

import snowballstemmer

from .vocabulary import GROUPS
from .vocabulary import STOP as SKIP

VERSION = 7
WORD = re.compile(
    r"[^\W_](?:[^\W_]|[\u0900-\u0903\u093a-\u094f\u0951-\u0957\u0962\u0963])*"
)
FOLD = str.maketrans("áàäâãçéèêëğíîïıñóôöõşúüûё", "aaaaaceeeegiiiinoooosuuuе")


DECIMAL = str.maketrans("०१२३४५६७८९", "0123456789")


def normalize(s):
    folded = unicodedata.normalize("NFKC", s).casefold().replace("i\u0307", "i")
    return folded.translate(FOLD).translate(DECIMAL)


STOP = set(normalize(SKIP).split())
CODE = re.compile(
    r"(?<!\w)[a-zа-я]{1,14}[-_/]?[0-9]{2,}(?:[a-zа-я][a-zа-я0-9]*)?(?:[-_/][a-zа-я0-9]+)*(?!\w)",
)
LATIN = re.compile("[a-z]{3,48}")
LETTER = dict(zip("abcdefghijklmnopqrstuvwxyz", "абкдефгхийклмнопкрстуввхыз"))
GROUP = {
    "shch": "щ",
    "sch": "щ",
    "sh": "ш",
    "ch": "ч",
    "zh": "ж",
    "ya": "я",
    "yu": "ю",
    "yo": "е",
    "ye": "е",
    "ts": "ц",
    "kh": "х",
    "iy": "ий",
    "yy": "ый",
    "ay": "ай",
    "ey": "ей",
    "oy": "ой",
}
LAT_PATTERN = re.compile(
    "|".join(k + "$" if k in ("iy", "yy", "ay", "ey", "oy") else k for k in GROUP)
    + "|."
)
LOCAL = local()


def stem(w):
    if not re.fullmatch("[а-я]{3,}", w):
        return w
    if not hasattr(LOCAL, "ru"):
        LOCAL.ru = snowballstemmer.stemmer("russian")
    return LOCAL.ru.stemWord(w) or w


ALIASES = {
    stem(w): stem(row.split()[0])
    for row in normalize(GROUPS).splitlines()
    for w in row.split()
}


COMPOUNDS = re.compile(
    r"(?<!\w)(?:"
    + "|".join(
        w.replace("_", r"[\s-]+")
        for w in sorted(ALIASES, key=len, reverse=True)
        if "_" in w
    )
    + r")(?!\w)"
)
COLORS = {
    stem(w)
    for w in "белый черный серый синий красный зеленый желтый розовый фиолетовый".split()
}


def canonical(w):
    if w.startswith("автомобил"):
        return stem("машина")
    word = stem(w)
    return ALIASES.get(word, word)


def tokens(s, *, query=False):
    s = re.sub(r"(?<=\d)[ \u00a0\u202f](?=\d{3}\b)", "", normalize(s))
    s = re.sub(r"(\d+)\s*(?:тыс(?:яч|ячи)?|к)\b", r"\g<1>000", s)
    s = re.sub(
        r"\b(\d{1,2})[./](\d{1,2})[./](\d{4})\b",
        lambda m: f"{m[3]}-{m[2].zfill(2)}-{m[1].zfill(2)}",
        s,
    )

    # Retain number-only searches for printed codes without relaxing a supplied suffix.
    def code(m):
        compact = re.sub("[-_/]", "", m[0])
        return (
            compact if query else compact + " " + " ".join(re.findall("[0-9]+", m[0]))
        )

    s = CODE.sub(code, s)
    s = COMPOUNDS.sub(lambda m: ALIASES[re.sub(r"[\s-]+", "_", m[0])], s)

    # Bind day, month and year into a single token to avoid mixing unrelated dates.
    def stamp(m):
        key = "date" + m[1] + m[2] + m[3]
        return key if query else key + " " + m[1] + " " + m[2] + " " + m[3]

    s = re.sub(r"\b(\d{4})-(\d{2})-(\d{2})\b", stamp, s)
    return list(
        dict.fromkeys(
            canonical(w)
            for w in dict.fromkeys(WORD.findall(s))
            if w not in STOP and len(w) <= 80
        )
    )
