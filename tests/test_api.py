import json
import time

import httpx
import jwt
import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from speech_api import __version__
from speech_api.normalizer import normalize
from speech_api.settings import Settings

from fakes import KEY, make_app, settings

NORMALIZE = "/api/v1/speech/normalize"


def login(key: str = KEY, algorithm: str = "HS256", **changes) -> dict[str, str]:
    claims = {"sub": "sim.l1", "iss": "MyFirstApi", "aud": "MyFirstApiClient", "exp": time.time() + 600, "stamp": "s1"}
    claims = {name: value for name, value in (claims | changes).items() if value is not None}
    return {"Authorization": "Bearer " + jwt.encode(claims, key, algorithm)}


@pytest.fixture
def client():
    with TestClient(make_app(settings(docs=True))) as client:
        yield client


def speak(client, headers=None, **body):
    return client.post(NORMALIZE, json={"text": "ประชุม 14:30 น."} | body, headers=headers or login())


def assert_problem(response, status: int, code: str) -> dict:
    assert (response.status_code, response.json()["code"]) == (status, code)
    assert response.headers["content-type"] == "application/problem+json"
    return response.json()


# ---------------------------------------------------------------- health and the OpenAPI document


def test_health_is_open_and_tells_the_version(client):
    assert client.get("/health/live").json() == {"status": "Healthy", "version": __version__, "checks": {}}
    engines = dict.fromkeys(["makham", "som", "makham-small", "kokoro"], "Healthy")
    assert client.get("/health/ready").json() == {"status": "Healthy", "version": __version__, "checks": engines}


def test_every_endpoint_in_the_document_needs_a_login_and_answers_problem_details(client):
    document = client.get("/openapi.json").json()
    operations = [(path, method, op) for path, item in document["paths"].items() for method, op in item.items()]
    assert len(operations) == 4
    for path, method, operation in operations:
        assert_problem(client.request(method, path, json={"text": "x"}), 401, "UNAUTHORIZED")
        assert operation["security"]
        assert "default" in operation["responses"] and "422" not in operation["responses"]


def test_the_document_is_closed_unless_switched_on():
    with TestClient(make_app(settings())) as client:
        assert_problem(client.get("/openapi.json"), 404, "NOT_FOUND")
        assert client.get("/docs").status_code == 404


# ---------------------------------------------------------------- the login


@pytest.mark.parametrize(
    "headers",
    [
        login(key="another-key-that-is-long-enough-0123456789"),
        login(algorithm="HS512", key=KEY * 2),
        login(iss="someone-else"),
        login(aud="someone-else"),
        login(exp=time.time() - 301),
        login(exp=None),
        {"Authorization": "Bearer not-a-token"},
        {"Authorization": "Basic abc"},
    ],
)
def test_a_wrong_token_is_refused(client, headers):
    response = speak(client, headers)
    assert_problem(response, 401, "UNAUTHORIZED")
    assert response.headers["www-authenticate"] == "Bearer"


def test_an_unsigned_token_is_refused(client):
    token = jwt.encode({"sub": "x", "iss": "MyFirstApi", "aud": "MyFirstApiClient", "exp": time.time() + 60}, None, "none")
    assert_problem(speak(client, {"Authorization": f"Bearer {token}"}), 401, "UNAUTHORIZED")


def test_the_tv_reaches_only_speech_and_normalize(client):
    tv = login(scope="tv-display")
    assert speak(client, tv).status_code == 200
    assert client.post("/api/v1/speech", json={"text": "สวัสดี"}, headers=tv).status_code == 200
    assert_problem(client.get("/api/v1/speech/presets", headers=tv), 403, "TV_DISPLAY_ONLY")


def test_other_limited_logins_are_refused(client):
    assert_problem(speak(client, login(scope="room-display")), 403, "ROOM_DISPLAY_ONLY")
    assert_problem(speak(client, login(scope="password-change")), 403, "PASSWORD_CHANGE_REQUIRED")
    assert_problem(speak(client, login(scope=["tv-display", "password-change"])), 403, "PASSWORD_CHANGE_REQUIRED")


