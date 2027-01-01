"""Small, conservative fact grammar. Text is inert. Explicit fields take precedence."""

import re
from datetime import datetime, timedelta, timezone
from typing import Any

from .lexicon import normalize, tokens


def stamp(value: str | None = None, *, end: bool = False) -> str:
    """UTC ISO time. A date used as an upper bound includes the entire UTC day."""
    if value is None:
        dt = datetime.now(timezone.utc)
    else:
        if not isinstance(value, str) or not re.fullmatch(
            r"\d{4}-\d\d-\d\d(?:[T ]\d\d:\d\d(?::\d\d(?:\.\d{1,6})?)?(?:Z|[+-]\d\d:\d\d))?",
            value,
        ):
            raise ValueError("Use YYYY-MM-DD or ISO time with an explicit UTC offset")
        dt = datetime.fromisoformat(value)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
            if end:
                dt += timedelta(days=1, microseconds=-1)
    return dt.astimezone(timezone.utc).isoformat(timespec="microseconds")


def clean(value: str, limit: int = 240) -> str:
    if (
        not isinstance(value, str)
        or not value.strip()
        or len(value) > limit
        or "\x00" in value
        or any(0xD800 <= ord(c) <= 0xDFFF for c in value)
    ):
        raise ValueError(f"Expected nonempty text up to {limit} characters")
    return value.strip()


def identifier(text: str) -> str:
    words = tokens(text, query=True)
    return " ".join(sorted(set(words))) or normalize(text).strip(" .?!")


def subject_query(question: str) -> str:
    q = question.strip(" .?!")
    q = re.sub(
        r"^(?:(?:what|when|who|where|how much|which|is|are|was|were|has|holds|the|my|current|last|known|price of|status of|location of|of|где|сейчас|у кого|кто|хранит|мои?|мой|моя|какая|каков|какой|каковы|цена|статус|что с|когда|сколько стоит|находится|лежат|лежит|были|был|была|встреча с)\s+)+",
        "",
        q,
        flags=re.I,
    )
    return q.strip()


MAYBE = re.compile(
    r"\b(maybe|possibly|probably|might|guess|perhaps|could be|кажется|наверное|может быть|возможно|наверно|предположительно|вроде|вероятно)\b",
    re.I,
)
OLD = re.compile(
    r"\b(old photo|old document|formerly|undated|давно|когда-то|стар(?:ый|ое|ая|ого) (?:фото|снимок|документ|фотография|договор)|архивн\w*|примерно|около \d+)\b",
    re.I,
)
MONTHS = "января февраля марта апреля мая июня июля августа сентября октября ноября декабря".split()
MONTHS_EN = "january february march april may june july august september october november december".split()
DATE_PREFIX = re.compile(
    r"^(?:on )?(\d{4}-\d\d-\d\d|(?:\d{1,2} )?(?:"
    + "|".join(MONTHS + MONTHS_EN)
    + r")(?: \d{1,2})?(?:,? \d{4})?|yesterday|today|вчера|сегодня)(?:[,:]?\s+|$)",
    re.I,
)
RULES = [
    (
        "price",
        r"(?:цена |price of )(.+?)\s*(?:[:=]| is | стала | составляет | — )\s*(.+)",
    ),
    ("price", r"(.+?) (?:costs?|is priced at|стоит|подорожал[ао]? до) (.+)"),
    (
        "schedule",
        r"(.+?) (?:was |is |has been )?(?:cancell?ed|отмен[её]н[аоы]?|отменили)$",
    ),
    (
        "schedule",
        r"(.+?) (?:was |is )?(?:(?:rescheduled|postponed) (?:for|to)|moved to|перенес[её]н[аоы]? на|перенесли на|назначен[ао]? на|scheduled for) (.+)",
    ),
    (
        "location",
        r"(?:я |i )?(?:передал[аи]?|отдал[аи]?|дал[аи]?|вручил[аи]?|gave|handed|lent) (?:the |my )?(.+?) (?:to |во владение )?((?:my )?[\w-]+)$",
    ),
    (
        "location",
        r"(?:я |i )?(?:put|left|moved|placed|returned|положил[аи]?|переложил[аи]?|оставил[аи]?|вернул[аи]?|убрал[аи]?|поместил[аи]?) (?:the |my )?(.+?) (?:back )?((?:to|in|inside|on|at|with|в|во|на|под|у|к) .+)",
    ),
    (
        "location",
        r"(.+?) (?:(?:are|is|were|was|лежат|лежит|стоят|стоит|находятся|находится|теперь|снова|хранятся|хранится) )?(?:(?:now|currently|теперь|сейчас) )?(?:(?:no longer|not|не|больше не) )?((?:in|inside|at|on|with|в|во|на|под|у) .+)",
    ),
    ("value", r"(.+?)\s*(?:[:=]| is | are | — )\s*(.+)"),
]


