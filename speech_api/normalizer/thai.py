"""The Thai reading rules, and what the other languages share with them (numbers' shapes, phone numbers, the lexicon).

Every rule has its "text -> spoken" cases in tests/test_thai.py.
"""

import re
from datetime import date

from pythainlp.tokenize import word_tokenize
from pythainlp.util import num_to_thaiword

# ------------------------------------------------------------ reading digits, numbers and letters

_DIGITS = dict(zip("0123456789", "ศูนย์ หนึ่ง สอง สาม สี่ ห้า หก เจ็ด แปด เก้า".split()))
_LETTERS = dict(
    zip(
        "ABCDEFGHIJKLMNOPQRSTUVWXYZ",
        (
            "เอ บี ซี ดี อี เอฟ จี เอช ไอ เจ เค แอล เอ็ม เอ็น โอ พี คิว อาร์ เอส ที ยู วี ดับเบิลยู เอ็กซ์ วาย แซด"
        ).split(),
    )
)
# Longer numbers are identifiers, not amounts: read digit by digit (and int() is never given a huge string).
MAX_NUMBER_DIGITS = 15
MAX_PLAIN_DIGITS = 9

AMOUNT = r"\d{1,3}(?:,\d{3})+|\d+"


def spell(text: str) -> str:
    """Each digit and letter by itself, with a pause (comma) at each separator."""
    groups = re.split(r"[^0-9A-Za-zก-ฮ]+", text)
    return ", ".join(" ".join(_character(c) for c in group) for group in groups if group)


def _character(c: str) -> str:
    return _DIGITS.get(c) or _LETTERS.get(c.upper()) or c + "อ"


def read_integer(written: str) -> str:
    digits = written.replace(",", "")
    leading_zero = len(digits) > 1 and digits[0] == "0"
    too_long = len(digits) > (MAX_NUMBER_DIGITS if "," in written else MAX_PLAIN_DIGITS)
    if leading_zero or too_long:
        return spell(digits)
    return num_to_thaiword(int(digits))


def _read_decimal(whole: str, fraction: str | None) -> str:
    return read_integer(whole) + ("จุด" + "".join(_DIGITS[d] for d in fraction) if fraction else "")


# ------------------------------------------------------------ Thai digits: ๑๒๓ -> 123

_THAI_DIGITS = str.maketrans("๐๑๒๓๔๕๖๗๘๙", "0123456789")


def thai_digits(text: str) -> str:
    return text.translate(_THAI_DIGITS)


# ------------------------------------------------------------ the company's words: ThingTag -> ทิงแท็ก


def company_words(text: str, lexicon: dict[str, str]) -> str:
    """Replaces every written form at once, the longest first. A Latin word matches whole, in any case."""
    if not lexicon:
        return text
    readings = {written.lower(): reading for written, reading in lexicon.items()}
    pattern = "|".join(
        (r"(?<![A-Za-z0-9])" if written[0].isascii() else "")
        + re.escape(written)
        + (r"(?![A-Za-z0-9])" if written[-1].isascii() else "")
        for written in sorted(readings, key=len, reverse=True)
    )
    return re.sub(pattern, lambda m: readings[m[0].lower()], text, flags=re.IGNORECASE)


# ------------------------------------------------------------ dates: 1 ธ.ค. 2026

_MONTHS = (
    "มกราคม กุมภาพันธ์ มีนาคม เมษายน พฤษภาคม มิถุนายน กรกฎาคม สิงหาคม กันยายน ตุลาคม พฤศจิกายน ธันวาคม"
).split()
_SHORT_MONTHS = "ม.ค. ก.พ. มี.ค. เม.ย. พ.ค. มิ.ย. ก.ค. ส.ค. ก.ย. ต.ค. พ.ย. ธ.ค.".split()
_MONTH_NUMBER = {name: i for names in (_MONTHS, _SHORT_MONTHS) for i, name in enumerate(names, 1)}

FIRST_BUDDHIST_YEAR = 2400  # a four-digit year from here on is already พ.ศ.
_MONTH = "|".join(re.escape(name) for name in _MONTH_NUMBER)
_ERA = r"พ\.ศ\.|ค\.ศ\.|พุทธศักราช|คริสต์ศักราช"