def with_core_users(answer):
    asked = []

    def handle(request: httpx.Request) -> httpx.Response:
        asked.append(request)
        if isinstance(answer, Exception):
            raise answer
        return httpx.Response(answer)

    app = make_app(settings(core_users_base_url="http://core-users"), httpx.MockTransport(handle))
    return TestClient(app), asked


@pytest.mark.parametrize("status", [401, 403])
def test_a_closed_session_is_refused_and_the_answer_is_remembered(status):
    client, asked = with_core_users(status)
    headers = login()
    for _ in range(2):
        assert_problem(speak(client, headers), 401, "SESSION_REVOKED")
    assert len(asked) == 1
    assert asked[0].url == "http://core-users/api/v1/Users/me/session"
    assert asked[0].headers["authorization"] == headers["Authorization"]
    # Another login of the same account (a new stamp) is asked about on its own.
    speak(client, login(stamp="s2"))
    assert len(asked) == 2


@pytest.mark.parametrize("answer", [204, 500, httpx.ConnectError("down"), httpx.ReadTimeout("slow")])
def test_an_open_session_or_core_users_down_lets_the_request_through(answer):
    client, asked = with_core_users(answer)
    assert speak(client).status_code == 200
    assert len(asked) == 1


# ---------------------------------------------------------------- normalize, presets and voices


def test_normalize_with_defaults(client):
    assert speak(client).json() == {"spoken": "ประชุม สิบสี่นาฬิกาสามสิบนาที"}


def test_the_particle_follows_the_voice(client):
    formal = {"text": "ประชุมเริ่มแล้ว", "preset": "formal-announcement"}
    assert speak(client, **formal).json()["spoken"] == "ประชุมเริ่มแล้วครับ"
    assert speak(client, **formal, overrides={"voice": "th-female-1"}).json()["spoken"] == "ประชุมเริ่มแล้วค่ะ"


def test_the_language_of_the_call_wins(client):
    english = speak(client, text="Room 5", language="en-US", overrides={"language": "th-TH"})
    assert english.json()["spoken"] == "Room five"


@pytest.mark.parametrize(
    "body, field",
    [
        ({"language": "zh-CN"}, "language"),
        ({"language": "ja-JP"}, "language"),
        ({"language": "vi-VN"}, "language"),
        ({"overrides": {"language": "zh-TW"}}, "overrides.language"),
    ],
)
def test_only_thai_and_english_language_tags_are_accepted(client, body, field):
    assert field in assert_problem(speak(client, **body), 400, "VALIDATION_FAILED")["errors"]


def test_the_normalizer_rejects_unsupported_language_tags():
    with pytest.raises(ValueError, match="Thai or English"):
        normalize("2", language="zh-CN")


def test_the_language_follows_the_voice_unless_the_call_gives_one(client):
    english = {"voice": "en-female-1"}
    assert speak(client, text="Room 5", overrides=english).json()["spoken"] == "Room five"
    assert speak(client, text="ห้อง 5", overrides=english | {"language": "th-TH"}).json()["spoken"] == "ห้อง ห้า"


def test_presets_and_voices_are_camel_case(client):
    presets = {p["name"]: p for p in client.get("/api/v1/speech/presets", headers=login()).json()}
    assert set(presets) == {"emergency", "formal-announcement", "reminder", "friendly", "read-aloud", "bilingual"}
    emergency = presets["emergency"]
    assert (emergency["chime"], emergency["repeat"], emergency["queue"]) == ("alarm", 3, "emergency")
    assert presets["formal-announcement"]["sentencePauseMs"] == 600
    voices = {v["name"]: v["gender"] for v in client.get("/api/v1/speech/voices", headers=login()).json()}
    assert voices["th-male-1"] == "male" and voices["th-female-1"] == "female"


def test_only_thai_and_english_voices_are_advertised(client):
    voices = client.get("/api/v1/speech/voices", headers=login()).json()
    assert len(voices) == 8
    assert {voice["language"] for voice in voices} == {"th-TH", "en-US"}


def test_unknown_names_are_errors(client):
    assert assert_problem(speak(client, preset="x"), 400, "SPEECH_PRESET_UNKNOWN")["args"] == {"preset": "x"}
    assert_problem(speak(client, overrides={"voice": "x"}), 400, "SPEECH_VOICE_UNKNOWN")


