"""The chat page marks a turn as voice when Send carries the mic's transcript (static checks)."""

from pathlib import Path

JS = Path(__file__).parents[3] / "src/bakikhata/interface/web/static/js"


def test_the_transcript_fill_sets_the_voice_flag() -> None:
    script = (JS / "chat_voice.js").read_text(encoding="utf-8")
    fill = script.index('$("message").value = text;')
    assert script.index("fromVoice = true;", fill) < script.index("showReady();", fill)
    assert 'fromVoice ? "voice" : "text"' in script


def test_send_carries_the_source_and_an_emptied_box_forgets_it() -> None:
    script = (JS / "chat.js").read_text(encoding="utf-8")
    assert "textRequest({ text, source: takeSource() })" in script
    assert "forgetVoice()" in script
