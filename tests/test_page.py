"""The page at /page/ and the trial mode. How the page itself works is checked in a browser."""

import re
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

import speech_api
from speech_api import __version__
from speech_api.catalog import Catalog
from speech_api.trial import create_trial_app, trial_settings

from fakes import KEY, fake_engines, make_app, settings

WEB = Path(speech_api.__file__).parent / "web"


def page(**changes) -> TestClient:
    return TestClient(make_app(settings(**changes)))


def test_the_address_alone_opens_the_page():
    response = page().get("/")
    assert response.url.path == "/page/" and "ลองเสียงประกาศ" in response.text


def test_the_page_runs_only_its_own_files_and_reaches_only_the_login():
    headers = page(auth_base_url="https://users.example:7003/").get("/page/").headers
    policy = headers["content-security-policy"]
    assert "default-src 'none'" in policy and "script-src 'self';" in policy and "frame-ancestors 'none'" in policy
    assert "connect-src 'self' https://users.example:7003;" in policy
    assert "unsafe" not in policy
    assert headers["x-content-type-options"] == "nosniff"


def test_nothing_in_the_page_breaks_its_own_policy_or_comes_from_elsewhere():
    for page_file in WEB.glob("*.html"):
        html = page_file.read_text("utf-8")
        assert not re.search(r"<script(?![^>]*\ssrc=)|\son\w+=|\sstyle=|<style", html), page_file.name
    for file in [*WEB.glob("*.html"), *WEB.glob("*.css"), *WEB.glob("*.js")]:
        addresses = set(re.findall(r"https?://[^\s\"')]+", file.read_text("utf-8")))
        assert addresses <= {"http://www.w3.org/2000/svg"}, file.name


def test_every_file_and_icon_the_page_names_is_there():
    client, html = page(), (WEB / "index.html").read_text("utf-8")
    for name in re.findall(r'(?:src|href)="([^"#]+)"', html):
        assert client.get(f"/page/{name}").status_code == 200, name
    for name in re.findall(r"url\(\./([^)]+)\)", (WEB / "lib/sarabun/sarabun.css").read_text()):
        assert (WEB / "lib/sarabun" / name).is_file(), name
    used = set(re.findall(r"#i-([\w-]+)", html + (WEB / "page.js").read_text("utf-8")))
    assert used <= set(re.findall(r'<symbol id="i-([\w-]+)"', html))


@pytest.mark.parametrize("name", ["index.html page.js"])
def test_every_element_the_script_uses_is_in_the_page(name):
    html, script = ((WEB / file).read_text("utf-8") for file in name.split())
    used = set(re.findall(r"\$\('([\w-]+)'\)|show\('([\w-]+)'", script))
    ids = set(re.findall(r'\sid="([\w-]+)"', html))
    assert {a or b for a, b in used} <= ids


def test_the_page_has_thai_words_for_every_language_and_preset():
    labels, catalog = (WEB / "labels.js").read_text("utf-8"), Catalog(settings())
    for language in {voice.language for voice in catalog.voices.values()}:
        assert f"'{language}': {{ name:" in labels
    for preset in catalog.presets.values():
        assert preset.then_language or re.search(rf"^  '?{preset.name}'?: \{{ name:", labels, re.MULTILINE), preset.name


@pytest.mark.parametrize("path", ["/page/../settings.py", "/page/%2e%2e/settings.py", "/page/..%2fsettings.py"])
def test_only_the_pages_folder_is_open(path):
    assert page().get(path).status_code == 404


def test_the_settings_of_the_page_have_no_key_and_no_token():
    response = page(core_users_base_url="http://localhost:5003").get("/page/settings.json")
    assert response.json() == {"version": __version__, "loginUrl": "http://localhost:5003", "trialToken": None}
    assert response.headers["cache-control"] == "no-store"
    assert KEY not in response.text


@pytest.mark.parametrize("address", ["users.example", "javascript:alert(1)", "https://a.example; script-src *"])
def test_a_login_address_that_could_change_the_policy_stops_the_start(address):
    with pytest.raises(ValueError, match="Auth__BaseUrl"):
        make_app(settings(auth_base_url=address))


# ---------------------------------------------------------------- the trial mode


def trial(base_url="http://127.0.0.1:10211") -> TestClient:
    return TestClient(create_trial_app(trial_settings(), fake_engines()), base_url=base_url)


def test_the_trial_gives_a_token_that_works_only_in_that_run():
    first, second = trial(), trial()
    token = first.get("/page/settings.json").json()["trialToken"]
    headers = {"Authorization": f"Bearer {token}"}
    assert first.get("/api/v1/speech/voices", headers=headers).status_code == 200
    assert second.get("/api/v1/speech/voices", headers=headers).status_code == 401
    assert first.get("/api/v1/speech/voices").status_code == 401


def test_the_trial_never_uses_the_real_settings(monkeypatch):
    for name, value in {
        "Jwt__Key": KEY,
        "Speech__Host": "0.0.0.0",
        "CoreUsers__BaseUrl": "http://users.example",
        "Auth__BaseUrl": "http://users.example",
        "Cors__AllowedOrigins": '["http://web.example"]',
        "Speech__CacheHours": "24",
    }.items():
        monkeypatch.setenv(name, value)
    made = trial_settings()
    assert made.jwt_key not in (KEY, trial_settings().jwt_key) and len(made.jwt_key) >= 32
    assert (made.host, made.core_users_base_url, made.auth_base_url) == ("127.0.0.1", "", "")
    assert (made.cors_origins, made.cache_hours) == ([], 0)


@pytest.mark.parametrize("name", ["evil.example", "192.168.1.5:10211", "127.0.0.1.evil.example"])
def test_the_trial_refuses_every_other_name(name):
    response = trial(f"http://{name}").get("/page/settings.json")
    assert response.status_code == 400 and "trialToken" not in response.text
    assert trial("http://localhost:10211").get("/page/settings.json").status_code == 200


def test_the_browsers_voice_is_only_one_on_the_device():
    """The others send the text over the internet. Tried in Chrome too, with a voice of each kind."""
    script = (WEB / "page.js").read_text("utf-8")
    assert script.count("getVoices()\n  .find((voice) => voice.localService && ") == 1
    assert script.count(".find((voice) => voice.l") == 1


def test_the_page_never_requests_microphone_access():
    assert "microphone=()" in page().get("/page/").headers["permissions-policy"]
    trial = TestClient(create_trial_app(trial_settings(), fake_engines()), base_url="http://127.0.0.1")
    assert "microphone=()" in trial.get("/page/").headers["permissions-policy"]
    assert trial.get("/page/record.html").status_code == 404