_WRITTEN_DATE = re.compile(
    rf"(?:(?P<label>วันที่)?\s*(?<![\d.,/:-])(?P<day>\d{{1,2}})(?:\s?[-–]\s?(?P<last>\d{{1,2}}))?\s?)?"
    rf"(?<![ก-๙.])(?P<month>{_MONTH})"
    rf"(?:\s*(?P<era>{_ERA})?\s*(?P<year>\d{{4}})(?![\d,.:/-]?\d))?"
)
_SLASH_DATE = re.compile(r"(?:วันที่\s*)?(?<![\d/.-])(\d{1,2})/(\d{1,2})/(\d{4})(?![\d/-])")
_ISO_DATE = re.compile(r"(?:วันที่\s*)?(?<![A-Za-z\d/.-])(\d{4})-(\d{2})-(\d{2})(?![A-Za-z\d/-])")
_ERA_YEAR = re.compile(rf"(?P<era>{_ERA})\s*(?P<year>\d{{4}})(?!\d)")


def dates(text: str, buddhist_year: bool) -> str:
    def written(m: re.Match) -> str:
        day, last = m["day"], m["last"]
        if any(d and not 1 <= int(d) <= 31 for d in (day, last)):
            return m[0]
        spoken = _MONTHS[_MONTH_NUMBER[m["month"]] - 1]
        if day:
            days = read_integer(str(int(day))) + (f"ถึง{read_integer(str(int(last)))}" if last else "")
            spoken = f"วันที่{days} {spoken}"
        if m["year"]:
            spoken += " " + _year(m["year"], m["era"], buddhist_year)
        # The match may have taken the space before the day.
        return (" " if m[0][0].isspace() else "") + spoken

    def numeric(whole: str, year: str, month: str, day: str) -> str:
        gregorian = int(year) - 543 if int(year) >= FIRST_BUDDHIST_YEAR else int(year)
        try:
            date(gregorian, int(month), int(day))
        except ValueError:
            return whole
        return f"วันที่{read_integer(str(int(day)))} {_MONTHS[int(month) - 1]} {_year(year, None, buddhist_year)}"

    text = _WRITTEN_DATE.sub(written, text)
    text = _SLASH_DATE.sub(lambda m: numeric(m[0], m[3], m[2], m[1]), text)
    text = _ISO_DATE.sub(lambda m: numeric(m[0], m[1], m[2], m[3]), text)
    return _ERA_YEAR.sub(lambda m: _year(m["year"], m["era"], buddhist_year), text)


def _year(written: str, era: str | None, buddhist_year: bool) -> str:
    """An era the writer gave is kept; without one, the preset decides how a ค.ศ. year is read."""
    year = int(written)
    if era:
        is_buddhist = era.startswith("พ")
    else:
        is_buddhist = year >= FIRST_BUDDHIST_YEAR
        if not is_buddhist and buddhist_year:
            year, is_buddhist = year + 543, True
    return ("พุทธศักราช" if is_buddhist else "คริสต์ศักราช") + read_integer(str(year))


# ------------------------------------------------------------ times: 14:30 น.

_CLOCK = r"(?:[01]?\d|2[0-4])"
_TIME = re.compile(
    rf"(?<![\d.:,])(?P<h1>{_CLOCK})(?P<s1>[:.])(?P<m1>[0-5]\d)"
    rf"(?:\s?[-–]\s?(?P<h2>{_CLOCK})(?P<s2>[:.])(?P<m2>[0-5]\d))?"
    rf"(?![\d:]|[.,]\d)(?P<unit>\s?(?:น\.|นาฬิกา))?"
)


def times(text: str) -> str:
    def read(m: re.Match) -> str:
        # 14.30 is a time only when it says so; 14:30 always is.
        if not m["unit"] and "." in (m["s1"], m["s2"]):
            return m[0]
        spoken = _clock(m["h1"], m["m1"])
        return spoken + ("ถึง" + _clock(m["h2"], m["m2"]) if m["h2"] else "")

    return _TIME.sub(read, text)


def _clock(hour: str, minute: str) -> str:
    spoken = read_integer(str(int(hour))) + "นาฬิกา"
    return spoken + (read_integer(str(int(minute))) + "นาที" if int(minute) else "")


# ------------------------------------------------------------ licence plates: 1กข 1234

# After the word ทะเบียน any plate is one, a truck's 70-1234 too. Without it only 1กข 1234, and not a number with a
# unit or a counting word (5กก 100, 3คน 50).
_NAMED_PLATE = re.compile(r"(ทะเบียน(?:รถ)?\s*)(\d?[ก-ฮ]{1,3}[\s-]?\d{1,4}|\d{2}-\d{4})(?!\d)")
_PLATE = re.compile(r"(?<![\dก-๙A-Za-z.,])(\d(?!กก|กม|ซม|มม|ชม|คน|วน|รถ|ผล|หน|นท)[ก-ฮ]{2}[\s-]?\d{1,4})(?![\d,.:]?\d)")


