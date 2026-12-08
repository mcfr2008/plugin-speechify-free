import io
import logging
import os
import time
from concurrent.futures import ThreadPoolExecutor

import httpx
import numpy as np
import pytest
import soundfile
from fastapi.testclient import TestClient

from speech_api import models
from speech_api.audio import MAX_PIECE, pieces
from speech_api.cache import AudioCache
from speech_api.providers import SAMPLE_RATE

from fakes import fake_engines, make_app, settings
from test_api import assert_problem, login

SPEECH = "/api/v1/speech"


class Service:
    def __init__(self, engines=None, **changes):
        engines = engines or fake_engines()
        self.makham, self.som, self.small, self.kokoro = engines
        self.app = make_app(settings(**changes), engines=engines)
        self.client = TestClient(self.app)
        self.app.state.speaker.load()

    def say(self, text="สวัสดี", **body):
        return self.client.post(SPEECH, json={"text": text} | body, headers=login())


def seconds(response) -> float:
    sound, rate = soundfile.read(io.BytesIO(response.content))
    assert rate == SAMPLE_RATE
    return len(sound) / rate


# ---------------------------------------------------------------- speaking


def test_defaults_answer_an_mp3_of_the_spoken_words():
    service = Service()
    response = service.say("เวลา 14:30 น.")
    assert (response.status_code, response.headers["content-type"]) == (200, "audio/mpeg")
    assert response.headers["speech-engine"] == "makham"
    assert response.headers["etag"].startswith('"')
    assert "speech-not-applied" not in response.headers
    assert service.makham.said == [("เวลา สิบสี่นาฬิกาสามสิบนาที", "newvoice_female", 1.0)]
    assert 0.4 < seconds(response) < 0.8


@pytest.mark.parametrize(
    "voice, engine, engine_voice",
    [
        ("th-male-1", "makham", "newvoice_male"),
        ("th-female-1", "makham", "newvoice_female"),
        ("th-female-2", "som", "thai_som"),
        ("th-female-3", "makham-small", "female"),
        ("en-male-1", "kokoro", "am_michael"),
        ("en-male-2", "kokoro", "am_fenrir"),
        ("en-female-1", "kokoro", "af_heart"),
        ("en-female-2", "kokoro", "af_bella"),
    ],
)
def test_each_voice_has_its_engine(voice, engine, engine_voice):
    headers = Service().say(overrides={"voice": voice}).headers
    assert (headers["speech-engine"], headers["speech-voice"]) == (engine, engine_voice)


def test_the_pause_is_between_sentences_only():
    service = Service()
    none = seconds(service.say("หนึ่ง\nสอง", overrides={"sentencePauseMs": 0}))
    long = seconds(service.say("หนึ่ง\nสอง", overrides={"sentencePauseMs": 2000}))
    assert long - none == pytest.approx(2, abs=0.1)


def test_volume_changes_the_sound():
    def peak(volume):
        response = Service().say(overrides={"volume": volume})
        return np.abs(soundfile.read(io.BytesIO(response.content))[0]).max()

    assert peak(50) == pytest.approx(peak(100) / 2, rel=0.1)


def test_what_is_not_in_the_sound_is_told():
    service = Service()
    formal = service.say(preset="formal-announcement", overrides={"pitch": 10})
    assert formal.headers["speech-not-applied"] == "pitch, chime, repeat"
    assert "thenLanguage" in service.say(preset="bilingual").headers["speech-not-applied"]


def test_formal_is_not_slowed_down_twice_and_a_changed_tone_brings_its_values():
    service = Service()
    service.say(preset="formal-announcement", cache=False)
    service.say(preset="formal-announcement", overrides={"tone": "formal"}, cache=False)
    service.say(overrides={"tone": "formal"})
    service.say(overrides={"tone": "formal", "rate": 1.2})
    assert [rate for _, _, rate in service.makham.said] == [0.9, 0.9, 0.9, 1.2]
    assert service.makham.said[2][0] == "สวัสดีค่ะ"


