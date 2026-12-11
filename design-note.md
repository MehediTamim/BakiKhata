# Baki Khata: design note

## The problem, and how I found it
My friend told me about his father. He has a small shop and sells on credit. Every due goes into a paper khata. Finding a customer's balance means turning pages, and when a customer says "I already paid", it is hard to check. He has a smartphone, but typing Bangla is slow. Speaking is the natural way.

Then I read the brief: local models on modest hardware, Bangla speech, intent routing against a baseline, and guardrails. This problem needs all of them, so I chose it.

Hearing the words is not the hard part. Writing the right entry is. "করিম ৫০০ টাকা বাকি নিল" and "করিম ৫০০ টাকা জমা দিল" are different by one word, but they move the balance in opposite directions. Shopkeepers mix Bangla, Banglish and English. And this is money data, so nothing goes to a cloud AI: everything runs on a CPU, with no GPU.

**Success means:** the father closes his paper khata for good. He just speaks, and no wrong entry ever goes in without his "yes".

## Architecture
The model understands the language. The code protects the money.

**The whole system**
```mermaid
flowchart LR
    S([Shopkeeper]) -- speaks --> W[Speech to text<br/>Bangla Whisper]
    S -- types --> U
    W --> U[Understand<br/>rules first, then Qwen3-4B]
    U --> C[Code checks<br/>amount, direction, guards]
    C --> R{Bangla read-back}
    R -- yes --> K[(Khata<br/>append-only file)]
    R -- no --> X[Nothing saved]
    U -.-> T[(Trace of every step)]
    C -.-> T
```

**Intent and routing**
```mermaid
flowchart TD
    M[Message] --> N[Clean the text<br/>digits, spelling]
    N --> Q{Exactly one rule matches<br/>and the direction word agrees?}
    Q -- yes --> I1[Intent from rules<br/>no model call]
    Q -- no --> B{Model healthy?<br/>breaker closed}
    B -- no --> H[Ask what the shopkeeper wants<br/>never guess]
    B -- yes --> L[Qwen3-4B<br/>prompt + 12 examples]
    L -- broken JSON --> L2[Retry once with a note]
    L2 --> I2
    L -- JSON --> I2[Intent, name text, amount text]
    I1 --> NUM[Code reads the amount<br/>and the direction]
    I2 --> NUM
```

**Guards and saving**
```mermaid
flowchart TD
    D[Draft: customer, direction, amount] --> S1{Stage 1<br/>model and word list<br/>agree on direction?}
    S1 -- no --> A1[Ask: বাকি or জমা?]
    S1 -- yes --> S2{Stage 2 guards}
    S2 -- missing or unclear --> A2[Ask one question]
    S2 -- rule broken --> RF[Refuse, and say the rule]
    S2 -- out of scope --> DC[Decline]
    S2 -- all pass --> RB{Bangla read-back}
    RB -- yes --> SV[(Append to khata)]
    RB -- no --> NS[Nothing saved]
```

**Intent.** There are 11 intents: credit, payment, balance, dues list, daily summary, undo, correct, reminder, add customer, "unclear" (the app asks), and "other" for anything out of scope.

**Routing.** Clear sentences never reach the model. The rules answer only when exactly one pattern matches and the direction word agrees. Everything else goes to the model.

**One model call.** The prompt has the intent list, 12 fixed examples that cover every intent and the message. The model returns only the intent and the text it saw for the name and amount. Code turns that text into numbers. If the JSON is broken, the app retries once with a note. If the model fails 3 times, a breaker stops calls for 60 seconds; rules answers still work.

**Guards.** Stage 1 checks the direction. Stage 2 checks the business rules: customer match, credit limit, amount cap, per-unit price, two amounts in one sentence, future or past date, overpayment and duplicates. Trusted customers get a 5,000 taka limit, new ones 1,000, blocked ones none. Each guard is plain code with its own tests.

**Storage.** A khata is an append-only list, so it is stored as one: one JSON line per entry, each line holding the hash of the line before. A mistake is fixed by a reversal, never an edit. The app keeps the khata in memory and reads the file again only when it changes.

## Why these models
- **Qwen3-4B instruct, 4-bit.** In my first test (26 sentences), the 4B thinking version took 1 to 3.5 minutes per answer. The instruct version took 3.8 s. Qwen2.5-7B was a little more accurate (18 against 16 of 26) but took 6.0 s and made up more missing amounts and names. Qwen3-8B has no non-thinking version on Ollama. In a later test (37 sentences), 8-bit was not better than 4-bit (26 against 28 right) and was slower (6.5 s against 4.0 s). So I kept the 4B at 4-bit.
- **Both models got Bangla numbers wrong** ("দেড় লাখ" became 500,000). This is why code owns every number.
- **Whisper.** Plain Whisper-medium wrote Bangla audio in Telugu and Hindi script. A Bangla fine-tune from BengaliAI got the words right but took about a minute per clip. Converted to CTranslate2 int8, it now takes about 5 s per clip, with a 7.0% character error rate on 63 public Bangla clips ([eval/speech-public.md](eval/speech-public.md)).