def plates(text: str) -> str:
    text = _NAMED_PLATE.sub(lambda m: m[1] + _plate(m[2]), text)
    return _PLATE.sub(lambda m: _plate(m[1]), text)


def _plate(written: str) -> str:
    return spell(written).replace(",", "")


# ------------------------------------------------------------ phone numbers: 081-234-5678

PHONE = re.compile(
    r"(?<![\dA-Za-z+.,/-])(?:"
    r"(?P<intl>\+66[\s-]?\d{1,2}[\s-]?\d{3}[\s-]?\d{3,4})"
    r"|0\d{1,2}[\s-]\d{3}[\s-]?\d{3,4}|0\d{2}-\d{7}"
    r"|0\d{8,9}"
    r")(?![\dA-Za-z]|[,./-]\d)"
)
_SHORT_PHONE = re.compile(r"((?:โทรศัพท์|โทร\.?|สายด่วน|เบอร์)\s*)(\d{3,5})(?![\d,.:-]?\d)")


def phone_groups(written: str) -> str:
    """Grouped the same however it was written: 02-123-4567, 053-123-456, 081-234-5678. With +66, as written."""
    if written.startswith("+"):
        return written
    n = re.sub(r"\D", "", written)
    first = 2 if len(n) == 9 and n.startswith("02") else 3
    return f"{n[:first]}-{n[first:first + 3]}-{n[first + 3:]}"


def phones(text: str) -> str:
    def read(m: re.Match) -> str:
        return ("บวก " if m["intl"] else "") + spell(phone_groups(m[0]))

    text = PHONE.sub(read, text)
    return _SHORT_PHONE.sub(lambda m: m[1] + spell(m[2]), text)


# ------------------------------------------------------------ money: 1,250.50 บาท

_MONEY_RANGE = re.compile(rf"(?<![\d.,/A-Za-z-])({AMOUNT})\s?[-–]\s?(?=(?:{AMOUNT})(?:\.\d{{1,2}})?\s?บาท)")
_MONEY = re.compile(
    rf"(?<![\d.,A-Za-z])(?:฿\s?(?P<a1>{AMOUNT})(?:\.(?P<f1>\d{{1,2}}))?(?![\d.,]?\d)(?:\s?บาท)?"
    rf"|(?P<a2>{AMOUNT})(?:\.(?P<f2>\d{{1,2}}))?\s?บาท)"
)


def money(text: str) -> str:
    def read(m: re.Match) -> str:
        whole, satang = m["a1"] or m["a2"], int((m["f1"] or m["f2"] or "0").ljust(2, "0"))
        baht = "" if satang and not whole.strip("0,") else read_integer(whole) + "บาท"
        return baht + (read_integer(str(satang)) + "สตางค์" if satang else "")

    return _MONEY.sub(read, _MONEY_RANGE.sub(lambda m: read_integer(m[1]) + "ถึง", text))


# ------------------------------------------------------------ abbreviations: กม., จ., ฯลฯ

_ABBREVIATIONS = {
    "กม.": "กิโลเมตร",
    "ซม.": "เซนติเมตร",
    "มม.": "มิลลิเมตร",
    "กก.": "กิโลกรัม",
    "ชม.": "ชั่วโมง",
    "จ.": "จังหวัด",
    "ต.": "ตำบล",
    "ถ.": "ถนน",
    "ซ.": "ซอย",
    "กทม.": "กรุงเทพมหานคร",
    "พ.ศ.": "พุทธศักราช",
    "ค.ศ.": "คริสต์ศักราช",
}
# Without a space before it: only after these words, because any other Thai letter may belong to it.
_PLACE = re.compile(r"(?:(?<=ที่)|(?<=ใน)|(?<=ไป))[จตถซ]\.(?=\s?[ก-๙]{2})(?![ก-ฮ]\.)")
_ABBREVIATION = re.compile(r"(?<![ก-๙.])(?:" + "|".join(re.escape(a) for a in _ABBREVIATIONS) + r")(?![ก-ฮ]\.)")
# อ. is also อาจารย์: an อำเภอ only when a จังหวัด follows it.
_DISTRICT = re.compile(r"(?<![ก-๙.])อ\.(?=\s?[ก-๙]{1,40}\s+(?:จ\.|จังหวัด))")