def test_text_with_nothing_to_say_is_an_error():
    assert_problem(Service().say("ๆ"), 400, "SPEECH_NOTHING_TO_SAY")


# ---------------------------------------------------------------- fallbacks: never silent


def test_the_next_engine_speaks_with_its_own_particle_and_the_log_has_no_text(caplog):
    service = Service()
    service.makham.fails_on = lambda number: True
    response = service.say("ประชุมลับ", preset="formal-announcement")
    assert (response.status_code, response.headers["speech-engine"]) == (200, "makham-small")
    # A woman's voice took over from a man's.
    assert service.small.said[0][0] == "ประชุมลับค่ะ"
    assert "makham failed" in caplog.text and "fallback makham-small" in caplog.text
    assert "ประชุมลับ" not in caplog.text


@pytest.mark.parametrize(
    "sound",
    [
        np.zeros(0, dtype=np.float32),
        np.zeros(1000, dtype=np.float32),
        np.full(1000, np.nan, dtype=np.float32),
        np.ones(SAMPLE_RATE * 58, dtype=np.float32),
    ],
    ids=["empty", "silent", "not a number", "58 seconds for one word"],
)
def test_bad_sound_counts_as_a_failure(sound):
    service = Service()
    service.makham.sound = sound
    assert service.say().headers["speech-engine"] == "som"


def test_an_engine_failing_in_the_middle_is_replaced_and_the_mix_is_not_kept(tmp_path):
    service = Service(cache_hours=1, cache_dir=tmp_path / "cache")
    service.makham.fails_on = lambda number: number == 2
    response = service.say("หนึ่ง\nสอง\nสาม", overrides={"sentencePauseMs": 0})
    assert [text for text, *_ in service.makham.said] == ["หนึ่ง"]
    assert [text for text, *_ in service.som.said] == ["สอง", "สาม"]
    assert seconds(response) == pytest.approx(1.5, abs=0.2)
    assert not list(tmp_path.rglob("*.mp3"))


def test_no_engine_left_is_503():
    service = Service()
    for engine in (service.makham, service.som, service.small):
        engine.fails_on = lambda number: True
    assert_problem(service.say(), 503, "SPEECH_UNAVAILABLE")


@pytest.mark.parametrize(
    "preset, language, voice", [(None, "en-US", "af_heart"), ("emergency", "en-GB", "am_michael")]
)
def test_asking_for_english_is_enough_and_keeps_the_gender(preset, language, voice):
    service = Service()
    response = service.say("Room 5", preset=preset, overrides={"language": language})
    assert (response.headers["speech-engine"], response.headers["speech-voice"]) == ("kokoro", voice)
    assert service.kokoro.said[0][0] == "Room five"


def test_formal_english_has_no_thai_particle():
    service = Service()
    service.say("The meeting starts now.", preset="formal-announcement", overrides={"language": "en-US"})
    assert service.kokoro.said == [("The meeting starts now.", "am_michael", 0.9)]


@pytest.mark.parametrize(
    "language", ["my-MM", "zh-CN", "ja-JP", "vi-VN"]
)
def test_an_unsupported_language_is_rejected_without_using_a_voice(language):
    service = Service()
    assert_problem(service.say("Hello", overrides={"language": language}), 400, "VALIDATION_FAILED")
    for engine in service.app.state.speaker.providers.values():
        assert not engine.said


def test_english_that_kokoro_cannot_read_is_never_read_by_a_thai_voice():
    service = Service()
    service.kokoro.fails_on = lambda number: True
    assert_problem(service.say("Hello", overrides={"language": "en-US"}), 503, "SPEECH_UNAVAILABLE")
    assert not service.makham.said + service.som.said + service.small.said


def test_missing_models_leave_the_small_voice_and_health_tells():
    engines = fake_engines()
    engines[0].loads = engines[1].loads = False
    service = Service(engines)
    assert service.say(overrides={"voice": "th-male-1"}).headers["speech-engine"] == "makham-small"
    ready = service.client.get("/health/ready")
    assert (ready.status_code, ready.json()["status"]) == (200, "Degraded")
    assert ready.json()["checks"] == {
        "makham": "Unhealthy",
        "som": "Unhealthy",
        "makham-small": "Healthy",
        "kokoro": "Healthy",
    }


