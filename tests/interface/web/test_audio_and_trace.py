"""Audio processing lives in the bar, not the chat; trace headers read the message."""

from bakikhata.interface.web.pages import WEB_DIR

STATIC = WEB_DIR / "static"
MODULES = sorted(STATIC.glob("*.js")) + sorted((STATIC / "js").glob("*.js"))


def test_audio_processing_is_a_bar_state_not_a_chat_turn() -> None:
    chat = (STATIC / "js" / "chat.js").read_text(encoding="utf-8")
    voice = (STATIC / "js" / "chat_voice.js").read_text(encoding="utf-8")
    assert "setTyping" not in voice
    assert "addMessage" not in voice
    assert "showTranscribing" in voice
    assert chat.count("setTyping(") == 1  # only the text turn
    page = (WEB_DIR / "templates" / "index.html").read_text(encoding="utf-8")
    assert 'data-state="idle"' in page


def test_trace_headers_read_the_server_text_then_the_browser_map() -> None:
    source = (STATIC / "js" / "turn_text.js").read_text(encoding="utf-8")
    assert "record.text" in source
    assert "sent.get(String(record.turn))" in source
    trace = (STATIC / "js" / "obs_trace.js").read_text(encoding="utf-8")
    assert "BAKIKHATA_TRACE_TEXT=on" in (STATIC / "js" / "i18n.js").read_text(encoding="utf-8")
    assert "messageOf" in trace


def test_no_em_dash_in_the_ui_text() -> None:
    texts = [(WEB_DIR / "templates" / "index.html").read_text(encoding="utf-8")]
    texts += [p.read_text(encoding="utf-8") for p in MODULES]
    assert not any("\u2014" in text for text in texts)


def test_send_is_locked_while_recording_and_until_the_text_is_ready() -> None:
    bar = (STATIC / "js" / "audio_bar.js").read_text(encoding="utf-8")
    recording = bar.split("export function showRecording", 1)[1].split("\n}", 1)[0]
    assert '$("send").disabled = true' in recording
    assert '$("message").readOnly = true' in recording


def test_yes_no_buttons_are_locked_while_the_mic_is_busy() -> None:
    bar = (STATIC / "js" / "audio_bar.js").read_text(encoding="utf-8")
    assert "lockChoices" in bar.split("export function showRecording", 1)[1].split("\n}", 1)[0]
    assert "lockChoices(on)" in bar.split("function lockComposer", 1)[1].split("\n}", 1)[0]
    assert "lockChoices(false)" in bar.split("export function clearBar", 1)[1].split("\n}", 1)[0]