def abbreviations(text: str) -> str:
    text = text.replace("ฯลฯ", "และอื่น ๆ").replace("กรุงเทพฯ", "กรุงเทพมหานคร")
    text = _DISTRICT.sub("อำเภอ", text)
    text = _PLACE.sub(lambda m: _ABBREVIATIONS[m[0]], text)
    return _ABBREVIATION.sub(lambda m: _ABBREVIATIONS[m[0]], text)


# ------------------------------------------------------------ tracking and document codes: TH2611A0042

# An airline's two characters and up to four digits. Only after เที่ยวบิน, because USD 3437 is an amount, and not before a
# word that counts: TG 5 เที่ยว is five flights.
_FLIGHT = (
    r"(?<![A-Za-z0-9])(?:[A-Z]{2}|[A-Z][0-9]|[0-9][A-Z])[^\S\n]*[0-9]{1,4}[A-Z]?(?![A-Za-z0-9]|[.,:][0-9])"
    r"(?![^\S\n]*(?:เที่ยว(?!บิน)|ลำ|ที่นั่ง|คน|บาท|%))"
)
_FLIGHTS = re.compile(
    rf"เที่ยวบิน(?:ที่|หมายเลข)?[^\S\n]*{_FLIGHT}(?:[^\S\n]*(?:,|/|และ|หรือ|กับ)[^\S\n]*{_FLIGHT})*"
)
_FLIGHT_GAP = re.compile(rf"(?={_FLIGHT})([A-Z0-9]{{2}})[^\S\n]+(?=[0-9])")


def flights(text: str) -> str:
    """FD 3437 becomes FD3437, which codes() spells out."""
    return _FLIGHTS.sub(lambda m: _FLIGHT_GAP.sub(r"\1", m[0]), text)


_TOKEN = re.compile(r"(?<![A-Za-z0-9])[A-Z0-9]+(?:[-/][A-Z0-9]+)*(?![A-Za-z0-9])")
_LONE_LETTER = re.compile(r"(?<![A-Za-z0-9'&.-])(?<![A-Za-z] )[A-Z](?![A-Za-z0-9'&.-]| [A-Za-z])")


def codes(text: str) -> str:
    """Capital letters and digits together are spelled out, and so is a letter by itself (อาคาร B)."""

    def read(m: re.Match) -> str:
        has_letter, has_digit = re.search("[A-Z]", m[0]), re.search("[0-9]", m[0])
        return spell(m[0]) if has_letter and has_digit else m[0]

    return _LONE_LETTER.sub(lambda m: _LETTERS[m[0]], _TOKEN.sub(read, text))


# ------------------------------------------------------------ every other number: 1,250  3.14  -5  5-10  50%

_RANGE = re.compile(rf"(?<![\d.,/A-Za-z-])({AMOUNT})(?:\.(\d+))?\s?[-–]\s?({AMOUNT})(?:\.(\d+))?(?![\d/A-Za-z-]|[.,]\d)")
_NUMBER = re.compile(rf"(?P<minus>(?:(?<=\s)|^)-)?(?P<whole>{AMOUNT})(?:\.(?P<fraction>\d+))?")


def numbers(text: str) -> str:
    def read(m: re.Match) -> str:
        return ("ลบ" if m["minus"] else "") + _read_decimal(m["whole"], m["fraction"])

    def read_range(m: re.Match) -> str:
        first, last = (float(f"{whole.replace(',', '')}.{part or 0}") for whole, part in ((m[1], m[2]), (m[3], m[4])))
        if first >= last:  # a score (3-1), not a range
            return m[0]
        return f"{_read_decimal(m[1], m[2])}ถึง{_read_decimal(m[3], m[4])}"

    text = _RANGE.sub(read_range, text)
    text = _NUMBER.sub(read, text)
    return re.sub(r"\s?%", "เปอร์เซ็นต์", text)


# ------------------------------------------------------------ ๆ: เด็ก ๆ -> เด็กเด็ก

_REPEAT = re.compile(r"\s*ๆ")
_THAI_RUN = re.compile(r"[ก-ฺเ-ๅ็-๎]+$")
_MAX_WORD = 50  # how far back to look for the word: keeps word segmentation fast on any text


def repeats(text: str) -> str:
    """The word before each ๆ is said again; a ๆ with no Thai word before it is left out."""
    first, *rest = _REPEAT.split(text)
    spoken = first
    for following in rest:
        run = _THAI_RUN.search(spoken[-_MAX_WORD:])
        if run:
            spoken += word_tokenize(run[0], engine="newmm")[-1]
        spoken += following
    return spoken
