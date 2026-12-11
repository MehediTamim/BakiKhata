"""The one-screen page: served with a CSP, labelled, and never writing markup from script."""

import re
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from bakikhata.interface.web.pages import WEB_DIR, install_page

IDS = [
    "health",
    "conversation",
    "typing",
    "composer",
    "message",
    "send",
    "record",
    "record-label",
    "voice-note",
    "wave",
    "timer",
    "recorder",
    "live",
    "work-timer",
    "fail-text",
    "fail-retry",
    "fail-dismiss",
    "f-search",
    "screen-chat",
    "screen-khata",
    "screen-obs",
    "customer-search",
    "customer-list",
    "total-owed",
    "ledger",
    "health-tiles",
    "stat-tiles",
    "turns",
    "trace",
    "guards-list",
]
STATIC = WEB_DIR / "static"
MODULES = sorted(STATIC.glob("*.js")) + sorted((STATIC / "js").glob("*.js"))


@pytest.fixture
def client() -> TestClient:
    app = FastAPI()
    install_page(app)
    return TestClient(app)


@pytest.fixture
def script() -> str:
    return "\n".join(path.read_text(encoding="utf-8") for path in MODULES)


def test_page_is_served_with_csp(client: TestClient) -> None:
    response = client.get("/")
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/html")
    assert response.headers["content-security-policy"] == "default-src 'self'"
    assert 'lang="bn"' in response.text
    for element_id in IDS:
        assert f'id="{element_id}"' in response.text, element_id


def test_message_input_has_a_label_and_the_text_limit(client: TestClient) -> None:
    body = client.get("/").text
    assert '<label for="message"' in body
    assert 'maxlength="300"' in body


@pytest.mark.parametrize(
    "path",
    [
        "/static/app.js",
        "/static/style.css",
        "/static/chat.css",
        "/static/khata.css",
        "/static/obs.css",
        "/static/js/chat.js",
        "/static/js/voice.js",
        "/static/js/obs.js",
    ],
)
def test_static_files_are_served(client: TestClient, path: str) -> None:
    assert client.get(path).status_code == 200


@pytest.mark.parametrize(
    "needle",
    [
        "/api/messages",
        "/api/voice",
        "/api/khata",
        "/api/customers",
        "/api/health",
        "/api/voice/partial",
        "/api/traces",
        "localStorage",
        "turn",
        "textContent",
    ],
)
def test_script_uses_the_api_contract(script: str, needle: str) -> None:
    assert needle in script


@pytest.mark.parametrize(
    "banned", ["innerHTML", "outerHTML", "insertAdjacentHTML", "document.write", "eval("]
)
def test_script_never_writes_markup(script: str, banned: str) -> None:
    assert banned not in script


def test_recording_stops_before_the_cap(script: str) -> None:
    assert "9500" in script


def test_page_has_no_external_assets(client: TestClient) -> None:
    css = "".join(p.read_text(encoding="utf-8") for p in STATIC.glob("*.css"))
    assert "http" not in client.get("/").text.replace("http-equiv", "")
    assert "http" not in css
    assert 'import("http' not in "".join(p.read_text(encoding="utf-8") for p in MODULES)
    assert isinstance(WEB_DIR, Path)


def test_page_has_no_inline_script_style_or_handlers(client: TestClient) -> None:
    body = client.get("/").text
    assert not re.search(r"<script(?![^>]*\bsrc=)[^>]*>", body)
    assert "<style" not in body
    assert len(re.findall(r"<script[^>]*></script>", body)) == body.count("<script")
    assert not re.search(r"\son\w+\s*=", body)
    assert "style=" not in body


@pytest.mark.parametrize(
    "needle",
    ["একটা সমস্যা হয়েছে; খাতা দেখে নিন", "err.noconn", "starting", "getTracks", "MAX_MS"],
)
def test_script_keeps_the_shopkeeper_unstuck(script: str, needle: str) -> None:
    assert needle in script


def test_script_modules_stay_small() -> None:
    for path in MODULES:
        assert len(path.read_text(encoding="utf-8").splitlines()) <= 200, path.name


def test_the_khata_screen_has_no_edit_or_delete_control(script: str) -> None:
    page = (WEB_DIR / "templates" / "index.html").read_text(encoding="utf-8")
    assert not re.search(r"(মুছ|এডিট|সম্পাদনা|\bdelete|\bedit)", page, re.IGNORECASE)


def test_chat_keeps_enter_to_send_and_shift_enter_for_newline(script: str) -> None:
    assert "event.shiftKey" in script
    assert "<textarea" in (WEB_DIR / "templates" / "index.html").read_text(encoding="utf-8")


def test_final_turn_waits_for_the_partial_and_retries_once_on_busy(script: str) -> None:
    assert "await done.inflight" in script
    assert 'error === "busy"' in script


def _keys(block: str) -> set[str]:
    return set(re.findall(r'"([\w.]+)":', block))


def test_the_page_stays_light() -> None:
    css = "".join(p.read_text(encoding="utf-8") for p in STATIC.glob("*.css"))
    assert "prefers-color-scheme" not in css
    assert 'content="light"' in (WEB_DIR / "templates" / "index.html").read_text(encoding="utf-8")


def test_i18n_dictionaries_match_and_cover_the_page(script: str) -> None:
    source = (STATIC / "js" / "i18n.js").read_text(encoding="utf-8")
    bn_block = source.split("const bnDict = {")[1].split("const enDict")[0]
    en_block = source.split("const enDict = {")[1].split("const DICT")[0]
    assert _keys(bn_block) == _keys(en_block)
    page = (WEB_DIR / "templates" / "index.html").read_text(encoding="utf-8")
    used = set(re.findall(r'data-i18n(?:-[\w-]+)?="([\w.]+)"', page))
    assert used <= _keys(bn_block)
    assert "localStorage" in source


def test_the_mic_button_is_always_rendered(client: TestClient) -> None:
    body = client.get("/").text
    button = re.search(r'<button id="record"[^>]*>', body)
    assert button is not None
    assert "hidden" not in button.group(0)
    assert 'id="record-label"' in body


def test_there_is_no_auto_send_option(client: TestClient, script: str) -> None:
    assert "autosend" not in client.get("/").text + script
