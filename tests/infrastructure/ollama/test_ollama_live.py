"""Live smoke tests against a real Ollama; run only with `make llm-live` (-m live).
No intent is asserted: accuracy is measured by the ablation, not here."""

import httpx
import pytest

from bakikhata.application.ports import Attempt
from bakikhata.domain.conversation.intent import IntentProposal
from bakikhata.infrastructure.ollama.client import OllamaClient
from bakikhata.infrastructure.ollama.intent_model import OllamaIntentModel
from bakikhata.infrastructure.ollama.options import OllamaOptions
from bakikhata.infrastructure.ollama.prompt import DEFAULT_PROMPT, load_prompt, messages
from bakikhata.infrastructure.ollama.warm_up import Ready, warm_up
from tests.fakes.tracer import RecordingTracer

pytestmark = pytest.mark.live

OPTIONS = OllamaOptions()
SENTENCES = ["করিম ৫০০ টাকা বাকি নিল", "rahim 300 taka joma dilo", "What is the weather today?"]


@pytest.fixture(scope="module")
def warmed() -> tuple[OllamaClient, RecordingTracer]:
    client = OllamaClient(httpx.Client(base_url=OPTIONS.base_url))
    tracer = RecordingTracer()
    result = warm_up(client, load_prompt(DEFAULT_PROMPT), OPTIONS, tracer)
    assert isinstance(result, Ready), result
    return client, tracer


def test_warm_up_is_ready(warmed: tuple[OllamaClient, RecordingTracer]) -> None:
    assert warmed[1].records[0].spans[0].name == "llm.warm_up"


def _read_all(client: OllamaClient, tracer: RecordingTracer) -> list[float]:
    model = OllamaIntentModel(client, load_prompt(DEFAULT_PROMPT), OPTIONS, tracer)
    times = []
    for sentence in SENTENCES:
        assert isinstance(model.read_intent(sentence, Attempt.FIRST), IntentProposal)
        span = tracer.records[-1].spans[0]
        times.append(float(span.fields["model_ms"]))  # type: ignore[arg-type]
    return times


def test_three_sentences_answer_validly_within_the_timeout(
    warmed: tuple[OllamaClient, RecordingTracer],
) -> None:
    assert all(ms < 8000 for ms in _read_all(*warmed))


def test_static_prefix_is_reused(warmed: tuple[OllamaClient, RecordingTracer]) -> None:
    client, tracer = warmed
    _read_all(client, tracer)
    second = tracer.records[2].spans[0].fields["prompt_tokens"]
    assert isinstance(second, int), "Ollama sent no prompt_eval_count"
    # Judged on the second call alone: the warm-up's count is small when an earlier run left the
    # prefix cached, so comparing with it would fail although caching works. A cold render costs at
    # least one token per 4 characters; a reused prefix leaves only the message tail to evaluate.
    full = "".join(
        m["content"] for m in messages(load_prompt(DEFAULT_PROMPT), SENTENCES[1], Attempt.FIRST)
    )
    assert second < len(full) / 8, f"prompt_eval_count {second} looks like a cold prompt"
