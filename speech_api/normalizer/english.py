"""The English reading rules. Every rule has its "text -> spoken" cases in tests/test_english.py.

Dates are day first, as the company writes them, and a พ.ศ. year is read as ค.ศ.
"""

import re
from datetime import date

from num2words import num2words

from .thai import AMOUNT, FIRST_BUDDHIST_YEAR, MAX_NUMBER_DIGITS, MAX_PLAIN_DIGITS, PHONE, phone_groups

_DIGITS = dict(zip("0123456789", "zero one two three four five six seven eight nine".split()))


def spell(text: str) -> str:
    """Each digit and letter by itself, with a pause (comma) at each separator."""
    groups = re.split(r"[^0-9A-Za-z]+", text)
    return ", ".join(" ".join(_DIGITS.get(c, c.upper()) for c in group) for group in groups if group)


def _integer(written: str) -> str:
    digits = written.replace(",", "")
    too_long = len(digits) > (MAX_NUMBER_DIGITS if "," in written else MAX_PLAIN_DIGITS)
    if too_long or (len(digits) > 1 and digits[0] == "0"):
        return spell(digits)
    return _plain(num2words(int(digits)))


def _decimal(whole: str, fraction: str | None) -> str:
    return _integer(whole) + (" point " + " ".join(_DIGITS[d] for d in fraction) if fraction else "")


def _plain(words: str) -> str:
    return words.replace(",", "").replace(" and ", " ")


# ------------------------------------------------------------ dates: 1 Dec 2026, Dec 1, 2026, 01/12/2026, 2026-12-01

_MONTHS = "January February March April May June July August September October November December".split()
_NUMBER_OF = {m.lower(): i for i, m in enumerate(_MONTHS, 1)} | {m[:3].lower(): i for i, m in enumerate(_MONTHS, 1)}
_NUMBER_OF["sept"] = 9
_MONTH = r"(?P<month>" + "|".join(sorted(_NUMBER_OF, key=len, reverse=True)) + r")\b\.?"
_DAY = r"(?P<day>\d{1,2})(?:st|nd|rd|th)?"
_YEAR = r"(?:,?\s+(?P<year>\d{4})(?![\d:]|[.,]\d))?"
_DAY_FIRST = re.compile(rf"(?<![\w.,/:-]){_DAY}\s+(?:of\s+)?{_MONTH}{_YEAR}", re.IGNORECASE)
_MONTH_FIRST = re.compile(rf"\b{_MONTH}\s+{_DAY}(?![\d:%]|[.,]\d|\s?(?:am|pm)\b){_YEAR}", re.IGNORECASE)
_SLASH_DATE = re.compile(r"(?<![\w/.-])(\d{1,2})/(\d{1,2})/(\d{4})(?![\w/-])")
_ISO_DATE = re.compile(r"(?<![\w/.-])(\d{4})-(\d{2})-(\d{2})(?![\w/-])")


def dates(text: str) -> str:
    def read(whole: str, day: str, month: int, year: str | None) -> str:
        number = int(year) if year else None
        if number and number >= FIRST_BUDDHIST_YEAR:
            number -= 543
        try:
            date(number or 2000, month, int(day))  # 2000: a leap year, so 29 February is a day
        except ValueError:
            return whole
        spoken = f"{_MONTHS[month - 1]} {num2words(int(day), to='ordinal')}"
        return spoken + (f", {_plain(num2words(number, to='year'))}" if number else "")

    for pattern in (_DAY_FIRST, _MONTH_FIRST):
        text = pattern.sub(lambda m: read(m[0], m["day"], _NUMBER_OF[m["month"].lower()], m["year"]), text)
    text = _SLASH_DATE.sub(lambda m: read(m[0], m[1], int(m[2]), m[3]), text)
    return _ISO_DATE.sub(lambda m: read(m[0], m[3], int(m[2]), m[1]), text)


# ------------------------------------------------------------ times: 14:30, 2:30 pm, 9 am

_CLOCK = r"(?:[01]?\d|2[0-3]):[0-5]\d"
_HALF = r"(?:\s?(?P<half>[ap])\.?m\b\.?)"
_TIME = re.compile(rf"(?<![\w.:,])(?P<from>{_CLOCK})(?:\s?[-–]\s?(?P<to>{_CLOCK}))?(?![\d:]){_HALF}?", re.IGNORECASE)
_GLUED = re.compile(rf"(?<=[A-Za-z]{{2}})(?={_CLOCK}(?![\d:]))")  # at14:30, but not the T14:30 of a computer's date
_HOUR = re.compile(rf"(?<![\w.:,])(?P<hour>1[0-2]|0?[1-9]){_HALF}", re.IGNORECASE)


