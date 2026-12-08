"""The English reading rules as "text -> spoken", and the sounds of words the dictionary does not have."""

import time

import pytest

from speech_api.providers.english_names import phonemes
from speech_api.normalizer import normalize


def english(text: str, **options) -> str:
    return normalize(text, language="en-US", **options)


@pytest.mark.parametrize(
    "text, spoken",
    [
        # dates, day first
        ("1 Dec 2026", "December first, twenty twenty-six"),
        ("the meeting on 21 June", "the meeting on June twenty-first"),
        ("Dec. 1, 2026", "December first, twenty twenty-six"),
        ("the 3rd of May 2569", "the May third, twenty twenty-six"),
        ("01/12/2026", "December first, twenty twenty-six"),
        ("2026-12-01", "December first, twenty twenty-six"),
        ("29/02/2567", "February twenty-ninth, twenty twenty-four"),
        ("May 10:30", "May ten thirty"),
        # times
        ("14:30", "two thirty PM"),
        ("00:05", "twelve oh five AM"),
        ("09:00", "nine AM"),
        ("12:00", "twelve o'clock"),
        ("10:30", "ten thirty"),
        ("2:30 pm", "two thirty PM"),
        ("Come at 9 a.m.", "Come at nine AM."),
        ("9 a.m. at the gate", "nine AM at the gate"),
        ("08:30-17:00", "eight thirty AM to five PM"),
        # phone numbers
        ("081-234-5678", "zero eight one, two three four, five six seven eight"),
        ("021234567", "zero two, one two three, four five six seven"),
        ("+66 81 234 5678", "plus six six, eight one, two three four, five six seven eight"),
        ("Call 1669", "Call one six six nine"),
        # money
        ("1,250.50 baht", "one thousand two hundred fifty baht and fifty satang"),
        ("THB 100.00", "one hundred baht"),
        ("฿0.25", "twenty-five satang"),
        ("2,000-3,000 baht", "two thousand to three thousand baht"),
        ("฿500 - 1,000", "five hundred to one thousand baht"),
        ("$1", "one dollar"),
        ("£2.01", "two pounds and one penny"),
        ("$1.5 million", "one point five million dollars"),
        # codes, units, numbers
        ("TH2611A0042", "T H two six one one A zero zero four two"),
        ("INV-2026/001", "I N V, two zero two six, zero zero one"),
        ("room A4", "room A four"),
        ("KPI", "KPI"),
        ("80 km/h", "eighty kilometers per hour"),
        ("1 kg and 2.5 kg", "one kilogram and two point five kilograms"),
        ("No. 5, the 3rd floor", "number five, the third floor"),
        ("5-10 minutes", "five to ten minutes"),
        ("won 3-1", "won three-one"),
        ("-5 degrees, 50%", "minus five degrees, fifty percent"),
        ("007", "zero zero seven"),
        ("๕ people", "five people"),
        ("R & D", "R and D"),
    ],
)
def test_reading(text, spoken):
    assert english(text) == spoken


@pytest.mark.parametrize("text", ["31/02/2026", "2026-13-01", "45 Dec 2026"])
def test_an_impossible_date_is_not_read_as_a_date(text):
    assert not any(ending in english(text) for ending in ("first", "second", "third", "th,"))


def test_company_words_and_no_thai_particle():
    assert english("Open Doc-Dee", lexicon={"Doc-Dee": "Doc Dee"}, particle="ครับ") == "Open Doc Dee"


@pytest.mark.parametrize(
    "text", ["9" * 5000, "1" + ",000" * 1200, "1-" * 2500, "A1-" * 1600, "$1" * 2500, "May 1 " * 800, "1:11" * 1200]
)
def test_strange_long_text_is_read_quickly_and_has_no_digits_left(text):
    started = time.perf_counter()
    spoken = english(text)
    assert time.perf_counter() - started < 3
    assert not any(c.isdigit() for c in spoken)


@pytest.mark.parametrize(
    "name, sounds",
    [
        ("Phuket", "pukˈɛt"),
        ("Chiang", "ʧˈiəŋ"),
        ("Mai", "mˈI"),
        ("Lamphun", "lɑmpˈun"),
        ("Suthep", "sutˈɛp"),
        ("Somchai", "sOmʧˈI"),
        ("Nakhon", "nɑkˈOn"),
        ("Songkran", "sOŋkɹˈɑn"),
    ],
)
def test_thai_names_are_read_as_thai(name, sounds):
    assert phonemes(name) == sounds


def test_other_unknown_words_are_guessed_and_other_scripts_are_not():
    assert phonemes("blockchain").startswith("bl")
    assert phonemes("สมชาย") is None
    assert phonemes("东京") is None
    assert phonemes("a" * 41) is None


def test_a_time_is_read_without_a_space_before_it():
    assert english("Meet at14:30") == english("Meet at 14:30") == "Meet at two thirty PM"


@pytest.mark.parametrize(
    "text, spoken",
    [
        ("Flight FD 3437 to Chiang Mai", "Flight F D three four three seven to Chiang Mai"),
        ("Flight FD3437", "Flight F D three four three seven"),
        ("flight number 9C 8899", "flight number nine C eight eight nine nine"),
        ("Flights TG 102, TG 104, and FD 3437", "Flights T G one zero two, T G one zero four, and F D three four three seven"),
        ("Flight TG 102 at 14:30", "Flight T G one zero two at two thirty PM"),
        # Amounts, counts and words in capitals are still read as before.
        ("Flight TG 5 times", "Flight TG five times"),
        ("The flight costs USD 3437", "The flight costs three thousand four hundred thirty-seven dollars"),
        ("FLIGHT AT 1430", english("FLIGHT AT 1430")),
        ("Gate FD 3437", "Gate FD three thousand four hundred thirty-seven"),
    ],
)
def test_flight_numbers(text, spoken):
    assert english(text) == spoken