def test_health_is_503_when_nothing_can_speak_but_normalize_still_works():
    engines = fake_engines()
    for engine in engines:
        engine.loads = False
    service = Service(engines)
    ready = service.client.get("/health/ready")
    assert (ready.status_code, ready.json()["status"]) == (503, "Unhealthy")
    assert service.client.post(f"{SPEECH}/normalize", json={"text": "5"}, headers=login()).status_code == 200


def test_a_voice_with_an_unknown_engine_stops_the_start(tmp_path):
    (tmp_path / "voices.json").write_text(
        '[{"name":"th-female-1","language":"th-TH","gender":"female","engines":[{"engine":"nobody","voice":"x"}]}]'
    )
    (tmp_path / "presets.json").write_text('[{"name":"read-aloud","voice":"th-female-1"}]')
    with pytest.raises(ValueError, match="nobody"):
        make_app(settings(config_dir=tmp_path))


# ---------------------------------------------------------------- the cache


def test_the_second_time_comes_from_the_cache(tmp_path):
    service = Service(cache_hours=1, cache_dir=tmp_path / "cache")
    first = service.say()
    service.app.state.speaker.clean()  # forgets what is in memory, so only the file is left
    second = service.say()
    assert (first.content, first.headers["etag"]) == (second.content, second.headers["etag"])
    assert len(service.makham.said) == 1
    [file] = (tmp_path / "cache").iterdir()
    assert file.stat().st_mode & 0o077 == 0 and file.parent.stat().st_mode & 0o077 == 0


def test_anything_that_changes_the_sound_changes_the_key():
    service = Service()
    changes = [{}, {"rate": 1.1}, {"volume": 50}, {"sentencePauseMs": 0}, {"voice": "th-male-1"}]
    tags = {service.say(overrides=change).headers["etag"] for change in changes}
    tags.add(service.say("ลาก่อน").headers["etag"])
    service.makham.version = "2"
    tags.add(service.say().headers["etag"])
    assert len(tags) == 7


def test_text_with_names_is_kept_nowhere(tmp_path):
    service = Service(cache_hours=1, cache_dir=tmp_path / "cache")
    for _ in range(2):
        assert service.say("คุณสมมติ", cache=False).headers["cache-control"] == "no-store"
    assert len(service.makham.said) == 2
    assert not service.app.state.speaker._recent and not list(tmp_path.rglob("*.*"))


def test_old_files_are_not_used_and_are_deleted(tmp_path):
    cache = AudioCache(tmp_path, hours=1, max_mb=1)
    cache.write("old", b"x")
    os.utime(tmp_path / "old.mp3", (time.time() - 3601,) * 2)
    assert cache.read("old") is None
    cache.purge()
    assert not list(tmp_path.iterdir())


def test_the_oldest_files_make_room(tmp_path):
    cache = AudioCache(tmp_path, hours=1, max_mb=1)
    for age, name in ((30, "a"), (20, "b"), (10, "c")):
        cache.write(name, b"x" * 500_000)
        os.utime(tmp_path / f"{name}.mp3", (time.time() - age,) * 2)
    cache.purge()
    assert sorted(p.name for p in tmp_path.iterdir()) == ["b.mp3", "c.mp3"]


def test_a_disk_problem_does_not_stop_the_speaking(tmp_path, caplog):
    (tmp_path / "cache").write_text("a file, not a folder")
    service = Service(cache_hours=1, cache_dir=tmp_path / "cache")
    with caplog.at_level(logging.WARNING):
        assert seconds(service.say()) > 0.4
    assert "could not be written" in caplog.text


