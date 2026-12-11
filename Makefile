PY := .venv/bin
check:
	$(PY)/ruff check src tests eval
	$(PY)/ruff format --check src tests eval
	$(PY)/mypy
	$(PY)/pytest --cov=bakikhata --cov-branch --cov-fail-under=85 -q
	# Gate: the pure domain keeps at least 95% branch coverage.
	$(PY)/coverage report --include='*/bakikhata/domain/*' --fail-under=95 > /dev/null
test:
	$(PY)/pytest -q
# Gate: every held-out, adversarial and follow-up label is verified.
verify-labels:
	$(PY)/python -m eval.check_verified
WHISPER_DIR ?= models/whisper-bangla-ct2
SPEECH_SET ?= eval/raw/speech_public/banspeech
SPEECH_RUN ?= $(SPEECH_SET)/runs/latest.jsonl
LOCK := flock /tmp/bakikhata-model.lock

# Real Whisper runs: one at a time, never alongside Ollama.
speech-live:
	$(LOCK) $(PY)/pytest -m live tests/infrastructure/speech -q

speech-eval:
	$(LOCK) $(PY)/python -m bakikhata.interface.transcribe_clips $(SPEECH_SET) --model $(WHISPER_DIR) --out $(SPEECH_RUN)
	$(LOCK) $(PY)/python -m eval.run_speech $(SPEECH_SET) $(SPEECH_RUN) --report eval/speech-public.md

KHATA ?= var/khata.jsonl
VOICE ?= on
TRACE_TEXT ?= off
LOCK_NOW := flock -n /tmp/bakikhata-model.lock

# The app holds the models for its lifetime; -n: refuse at once if an eval holds the lock.
serve:
	BAKIKHATA_KHATA=$(KHATA) BAKIKHATA_VOICE=$(VOICE) BAKIKHATA_TRACE_TEXT=$(TRACE_TEXT) $(LOCK_NOW) $(PY)/uvicorn --factory bakikhata.interface.api.composition:serve --host 127.0.0.1 --port 8000

DEMO_KHATA := var/demo/khata-$(shell date +%Y%m%d-%H%M%S).jsonl

# One command to start the app (voice on, var/khata.jsonl): http://127.0.0.1:8000
run: serve

# A new time-stamped khata filled with demo entries (written through the app's own record path).
demo:
	$(PY)/bakikhata seed-demo --khata $(DEMO_KHATA)
	$(MAKE) serve KHATA=$(DEMO_KHATA)

verify:
	$(PY)/bakikhata verify --khata $(KHATA)

LLM_CACHE ?= eval/cache/llm-intent.jsonl
ABLATION_DIR ?= eval/runs/ablation
ABLATION_DEV_DIR ?= eval/runs/ablation-dev

# Real Ollama runs: one at a time, never alongside Whisper.
llm-live:
	$(LOCK) $(PY)/pytest -m live tests/infrastructure/ollama -q

ablation-dev:
	$(LOCK) $(PY)/python -m bakikhata.interface.ablation record --splits train --limit 60 --cache $(LLM_CACHE) --out $(ABLATION_DEV_DIR)
	$(PY)/python -m eval.run_ablation $(ABLATION_DEV_DIR) --report $(ABLATION_DEV_DIR)/report.md

ablation-record: freeze-check
	$(LOCK) $(PY)/python -m bakikhata.interface.ablation record --cache $(LLM_CACHE) --out $(ABLATION_DIR)

# Reproduces the tables from the committed cache; never calls Ollama, so no lock.
ablation:
	$(PY)/python -m bakikhata.interface.ablation replay --cache $(LLM_CACHE) --out $(ABLATION_DIR)
	$(PY)/python -m eval.run_ablation $(ABLATION_DIR) --report eval/ablation.md

ROUTER_DIR ?= eval/runs/router
ROUTER_DEV_DIR ?= eval/runs/router-dev
CASCADE_DIR ?= eval/runs/cascade