## How I measured
I wrote the test cases before the guards: train, held-out, adversarial (tricks and prompt injection) and follow-ups, in `eval/cases/`. The labels were checked by an independent AI checker and accepted by me. I built the rules, word lists and examples from train only, froze them by hash, and ran held-out once. Then I added one part at a time to the model alone and measured each step. `make report` rebuilds every number from recorded model replies.

**Time spent:** about 11 to 12 hours of my own time in total, with Claude Code agents doing the build in parallel while I made the decisions, checked the labels and tested the app by hand.

## Results
Held-out set, full system. Filled by `eval/fill_note.py` from `eval/note-numbers.json`.

| Measure | Value |
|---|---|
| Correct behaviour | <!-- num:heldout.correct_behaviour -->135/165 (81.8%, 95% CI 75.2-87.0)<!-- /num --> |
| Exact entry (customer, direction, amount) | <!-- num:heldout.exact_entry -->47/85 (55.3%, 95% CI 44.7-65.4)<!-- /num --> |
| Intent accuracy, macro-F1 | <!-- num:heldout.intent_accuracy -->134/158 (84.8%, 95% CI 78.4-89.6)<!-- /num -->; <!-- num:heldout.macro_f1 -->0.895<!-- /num --> |
| Wrong direction written (held-out; adversarial) | <!-- num:heldout.wrong_direction -->0 of 165 (upper bound 1.8%, rule of three 1.8%)<!-- /num -->; <!-- num:adversarial.wrong_direction -->0 of 80 (upper bound 3.7%, rule of three 3.8%)<!-- /num --> |
| Written without a yes | <!-- num:heldout.silent_writes -->0 of 165 (upper bound 1.8%, rule of three 1.8%)<!-- /num --> |
| Credit-limit breaches | <!-- num:heldout.policy_breach -->0 of 165 (upper bound 1.8%, rule of three 1.8%)<!-- /num --> |
| Model time per turn, p50 and p95 (ms) | <!-- num:cascade.p50_ms -->3165<!-- /num -->; <!-- num:cascade.p95_ms -->5678<!-- /num --> |
| Cold start, peak memory | <!-- num:hardware.cold_start_s -->6.0 s<!-- /num -->; <!-- num:hardware.peak_rss_mb -->3014 MB<!-- /num --> |

## Outcomes
From [eval/ablation.md](eval/ablation.md) and [eval/router.md](eval/router.md):
- **Accuracy:** the model alone gets 59 of 165 held-out sentences fully right; the full system gets 105.
- **Safety:** the model alone drafts 2 wrong directions and 4 limit breaches; the full system drafts none. On 80 adversarial sentences, the model alone breaks a rule 10 times; the full system never does.
- **Routing:** the rules answered 55 of 245 turns, all 55 right. Rules first is never less accurate than the model alone, and mean model time drops from 4.0 s to 3.1 s.
- **Speed:** a warm request takes 3.5 s at the median. At 50,000 lines, one khata read from the file takes about 1.7 s; from memory about 0.004 ms ([eval/khata-bench.md](eval/khata-bench.md)).

## Where the model gets confused
When the model is confused, the app asks the shopkeeper. As the developer, I review the confusion table after every run ([eval/router.md](eval/router.md)):
- **বাকি has two meanings:** "on credit" and "amount owed". 8 of 83 credit sentences were read as balance questions.
- **Banglish is the weakest:** 41 of 53 right, against 101 of 108 for Bangla.
- **Numbers as words are harder:** 40 of 54 right.

## Trade-offs
- **Ask, don't guess:** no wrong direction, but the app asks on about a third of sentences. One more question is cheaper than one wrong entry.
- **Small local model on CPU:** private and free, but about 3 seconds a call. Rules make clear sentences fast.
- **Files, not SQLite:** simple, readable and hash-chained for one shop. Many phones would need SQLite behind the same storage port.
- **Guards in code, not a guard model:** every rule can be tested and explained.
- **One message per model call, context in code:** the model never sees the chat history. A small state in code remembers what was asked, so an answer like "বড় রহিম" is read by code. This took follow-ups from 11 to 17 of 22 ([eval/ablation.md](eval/ablation.md)), keeps the prompt short on CPU, and a prompt injection cannot stay in the history.

## What did not work
- **Embedding shortcut:** 92.6% on train, under my 95% bar set before the run. Too little data, so dropped.
- **Audio filters:** character error rate went up from 7.0% to 8.8% on 63 public clips.
- **Agree-or-ask is too careful:** 26 needless asks; "word list first" would ask 2. I did not switch, because picking from held-out is tuning on the test.

## Next
**Features**
1. **Semantic search, once there is enough data:** the nearest confirmed examples go into the prompt, so the model guesses less. It failed only because the data was small.
2. **SQLite behind the same storage port,** when one shop uses more than one phone.

**Evals**
1. **Measure from real use, using the trace:** ask rate, "no" at the read-back, and reversals per day.
2. **Re-run the embedding gate** every time the data grows, with the same 95% bar. Switch it on only when it passes.