def test_many_screens_asking_at_once_make_it_once():
    service = Service()
    service.makham.seconds = 0.1
    with ThreadPoolExecutor(8) as pool:
        answers = list(pool.map(lambda _: service.say("ประกาศเดียวกัน"), range(8)))
    assert {answer.status_code for answer in answers} == {200}
    assert len({answer.content for answer in answers}) == 1
    assert len(service.makham.said) == 1


# ---------------------------------------------------------------- pieces of text


def test_sentences_and_the_places_for_pauses():
    assert pieces("หนึ่ง. สอง!\n\nสาม") == [("หนึ่ง.", True), ("สอง!", True), ("สาม", True)]
    assert pieces(" \n ") == []


@pytest.mark.parametrize("text", ["ประชุมใหญ่ " * 100, "ประชุมใหญ่" * 100, "ก" * 1000, "word " * 200])
def test_long_text_is_cut_without_losing_anything(text):
    found = pieces(text)
    assert all(len(piece) <= MAX_PIECE for piece, _ in found)
    assert "".join(piece for piece, _ in found).replace(" ", "") == text.replace(" ", "")
    assert [ends for _, ends in found] == [False] * (len(found) - 1) + [True]


# ---------------------------------------------------------------- downloading the models


def test_only_thai_and_english_model_engines_are_downloaded():
    assert set(models.MODELS) == {"makham", "som", "kokoro"}


def one_model(monkeypatch, sha256):
    monkeypatch.setattr(models, "MODELS", {"makham": (models.ModelFile("https://models.test/a.onnx", sha256),)})
    return httpx.Client(transport=httpx.MockTransport(lambda _: httpx.Response(200, content=b"model")))


def test_the_right_file_is_kept_and_a_changed_one_is_refused(tmp_path, monkeypatch):
    client = one_model(monkeypatch, "9372c470eeadd5ecd9c3c74c2b3cb633f8e2f2fad799250a0f70d652b6b825e4")
    with pytest.raises(models.ModelError, match="missing"):
        models.checked_folder(tmp_path, "makham")
    models.download(tmp_path, client)
    assert (models.checked_folder(tmp_path, "makham") / "a.onnx").read_bytes() == b"model"
    (tmp_path / "makham" / "a.onnx").write_bytes(b"changed")
    with pytest.raises(models.ModelError, match="not the expected"):
        models.checked_folder(tmp_path, "makham")


def test_a_wrong_download_is_not_kept(tmp_path, monkeypatch):
    with pytest.raises(models.ModelError):
        models.download(tmp_path, one_model(monkeypatch, "0" * 64))
    assert not list((tmp_path / "makham").iterdir())


# ---------------------------------------------------------------- what can't be read


def test_a_word_that_cannot_be_read_is_named_and_nothing_is_said(caplog):
    caplog.set_level(logging.DEBUG)
    service = Service()
    for engine in (service.makham, service.som, service.small):
        engine.cannot_read = set("王先生")
    response = service.say("สวัสดี\nยินดีต้อนรับ王先生", cache=False)  # not even the first line
    assert_problem(response, 400, "SPEECH_UNREADABLE")
    assert response.json()["args"] == {"words": ["王先生"], "language": "th-TH"}
    assert not service.makham.said + service.som.said + service.small.said
    assert "王" not in caplog.text


def test_another_engine_reads_what_the_first_cannot():
    service = Service()
    service.makham.cannot_read = {"王"}
    assert service.say("王").headers["speech-engine"] != "makham"


def test_long_thai_without_spaces_is_cut_before_a_clause():
    text = (
        "กรุณาเก็บของให้เรียบร้อยก่อนออกจากอาคารและปิดไฟทุกครั้งเพื่อความปลอดภัยของทุกคนหากพบสิ่งผิดปกติ"
        "ให้แจ้งเจ้าหน้าที่รักษาความปลอดภัยทันทีห้ามเข้าไปในพื้นที่ก่อสร้างโดยไม่ได้รับอนุญาต"
    )
    found = [piece for piece, _ in pieces(text)]
    assert "".join(found) == text and found[1].startswith("ห้ามเข้าไปในพื้นที่")