# Rules alone on train (dev data); no model, so no lock.
router-dev:
	$(PY)/python -m bakikhata.interface.router_eval rules --splits train --out $(ROUTER_DEV_DIR)
	$(PY)/python -m eval.run_router $(ROUTER_DEV_DIR) --report eval/router-dev.md

# Runs 7 and 6 from the committed cache; never calls Ollama, so no lock.
router: ablation
	$(PY)/python -m bakikhata.interface.router_eval replay --cache $(LLM_CACHE) --out $(ROUTER_DIR)
	$(PY)/python -m bakikhata.interface.ablation replay --system cascade --no-probe --cache $(LLM_CACHE) --out $(CASCADE_DIR)
	$(PY)/python -m eval.run_router $(ROUTER_DIR) --system $(ABLATION_DIR) $(CASCADE_DIR) --report eval/router.md

# Only when `make router` stops on a cache miss in run 6: fills the missing keys (real model).
cascade-record: freeze-check
	$(LOCK) $(PY)/python -m bakikhata.interface.ablation record --system cascade --no-probe --cache $(LLM_CACHE) --out $(CASCADE_DIR)

EXAMPLE_BANK ?= eval/cache/example-bank.jsonl
VECTOR_CACHE ?= eval/cache/bge-m3.jsonl
SHORTCUT_DIR ?= eval/runs/shortcut
EXPERIMENT := $(PY)/python -m bakikhata.interface.router_eval.experiments

# Experiment B. The bank needs no model; the train vectors are one real bge-m3 run, cached and committed.
router-embed:
	$(EXPERIMENT) bank --out $(EXAMPLE_BANK)
	$(LOCK) $(EXPERIMENT) embed --splits train --vectors $(VECTOR_CACHE)

# Only when experiment B passed: the gated sentences' vectors (real bge-m3).
router-embed-queries:
	$(LOCK) $(EXPERIMENT) embed --splits heldout adversarial --vectors $(VECTOR_CACHE)

# Experiment B from the committed vectors; no model.
router-shortcut:
	$(EXPERIMENT) facts --bank $(EXAMPLE_BANK) --vectors $(VECTOR_CACHE) --out $(SHORTCUT_DIR)
	$(PY)/python -m eval.shortcut_gate $(SHORTCUT_DIR)/facts.jsonl --report eval/router-shortcut.md --decision $(SHORTCUT_DIR)/decision.json

# The prompt, lexicons and thresholds are frozen before any gated record run.
freeze-check:
	$(PY)/python -m eval.freeze check

# One command: from committed caches, no Ollama, no lock, no network.
report: freeze-check verify-labels ablation router
	$(PY)/python -m eval.report --runs eval/runs --report eval/report.md --numbers eval/note-numbers.json
	$(PY)/python -m eval.fill_note --check

# Real run (Ollama, one at a time, nothing else heavy): holds the model lock itself.
khata-bench:
	$(PY)/python -m bakikhata.interface.khata_bench --out eval/khata-bench.md

hardware:
	$(PY)/python -m bakikhata.interface.hardware --out eval/runs/hardware/hardware.json

# Two fresh record runs into two empty scratch caches, in sequence, then the comparer.
DETERMINISM_DIR ?= eval/runs/determinism
determinism: freeze-check
	mkdir -p $(DETERMINISM_DIR)
	$(LOCK) $(PY)/python -m bakikhata.interface.ablation record --cache $(DETERMINISM_DIR)/a.jsonl --out $(DETERMINISM_DIR)/a
	$(LOCK) $(PY)/python -m bakikhata.interface.ablation record --cache $(DETERMINISM_DIR)/b.jsonl --out $(DETERMINISM_DIR)/b
	$(PY)/python -m eval.determinism $(DETERMINISM_DIR)/a $(DETERMINISM_DIR)/b --out eval/runs/determinism.json --cache-a $(DETERMINISM_DIR)/a.jsonl --cache-b $(DETERMINISM_DIR)/b.jsonl

.PHONY: khata-bench freeze-check report hardware determinism check test verify-labels speech-live speech-eval run serve demo verify llm-live ablation-dev ablation-record ablation router-dev router cascade-record router-embed router-embed-queries router-shortcut
