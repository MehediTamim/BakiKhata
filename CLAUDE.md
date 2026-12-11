# Baki Khata: guide for AI coding assistants

A voice-first credit ledger for small shops in Bangladesh. Python 3.11, FastAPI, Ollama (Qwen3-4B), faster-whisper. CPU only. Read `README.md` first.

## Hard rules

- **The model never decides a number.** Amounts come from `domain/language/amounts.py`, direction from `domain/language/direction.py`. `tests/test_code_owns_numbers.py` checks that `application/` never builds a `Taka` value and never reads the model's amount text.
- **No write without a read-back and a plain yes.** A `ConfirmedDraft` is made only in `domain/conversation/dialogue.py`.
- **The ledger is append-only.** There is no edit or delete path. A correction is a reversal entry.
- **`domain/` is pure:** no I/O, no model calls, no clock or environment reads. Time is passed in. `tests/test_architecture.py` enforces the layer rule: `domain` imports only `domain`, `application` imports `domain`, `infrastructure` imports both, `interface` imports everything, nothing imports `interface`.
- **Replies to the shopkeeper are always Bangla.** Every reply text lives in `domain/conversation/replies*.py`.
- **The held-out split is never used for tuning.** Rules, word lists and prompt examples come from `eval/cases/train.jsonl` only.
- **Frozen files.** `prompts/intent.md`, the four word-list files in `domain/language/` and `domain/settings.py` are hashed in `eval/freeze.json`. Changing them invalidates the recorded runs.

## Working

- Test first: red, green, refactor. Every guard and failure case has a test.
- `make check` must stay green: ruff, ruff format, `mypy --strict`, pytest with at least 85% coverage, and at least 95% branch coverage on `domain/`.
- Keep modules small, one concept each, named in the project's words: khata, entry, credit, payment, read-back, guard.
- Whisper and the LLM never run at the same moment. Both take `/tmp/bakikhata-model.lock`. Never run two model-heavy commands at once.
- `eval/` scripts never import `bakikhata`.