def parse(text: str, uploaded: str) -> dict[str, Any]:
    s = " ".join(text[:1000].strip(" .!").split())
    if len(text) > 1000 or "\n" in text:
        return dict(
            subject="", key="note", value="", status="uncertain", day=None, undated=True
        )
    uncertain = bool(MAYBE.search(s)) or s.endswith("?")
    unknown = bool(OLD.search(s))
    s = MAYBE.sub("", s).strip(", ")
    s = OLD.sub("", s).strip(", :—-")
    day = None
    prefix = DATE_PREFIX.match(s)
    if prefix:
        part = prefix[1].casefold()
        anchor = datetime.fromisoformat(uploaded)
        if part in ("yesterday", "вчера", "сегодня", "today"):
            day = (
                (anchor - timedelta(days=int(part in ("yesterday", "вчера"))))
                .date()
                .isoformat()
            )
        elif re.fullmatch(r"\d{4}-\d\d-\d\d", part):
            day = part
        else:
            fields = part.replace(",", "").split()
            if len(fields) == 3:
                month = (
                    MONTHS.index(fields[1]) + 1
                    if fields[1] in MONTHS
                    else MONTHS_EN.index(fields[0]) + 1
                )
                number = fields[0] if fields[0].isdigit() else fields[1]
                day = f"{fields[2]}-{month:02}-{int(number):02}"
            else:
                unknown = True
        s = s[prefix.end() :]
    s = re.sub(r"^(?:correction|исправление|поправка)[: ,]+", "", s, flags=re.I)
    s = " ".join(re.sub(r"^(?:пользователь|the user) +", "", s, flags=re.I).split())
    negative = bool(re.search(r"\b(?:not|no longer|never|не|никогда)\b", s, re.I))
    result = dict(
        subject="",
        key="note",
        value="",
        status="uncertain" if uncertain else "negative" if negative else "confirmed",
        day=day,
        undated=unknown,
    )
    for key, pattern in RULES:
        match = re.fullmatch(pattern, s, re.I)
        if not match:
            continue
        name = match[1].strip()
        if len(name) > 160:
            continue
        value = (
            match[2]
            if match.lastindex == 2
            else ("отменена" if re.search("[а-я]", s, re.I) else "cancelled")
        )
        if key == "price" and not re.search(r"\d", value):
            continue
        if key == "location" and value.casefold() in (
            "отцу",
            "маме",
            "матери",
            "брату",
            "сестре",
            "другу",
            "папе",
            "сыну",
        ):
            value = (
                "у "
                + dict(
                    zip(
                        "отцу маме матери брату сестре другу папе сыну".split(),
                        "отца мамы матери брата сестры друга папы сына".split(),
                    )
                )[value.casefold()]
            )
        if key == "location" and re.match(r"(i )?(gave|handed|lent) ", s, re.I):
            value = "with " + value
        if len(value) > 500:
            continue
        result.update(subject=name, key=key, value=value)
        break
    return result
