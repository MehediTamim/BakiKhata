"""The whole app over fakes: text turn, page, health, warm-up and a restart."""

import time
from collections.abc import Callable

from fastapi.testclient import TestClient

from bakikhata.domain.conversation.intent import Intent
from bakikhata.interface.api.app import create_app
from bakikhata.interface.api.rate_limit import RateLimited
from bakikhata.interface.api.warm_up import WarmStep
from tests.fakes.in_memory_khata import InMemoryKhata
from tests.fakes.intent_model import FakeIntentModel, said
from tests.fakes.turn_sink import RecordingSink
from tests.interface.api.app_kit import make_parts

SENTENCE = "করিমের ৫০০ টাকা বাকি"
YES = "হ্যাঁ"


def _ready_llm() -> tuple[WarmStep, ...]:
    return (WarmStep("llm", lambda: None, ()),)


def _wait_for(condition: Callable[[], bool]) -> None:
    deadline = time.monotonic() + 2
    while not condition() and time.monotonic() < deadline:
        time.sleep(0.01)


def _post(client: TestClient, text: str, turn: str | None = None) -> dict[str, object]:
    body = client.post("/api/messages", json={"text": text, "turn": turn}).json()
    assert isinstance(body, dict)
    return body


def _client(parts_model: FakeIntentModel, **kw: object) -> TestClient:
    return TestClient(create_app(make_parts(parts_model, **kw)))  # type: ignore[arg-type]


def test_text_entry_end_to_end() -> None:
    sink = RecordingSink()
    model = FakeIntentModel(said(Intent.ADD_CREDIT, "করিম"))
    with _client(model, steps=_ready_llm(), sink=sink) as client:
        _wait_for(lambda: client.get("/api/health").json()["components"][0]["readiness"] == "ready")
        first = _post(client, SENTENCE)
        assert first["choices"] == ["হ্যাঁ", "না"]
        _post(client, YES, str(first["turn"]))
        assert len(client.get("/api/khata").json()["lines"]) == 1
        karim = next(c for c in client.get("/api/customers").json() if c["name"] == "করিম")
        assert karim["outstanding"] == 500


def test_new_customer_flow_shows_category_buttons_default_first() -> None:
    model = FakeIntentModel(said(Intent.ADD_CREDIT, "জামাল"))
    with _client(model, steps=_ready_llm()) as client:
        _wait_for(lambda: client.get("/api/health").json()["components"][0]["readiness"] == "ready")
        offer = _post(client, "জামালের ৫০০ টাকা বাকি")
        category = _post(client, YES, str(offer["turn"]))
        assert category["choices"] == ["নতুন", "নিয়মিত"]


def test_warm_up_runs_on_startup() -> None:
    done: list[str] = []
    steps = (WarmStep("llm", lambda: done.append("llm"), ()),)
    with _client(FakeIntentModel(), steps=steps) as client:
        _wait_for(lambda: client.get("/api/health").json()["components"][0]["readiness"] == "ready")
        assert client.get("/api/health").json()["components"][0] == {
            "name": "llm",
            "readiness": "ready",
            "hint": None,
        }
    assert done == ["llm"]


def test_page_and_api_share_one_app() -> None:
    with _client(FakeIntentModel()) as client:
        statuses = [client.get(p).status_code for p in ("/", "/static/app.js", "/api/health")]
    assert statuses == [200, 200, 200]


def test_restart_drops_the_pending_draft() -> None:
    store = InMemoryKhata()
    model = FakeIntentModel(said(Intent.ADD_CREDIT, "করিম"), said(Intent.UNCLEAR))
    with _client(model, store=store, steps=_ready_llm(), boot="old") as old:
        _wait_for(lambda: old.get("/api/health").json()["components"][0]["readiness"] == "ready")
        offer = _post(old, SENTENCE)
    assert str(offer["turn"]).startswith("old-")
    with _client(model, store=store, steps=_ready_llm(), boot="new") as new:
        _wait_for(lambda: new.get("/api/health").json()["components"][0]["readiness"] == "ready")
        stale = new.post("/api/messages", json={"text": YES, "turn": offer["turn"]})
        assert stale.status_code == 409
        _post(new, YES)
        assert store.load().khata.lines == ()


def test_the_rate_limit_guards_both_post_routes_and_no_get() -> None:
    def refuse() -> None:
        raise RateLimited

    parts = make_parts(FakeIntentModel(), limit=refuse)
    client = TestClient(create_app(parts), raise_server_exceptions=False)
    assert client.post("/api/messages", json={"text": "x"}).status_code == 429
    assert client.post("/api/voice", content=b"x").status_code == 429
    assert [client.get(p).status_code for p in ("/api/health", "/api/khata")] == [200, 200]


def _tolerant(**kw: object) -> TestClient:
    app = create_app(make_parts(FakeIntentModel(), **kw))  # type: ignore[arg-type]
    return TestClient(app, raise_server_exceptions=False)  # FakeSpeech() has no script


def test_traces_and_partial_voice_are_mounted() -> None:
    client = _tolerant()
    assert client.get("/api/traces").json()["summary"]["count"] == 0
    assert client.post("/api/voice/partial", content=b"x").status_code != 404


def test_partial_voice_is_outside_the_turn_rate_limit() -> None:
    def refuse() -> None:
        raise RateLimited

    client = _tolerant(limit=refuse)
    assert client.post("/api/messages", json={"text": "x"}).status_code == 429
    assert client.post("/api/voice/partial", content=b"x").status_code not in (404, 429)