def times(text: str) -> str:
    def read(m: re.Match) -> str:
        half = f"{m['half'].upper()}M" if m["half"] else None
        end = "." if half and m[0].endswith(".") and not text[m.end() :].strip() else ""
        if not m["to"]:
            return _clock(m["from"], half) + end
        return f"{_clock(m['from'], None)} to {_clock(m['to'], half)}{end}"

    def read_hour(m: re.Match) -> str:
        end = "." if m[0].endswith(".") and not text[m.end() :].strip() else ""
        return f"{_integer(str(int(m['hour'])))} {m['half'].upper()}M{end}"

    text = _TIME.sub(read, _GLUED.sub(" ", text))
    return _HOUR.sub(read_hour, text)


def _clock(written: str, half: str | None) -> str:
    """AM or PM is added only when it is certain: 14:30, 00:15 and 09:00, but not 9:00 or 10:30."""
    hour, minute = (int(part) for part in written.split(":"))
    if hour >= 13:
        half = "PM"
    elif half is None and written.startswith("0"):
        half = "AM"
    spoken = _integer(str((hour - 1) % 12 + 1))
    if minute:
        spoken += (" oh " if minute < 10 else " ") + _integer(str(minute))
    elif half is None:
        spoken += " o'clock"
    return f"{spoken} {half}" if half else spoken


# ------------------------------------------------------------ phone numbers: 081-234-5678

_SHORT_PHONE = re.compile(r"\b((?:call|dial|phone|hotline|tel)\b[.:]?\s+)(\d{3,5})(?![\w:%]|[.,-]\d)", re.IGNORECASE)


def phones(text: str) -> str:
    def read(m: re.Match) -> str:
        return ("plus " if m[0].startswith("+") else "") + spell(phone_groups(m[0]))

    text = PHONE.sub(read, text)
    return _SHORT_PHONE.sub(lambda m: m[1] + spell(m[2]), text)


# ------------------------------------------------------------ money: 1,250.50 baht, ฿99, $5

# one, more, one hundredth, hundredths
_CURRENCIES = {
    "baht": ("baht", "baht", "satang", "satang"),
    "dollar": ("dollar", "dollars", "cent", "cents"),
    "euro": ("euro", "euros", "cent", "cents"),
    "pound": ("pound", "pounds", "penny", "pence"),
}
_SIGNS = {"฿": "baht", "thb": "baht", "$": "dollar", "usd": "dollar", "€": "euro", "£": "pound"}
_SUM = rf"(?:{AMOUNT})(?:\.\d{{1,2}})?"
_BEFORE = re.compile(
    rf"(?<!\w)(?P<sign>฿|THB|\$|USD|€|£)\s?(?P<from>{_SUM})(?:\s?[-–]\s?(?P<to>{_SUM}))?(?![\d.,]?\d)"
    r"(?P<scale>\s(?:thousand|million|billion)\b)?",
    re.IGNORECASE,
)
_AFTER = re.compile(rf"(?<![\w.,/-])(?:(?P<from>{_SUM})\s?[-–]\s?)?(?P<to>{_SUM})\s?(?P<sign>baht|THB|USD)\b", re.IGNORECASE)


def money(text: str) -> str:
    def before(m: re.Match) -> str:
        if m["scale"]:
            start = _decimal(*_parts(m["from"])) + (" to " + _decimal(*_parts(m["to"])) if m["to"] else "")
            return f"{start}{m['scale']} {_CURRENCIES[_SIGNS[m['sign'].lower()]][1]}"
        if m["to"]:
            return f"{_decimal(*_parts(m['from']))} to {_money(m['to'], m['sign'])}"
        return _money(m["from"], m["sign"])

    def after(m: re.Match) -> str:
        return (_decimal(*_parts(m["from"])) + " to " if m["from"] else "") + _money(m["to"], m["sign"])

    return _AFTER.sub(after, _BEFORE.sub(before, text))


def _parts(written: str) -> tuple[str, str | None]:
    whole, _, fraction = written.partition(".")
    return whole, fraction or None


def _money(written: str, sign: str) -> str:
    one, more, small_one, small_more = _CURRENCIES[_SIGNS.get(sign.lower(), sign.lower())]
    whole, fraction = _parts(written)
    small = int((fraction or "0").ljust(2, "0"))
    parts = []
    if not small or whole.strip("0,"):
        parts.append(f"{_integer(whole)} {one if whole == '1' else more}")
    if small:
        parts.append(f"{_integer(str(small))} {small_one if small == 1 else small_more}")
    return " and ".join(parts)


