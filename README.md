# Baki Khata

A voice-first credit ledger ("বাকি খাতা") for small shops in Bangladesh. It runs on a CPU, with no GPU and no cloud.

The shopkeeper says "করিম ৫০০ টাকা বাকি নিল" or types "karim 500 taka dilo". The app turns it into an exact ledger entry, reads it back in Bangla, and writes it only after an explicit yes. The language model proposes what the shopkeeper wants. Code reads every number and direction, and guards every write.

The design note is [design-note.md](design-note.md).

## How it works

1. **Speech** (optional): a Bangla Whisper fine-tune on CTranslate2, int8, with a 10 s audio cap.
2. **Intent**: full-sentence rules answer clear sentences. Everything else goes to Qwen3-4B on Ollama, which returns short JSON.
3. **Code owns the money**: the amount, the direction (credit or payment), the customer match and the credit policy are read by code, never by the model.
4. **Guards**: every message ends in one of five behaviours: do, ask, decline, refuse with the rule, or hand off. Nothing is written without a read-back and a plain yes.
5. **Ledger**: one append-only JSON-lines file with a hash chain. A correction is a reversal entry, never an edit.

## Quick start

**Needs:** Python 3.11 or newer, `make`, 8 GB of RAM or more and 4 GB of disk for the model (plus about 3 GB more for voice). No GPU.

### 1. Python and the tests (no model needed)

```
python3 -m venv .venv
.venv/bin/pip install -e ".[dev,eval]"      # add ",speech" for voice
make check                                   # lint, format, mypy --strict, tests, coverage gates
make report                                  # rebuilds every number in the design note from recorded replies
```

### 2. Ollama and the language model

Install Ollama (version 0.12.6 was used):

```
# Linux
curl -fsSL https://ollama.com/install.sh | OLLAMA_VERSION=0.12.6 sh
# macOS or Windows: download the installer from https://ollama.com/download
```

Start the server and download the model (about 2.5 GB):

```
ollama serve                    # leave it running in its own terminal
                                # (on Linux the installer may already run it as a service)
ollama pull qwen3:4b-instruct   # the 4-bit Qwen3-4B instruct model
```

Check that it works:

```
curl http://127.0.0.1:11434/api/version     # prints the Ollama version
ollama list                                  # shows qwen3:4b-instruct
ollama run qwen3:4b-instruct "hello"         # answers in a few seconds
```

The app calls Ollama at `http://127.0.0.1:11434`. Another address or model: set `BAKIKHATA_OLLAMA_URL` or `BAKIKHATA_OLLAMA_MODEL`. `ollama pull bge-m3` is needed only to re-record the embedding experiment (`make router-embed`).

### 3. Run the app

```
make demo VOICE=off             # http://127.0.0.1:8000 on a fresh demo khata, text only
make demo VOICE=off TRACE_TEXT=on   # the same, and the trace keeps each message text
```

`make run` serves your own khata (`var/khata.jsonl`). The page shows "warming" until the model is loaded; the first answer takes a few seconds longer.

### 4. Voice (optional)

Voice needs the BengaliAI Whisper-medium fine-tune converted to CTranslate2 (a one-time download of about 3 GB):

```
.venv/bin/pip install -e ".[dev,speech,eval]"
.venv/bin/pip install "transformers[torch]<5"
.venv/bin/ct2-transformers-converter --model bengaliAI/tugstugi_bengaliai-asr_whisper-medium \
    --output_dir models/whisper-bangla-ct2 --copy_files preprocessor_config.json tokenizer.json
make demo                       # voice on; WHISPER_DIR=... points elsewhere
```

Whisper and the language model never run at the same moment. They share one lock, `/tmp/bakikhata-model.lock`.

## Reproduce the numbers

Every figure in the design note comes from a script under `eval/`. The model replies are recorded in `eval/cache/llm-intent.jsonl`, so the reports rebuild without a model.

| Command | Needs a model | Produces |
|---|---|---|
| `make report` | no | `eval/report.md` and `eval/note-numbers.json`, then checks every figure in the design note |
| `make ablation` | no | `eval/ablation.md`: the model alone, then each code component added in turn |
| `make router` | no | `eval/router.md`: rules only, model only, and rules first then the model |
| `make router-dev` | no | `eval/router-dev.md`: the rules tier on the train split |
| `make router-shortcut` | no | `eval/router-shortcut.md`: the embedding-shortcut experiment, from recorded vectors |
| `make verify-labels` | no | Exit 0 only when every held-out, adversarial and follow-up label is verified |
| `make freeze-check` | no | Fails if the prompt, word lists or settings differ from `eval/freeze.json` |
| `make ablation-record` | Ollama | Records the model replies for the held-out, adversarial and follow-up splits |
| `make determinism` | Ollama | Two fresh record runs, then a comparison of their answers |
| `make hardware` | Ollama | Cold start, warm latency and peak memory of the real app |
| `make khata-bench` | no | `eval/khata-bench.md`: reading the khata from the file against from memory, at 1k, 10k and 50k lines |
| `make speech-eval` | Whisper | `eval/speech-public.md`: character error rate on public Bangla clips |

The eval sets are in `eval/cases/`: train 451, held-out 165, adversarial 80, follow-ups 10. Rules, word lists and prompt examples were written from train only. Held-out was run once, after the freeze, and never used for tuning. How cases are labelled: [eval/labelling.md](eval/labelling.md).

## Settings

Environment variables: `BAKIKHATA_KHATA`, `BAKIKHATA_ROSTER`, `BAKIKHATA_TRACES`, `BAKIKHATA_WHISPER_DIR`, `BAKIKHATA_OLLAMA_URL`, `BAKIKHATA_OLLAMA_MODEL`, `BAKIKHATA_VOICE` (`on` by default), and `BAKIKHATA_TRACE_TEXT` (`off` by default).

With trace text on (`make demo TRACE_TEXT=on`), each message is kept in the trace with phone numbers masked and cut at 200 characters. Otherwise the trace keeps every decision but no message text.

`make verify KHATA=var/khata.jsonl` checks a khata file's hash chain without changing it.

## Layout

- `src/bakikhata/domain/`: pure rules for language, money, the khata and credit policy. No I/O, no model calls, no clock or environment reads.
- `src/bakikhata/application/`: use cases and ports: one turn from text to a reply.
- `src/bakikhata/infrastructure/`: adapters for Ollama, Whisper, the JSON-lines store and tracing.
- `src/bakikhata/interface/`: the HTTP API and web page, the CLI, and the eval and hardware commands.
- `tests/`: mirrors `src/` folder for folder. `tests/test_architecture.py` enforces that imports only point inward.
- `eval/`: the labelled sets, the recorded runs, and the scripts behind every number.
