"""The real engines. Those whose models are not downloaded are skipped (`python -m speech_api.models`)."""

import numpy as np
import pytest

from speech_api.audio import MAX_PIECE, pieces
from speech_api.models import MODELS
from speech_api.normalizer import normalize
from speech_api.providers import ENGINES, SAMPLE_RATE, unreadable_parts
from speech_api.settings import PathSettings
from speech_api.speaker import _check

MODELS_DIR = PathSettings(_env_file=None).models_dir


ALL = {engine.name: engine for engine in ENGINES}


@pytest.fixture(scope="module", params=ALL)
def engine(request):
    """Every engine, or only those of @only."""
    engine = ALL[request.param](MODELS_DIR)
    if engine.name in MODELS and not (MODELS_DIR / engine.name).is_dir():
        pytest.skip("the models are not downloaded")
    engine.load()
    return engine


def only(*names):
    return pytest.mark.parametrize("engine", names, indirect=True, scope="module")


# For each language: its code, an announcement, a greeting, and two very short texts.
TEXTS = {
    "th": ("th-TH", "ประชุมวันที่ 1 ธ.ค. 2569 เวลา 14:30 น. โทร 081-234-5678", "สวัสดีทุกคน", ("ครับ", "เอ")),
    "en": (
        "en-US",
        "The meeting in Chiang Mai is on 1 Dec 2026 at 14:30. Call 081-234-5678",
        "Good morning, everyone.",
        ("Yes.", "A"),
    ),
}


def test_every_voice_speaks_and_the_rate_changes_its_length(engine):
    language, announcement, _, _ = TEXTS[engine.language]
    text = normalize(announcement, language=language)
    for voice in engine.voices:
        normal, slow = (engine.synthesize(text, voice, rate) for rate in (1.0, 0.7))
        _check(normal, text, 1.0)
        assert normal.dtype == np.float32
        assert len(slow) > len(normal) * 1.15
        assert 3 < len(normal) / SAMPLE_RATE < 25


@only(*(name for name, engine in ALL.items() if len(engine.voices) > 1))
def test_the_voices_of_an_engine_differ(engine):
    _, _, text, _ = TEXTS[engine.language]
    sounds = [engine.synthesize(text, voice, 1.0) for voice in engine.voices]
    for number, first in enumerate(sounds):
        for second in sounds[number + 1 :]:
            assert len(first) != len(second) or not np.allclose(first, second)


LONG = {
    "digits": "9" * 150,
    "letters": "WXW" * 30 + "1",
    "English": "international communication department " * 8,
}
LONG_THAI = {
    "long words": "กรุงเทพมหานครอมรรัตนโกสินทร์มหินทรายุธยา" * 8,
    "phrases": "ขอเชิญพนักงานทุกคนเข้าร่วมประชุม " * 10,
}


@pytest.mark.parametrize("text", LONG.values(), ids=LONG)
def test_long_text_fits_the_model(engine, text):
    check_long_text(engine, text)


@only(*(name for name, engine in ALL.items() if engine.language == "th"))
@pytest.mark.parametrize("text", LONG_THAI.values(), ids=LONG_THAI)
def test_long_thai_text_fits_the_model(engine, text):
    check_long_text(engine, text)


def check_long_text(engine, text):
    language = TEXTS[engine.language][0]
    found = [piece for piece, _ in pieces(normalize(text, language=language))]
    assert max(map(len, found)) > MAX_PIECE * 0.6
    for piece in found[:3]:
        if engine.name.startswith("kokoro"):  # cuts what is too long itself
            parts = engine._in_parts(piece)
            assert all(0 < len(part) <= engine.MAX_PHONEMES for part in parts)
        else:
            assert 0 < len(engine._model._text_to_phonemes(piece)) <= engine._model.MAX_PHONEMES
    voice = next(iter(engine.voices))
    _check(engine.synthesize(found[0], voice, 1.0), found[0], 1.0)


def test_short_text_speaks(engine):
    for text in TEXTS[engine.language][3]:
        _check(engine.synthesize(text, next(iter(engine.voices)), 1.0), text, 1.0)


@only("kokoro")
@pytest.mark.parametrize(
    "text, letter",
    [
        ("Leave building A now.", True),
        ("Go to room A four.", True),
        ("T H one A zero", True),
        ("A four is closed.", True),
        ("A B C", True),
        ("A", True),
        ("A fire has started.", False),
        ("Please wait. A staff member will help you.", False),
        ("A four-hour delay", False),
    ],
)
def test_the_letter_a_is_not_the_article(engine, text, letter):
    words = engine._text_to_phonemes(text).replace(",", "").split()
    assert ("ˈA" in words, "ɐ" in words) == (letter, not letter)


@only("kokoro")
def test_kokoro_never_leaves_a_word_out(engine):
    # Phuket is in misaki's dictionary; the other names are not, and must still have their sound.
    for text, sound in (
        ("Welcome to Phuket", "pˌukˈɛt"),
        ("Khun Somchai", "sOmʧˈI"),
        ("Welcome to Chiang Mai.", "mˈI"),
    ):
        assert sound in engine._text_to_phonemes(text)
    for text in ("Welcome สมชาย", "Car one กข", "Hello 东京"):
        with pytest.raises(ValueError):
            engine._text_to_phonemes(text)


@pytest.mark.parametrize(
    "engine, text, words",
    [
        ("makham", "ยินดีต้อนรับ王先生สู่บริษัท", ["王先生"]),
        ("makham", "คุณ Nguyễn และ 김민수", ["Nguyễn", "김민수"]),
        ("som", "ยินดีต้อนรับ 田中さん", ["田中さん"]),
        ("makham-small", "မင်္ဂလာပါ ทุกคน", ["မင်္ဂလာပါ"]),
        ("makham", "มี meeting เรื่อง Wi-Fi ★ 🎉 (ด่วน) ๆ", []),
        ("kokoro", "Welcome สมชาย", ["สมชาย"]),
    ],
    indirect=["engine"],
)
def test_the_words_that_cannot_be_read_are_named(engine, text, words):
    assert unreadable_parts(text, engine.readable) == words
    if words:
        with pytest.raises(ValueError):
            engine.synthesize(text, next(iter(engine.voices)), 1.0)


@only("makham", "makham-small")
def test_the_thai_dictionary_can_be_read(engine):
    from pythainlp.corpus import thai_words

    assert [word for word in thai_words() if not engine.readable(normalize(word))] == []


@only("makham", "som")
def test_kha_has_the_tone_the_user_chose(engine):
    assert engine._model._text_to_phonemes("ขอบคุณค่ะ").endswith("kʰaʔ↓")
    assert engine._model._text_to_phonemes("นะคะ").endswith("kʰaʔ↑")