# ------------------------------------------------------------ units and abbreviations: 80 km/h, 5 kg, No. 5

_UNITS = {
    "km/h": ("kilometer per hour", "kilometers per hour"),
    "km": ("kilometer", "kilometers"),
    "cm": ("centimeter", "centimeters"),
    "mm": ("millimeter", "millimeters"),
    "kg": ("kilogram", "kilograms"),
    "hr": ("hour", "hours"),
    "hrs": ("hour", "hours"),
    "min": ("minute", "minutes"),
    "mins": ("minute", "minutes"),
}
_UNIT = re.compile(
    rf"(?<![\w.,])(?P<number>(?:{AMOUNT})(?:\.\d+)?)\s?(?P<unit>" + "|".join(sorted(_UNITS, key=len, reverse=True)) + r")\b(?!/)"
)


def abbreviations(text: str) -> str:
    text = _UNIT.sub(lambda m: f"{m['number']} {_UNITS[m['unit']][m['number'] != '1']}", text)
    text = re.sub(r"\bNo\.\s?(?=\d)", "number ", text, flags=re.IGNORECASE)
    return re.sub(r"\s&\s", " and ", text)


# ------------------------------------------------------------ codes: TH2611A0042

# As in Thai: an airline's two characters and up to four digits, only after "flight". Not a short word in capitals
# (FLIGHT AT 1430), nor a count (Flight TG 5 times).
_FLIGHT = (
    r"(?<![A-Za-z0-9])(?!(?:AT|BY|IN|IS|NO|OF|ON|OR|TO)\b)(?:[A-Z]{2}|[A-Z][0-9]|[0-9][A-Z])[^\S\n]*[0-9]{1,4}[A-Z]?"
    r"(?![A-Za-z0-9]|[.,:][0-9])(?![^\S\n]*(?:times|flights|seats|passengers|people|hours|minutes|dollars|baht|%))"
)
_FLIGHTS = re.compile(
    rf"\b(?i:flights?)(?:[^\S\n]+(?i:numbers?|nos?\.?))?[^\S\n]+{_FLIGHT}"
    rf"(?:[^\S\n]*(?:,[^\S\n]*(?i:and|or)\b|,|/|\b(?i:and|or)\b)[^\S\n]*{_FLIGHT})*"
)
_FLIGHT_GAP = re.compile(rf"(?={_FLIGHT})([A-Z0-9]{{2}})[^\S\n]+(?=[0-9])")


def flights(text: str) -> str:
    """FD 3437 becomes FD3437, which codes() spells out."""
    return _FLIGHTS.sub(lambda m: _FLIGHT_GAP.sub(r"\1", m[0]), text)


_ORDINAL = re.compile(r"(?<![\w.,])(\d{1,4})(?:st|nd|rd|th)\b", re.IGNORECASE)
_TOKEN = re.compile(r"(?<![A-Za-z0-9])[A-Z0-9]+(?:[-/][A-Z0-9]+)*(?![A-Za-z0-9])")


def codes(text: str) -> str:
    text = _ORDINAL.sub(lambda m: _plain(num2words(int(m[1]), to="ordinal")), text)

    def read(m: re.Match) -> str:
        return spell(m[0]) if re.search("[A-Z]", m[0]) and re.search("[0-9]", m[0]) else m[0]

    return _TOKEN.sub(read, text)


# ------------------------------------------------------------ every other number

_RANGE = re.compile(rf"(?<![\w.,/-])({AMOUNT})(?:\.(\d+))?\s?[-–]\s?({AMOUNT})(?:\.(\d+))?(?![\w/-]|[.,]\d)")
_NUMBER = re.compile(rf"(?P<minus>(?:(?<=\s)|^)-)?(?P<whole>{AMOUNT})(?:\.(?P<fraction>\d+))?")


def numbers(text: str) -> str:
    def read_range(m: re.Match) -> str:
        first, last = (float(f"{whole.replace(',', '')}.{part or 0}") for whole, part in ((m[1], m[2]), (m[3], m[4])))
        return m[0] if first >= last else f"{_decimal(m[1], m[2])} to {_decimal(m[3], m[4])}"

    def read(m: re.Match) -> str:
        spoken = ("minus " if m["minus"] else "") + _decimal(m["whole"], m["fraction"])
        # Never joined to a letter beside it: 5pm2 -> five pm two
        before = " " if m.start() and text[m.start() - 1].isalpha() else ""
        after = " " if text[m.end() : m.end() + 1].isalpha() else ""
        return before + spoken + after

    text = _RANGE.sub(read_range, text)
    text = _NUMBER.sub(read, text)
    return re.sub(r"\s?%", " percent", text)