@pytest.mark.parametrize(
    "body, field",
    [
        ({"text": "  "}, "text"),
        ({"text": "ก" * 5001}, "text"),
        ({"overrides": {"rate": 2.1}}, "overrides.rate"),
        ({"overrides": {"pitch": -51}}, "overrides.pitch"),
        ({"overrides": {"sentencePauseMs": 2001}}, "overrides.sentencePauseMs"),
        ({"overrides": {"tone": "angry"}}, "overrides.tone"),
        # A misspelt setting is told, not dropped.
        ({"overrides": {"speed": 1}}, "overrides.speed"),
        ({"language": "thai"}, "language"),
    ],
)
def test_a_value_out_of_range_names_the_field(client, body, field):
    assert list(assert_problem(speak(client, **body), 400, "VALIDATION_FAILED")["errors"]) == [field]


def test_an_error_never_repeats_the_text(client):
    assert "สมชาย" not in speak(client, text="สมชาย" * 1001).text


def test_an_unexpected_error_hides_its_details(monkeypatch, caplog):
    def fail(*_, **__):
        raise RuntimeError("ข้อความลับ")

    app = make_app(settings())
    monkeypatch.setattr("speech_api.speech.normalize", fail)
    response = speak(TestClient(app, raise_server_exceptions=False))
    problem = assert_problem(response, 500, "INTERNAL_ERROR")
    assert "ข้อความลับ" not in response.text
    assert problem["traceId"] in caplog.text


# ---------------------------------------------------------------- configuration


def test_it_does_not_start_without_a_real_key(monkeypatch):
    monkeypatch.delenv("Jwt__Key", raising=False)
    with pytest.raises(ValidationError):
        Settings(_env_file=None)
    with pytest.raises(ValidationError) as error:
        settings(jwt_key="too-short")
    assert "too-short" not in str(error.value)


def test_settings_have_the_ecosystems_names(monkeypatch):
    monkeypatch.setenv("Jwt__Key", KEY)
    monkeypatch.setenv("CoreUsers__BaseUrl", "http://localhost:5003")
    monkeypatch.setenv("Cors__AllowedOrigins", '["http://localhost:5132"]')
    monkeypatch.delenv("Speech__Port", raising=False)
    read = Settings(_env_file=None)
    assert (read.jwt_key, read.core_users_base_url, read.port) == (KEY, "http://localhost:5003", 10211)
    assert read.cors_origins == ["http://localhost:5132"]


def test_only_listed_webs_may_call_from_the_browser():
    with TestClient(make_app(settings(cors_origins=["http://localhost:5132"]))) as client:
        ask = {"Access-Control-Request-Method": "POST", "Access-Control-Request-Headers": "authorization"}
        listed = client.options(NORMALIZE, headers=ask | {"Origin": "http://localhost:5132"})
        assert listed.headers["access-control-allow-origin"] == "http://localhost:5132"
        other = client.options(NORMALIZE, headers=ask | {"Origin": "http://localhost:9999"})
        assert "access-control-allow-origin" not in other.headers


def test_a_folder_may_replace_one_file_and_keeps_the_rest(tmp_path):
    (tmp_path / "lexicon.json").write_text(json.dumps({"Too-Dee": "ทูดี"}), encoding="utf-8")
    with TestClient(make_app(settings(config_dir=tmp_path))) as client:
        assert speak(client, text="เปิด Too-Dee").json()["spoken"] == "เปิด ทูดี"
        assert len(client.get("/api/v1/speech/presets", headers=login()).json()) == 6


@pytest.mark.parametrize(
    "presets",
    [
        [{"name": "read-aloud", "voice": "nobody"}],
        [{"name": "other", "voice": "th-male-1"}],
        [{"name": "read-aloud", "voice": "th-male-1"}] * 2,
        [{"name": "read-aloud", "voice": "th-male-1", "rate": 9}],
    ],
)
def test_a_wrong_configuration_stops_the_start(tmp_path, presets):
    (tmp_path / "presets.json").write_text(json.dumps(presets), encoding="utf-8")
    with pytest.raises(ValueError):
        make_app(settings(config_dir=tmp_path))


def test_a_missing_configuration_folder_stops_the_start(tmp_path):
    with pytest.raises(ValueError):
        make_app(settings(config_dir=tmp_path / "missing"))
