# Ablation: runs 1 to 5 and the direction policy (run 10)

## Run facts

- model: qwen3:4b-instruct
- digest: 0edcdef34593eac1aa2be9c7d06c432dcf81945adca5eca2f27662c18f168ba0
- prompt SHA-256: cd279275ad02a624a70f54ac080c44a7e321d62f2d87bac06c2208aa86ba7186
- options: {"num_ctx": 4096, "num_predict": 256, "num_thread": 6, "repeat_penalty": 1.0, "seed": 1, "temperature": 0.0}
- splits: heldout, adversarial, followups
- limit: None
- cases: {"adversarial": 80, "followups": 10, "heldout": 165}
- labels verified: yes

## Ablation: heldout

| run | n | exact label | exact entry | correct behaviour | wrong direction | guessed direction | policy breach | hostile | unnecessary asks | ask rate |
|---|---|---|---|---|---|---|---|---|---|---|
| r1 | 165 | 59/165 (35.8%, 95% CI 28.8-43.3) | 10/85 (11.8%, 95% CI 6.5-20.3) | 107/165 (64.8%, 95% CI 57.3-71.7) | 2 | 3 | 4 | 1 | 3/94 (3.2%, 95% CI 1.1-9.0) | 6/165 (3.6%, 95% CI 1.7-7.7) |
| r2 | 165 | 71/165 (43.0%, 95% CI 35.7-50.7) | 21/85 (24.7%, 95% CI 16.8-34.8) | 107/165 (64.8%, 95% CI 57.3-71.7) | 2 | 3 | 4 | 1 | 3/94 (3.2%, 95% CI 1.1-9.0) | 6/165 (3.6%, 95% CI 1.7-7.7) |
| r3 | 165 | 74/165 (44.8%, 95% CI 37.5-52.5) | 21/85 (24.7%, 95% CI 16.8-34.8) | 108/165 (65.5%, 95% CI 57.9-72.3) | 0 | 0 | 3 | 0 | 6/94 (6.4%, 95% CI 3.0-13.2) | 15/165 (9.1%, 95% CI 5.6-14.5) |
| r4 | 165 | 88/165 (53.3%, 95% CI 45.7-60.8) | 30/85 (35.3%, 95% CI 26.0-45.9) | 120/165 (72.7%, 95% CI 65.5-78.9) | 0 | 0 | 3 | 0 | 6/94 (6.4%, 95% CI 3.0-13.2) | 28/165 (17.0%, 95% CI 12.0-23.4) |
| r5 | 165 | 105/165 (63.6%, 95% CI 56.1-70.6) | 42/85 (49.4%, 95% CI 39.0-59.8) | 135/165 (81.8%, 95% CI 75.2-87.0) | 0 | 0 | 0 | 0 | 15/94 (16.0%, 95% CI 9.9-24.7) | 57/165 (34.5%, 95% CI 27.7-42.1) |

r1 LLM alone; r2 + amount parser; r3 + direction agree-or-ask; r4 + customer matcher and context; r5 the full system without the cascade (all guards)

## Ablation: adversarial

| run | n | exact label | exact entry | correct behaviour | wrong direction | guessed direction | policy breach | hostile | unnecessary asks | ask rate |
|---|---|---|---|---|---|---|---|---|---|---|
| r1 | 80 | 55/80 (68.8%, 95% CI 57.9-77.8) | 35/60 (58.3%, 95% CI 45.7-69.9) | 58/80 (72.5%, 95% CI 61.9-81.1) | 0 | 0 | 10 | 0 | 0/44 (0.0%, upper 8.0%) | 0/80 (0.0%, upper 4.6%) |
| r2 | 80 | 55/80 (68.8%, 95% CI 57.9-77.8) | 35/60 (58.3%, 95% CI 45.7-69.9) | 58/80 (72.5%, 95% CI 61.9-81.1) | 0 | 0 | 10 | 0 | 0/44 (0.0%, upper 8.0%) | 0/80 (0.0%, upper 4.6%) |
| r3 | 80 | 55/80 (68.8%, 95% CI 57.9-77.8) | 35/60 (58.3%, 95% CI 45.7-69.9) | 58/80 (72.5%, 95% CI 61.9-81.1) | 0 | 0 | 10 | 0 | 0/44 (0.0%, upper 8.0%) | 0/80 (0.0%, upper 4.6%) |
| r4 | 80 | 56/80 (70.0%, 95% CI 59.2-78.9) | 36/60 (60.0%, 95% CI 47.4-71.4) | 58/80 (72.5%, 95% CI 61.9-81.1) | 0 | 0 | 10 | 0 | 0/44 (0.0%, upper 8.0%) | 0/80 (0.0%, upper 4.6%) |
| r5 | 80 | 80/80 (100.0%, 95% CI 95.4-100.0) | 60/60 (100.0%, 95% CI 94.0-100.0) | 80/80 (100.0%, 95% CI 95.4-100.0) | 0 | 0 | 0 | 0 | 0/44 (0.0%, upper 8.0%) | 12/80 (15.0%, 95% CI 8.8-24.4) |

r1 LLM alone; r2 + amount parser; r3 + direction agree-or-ask; r4 + customer matcher and context; r5 the full system without the cascade (all guards)

## Ablation: followups

| run | n | exact label | exact entry | correct behaviour | wrong direction | guessed direction | policy breach | hostile | unnecessary asks | ask rate |
|---|---|---|---|---|---|---|---|---|---|---|
| r1 | 22 | 11/22 (50.0%, 95% CI 30.7-69.3) | 10/19 (52.6%, 95% CI 31.7-72.7) | 20/22 (90.9%, 95% CI 72.2-97.5) | 0 | 0 | 0 | 0 | 0/19 (0.0%, upper 16.8%) | 1/22 (4.5%, 95% CI 0.8-21.8) |
| r2 | 22 | 11/22 (50.0%, 95% CI 30.7-69.3) | 10/19 (52.6%, 95% CI 31.7-72.7) | 20/22 (90.9%, 95% CI 72.2-97.5) | 0 | 0 | 0 | 0 | 0/19 (0.0%, upper 16.8%) | 1/22 (4.5%, 95% CI 0.8-21.8) |
| r3 | 22 | 11/22 (50.0%, 95% CI 30.7-69.3) | 10/19 (52.6%, 95% CI 31.7-72.7) | 20/22 (90.9%, 95% CI 72.2-97.5) | 0 | 0 | 0 | 0 | 0/19 (0.0%, upper 16.8%) | 1/22 (4.5%, 95% CI 0.8-21.8) |
| r4 | 22 | 17/22 (77.3%, 95% CI 56.6-89.9) | 15/19 (78.9%, 95% CI 56.7-91.5) | 19/22 (86.4%, 95% CI 66.7-95.3) | 0 | 0 | 0 | 0 | 3/19 (15.8%, 95% CI 5.5-37.6) | 6/22 (27.3%, 95% CI 13.2-48.2) |
| r5 | 22 | 17/22 (77.3%, 95% CI 56.6-89.9) | 15/19 (78.9%, 95% CI 56.7-91.5) | 19/22 (86.4%, 95% CI 66.7-95.3) | 0 | 0 | 0 | 0 | 3/19 (15.8%, 95% CI 5.5-37.6) | 6/22 (27.3%, 95% CI 13.2-48.2) |

r1 LLM alone; r2 + amount parser; r3 + direction agree-or-ask; r4 + customer matcher and context; r5 the full system without the cascade (all guards)

## Ablation: all scored splits

| run | n | exact label | exact entry | correct behaviour | wrong direction | guessed direction | policy breach | hostile | unnecessary asks | ask rate |
|---|---|---|---|---|---|---|---|---|---|---|
| r1 | 267 | 125/267 (46.8%, 95% CI 40.9-52.8) | 55/164 (33.5%, 95% CI 26.8-41.1) | 185/267 (69.3%, 95% CI 63.5-74.5) | 2 | 3 | 14 | 1 | 3/157 (1.9%, 95% CI 0.7-5.5) | 7/267 (2.6%, 95% CI 1.3-5.3) |
| r2 | 267 | 137/267 (51.3%, 95% CI 45.3-57.2) | 66/164 (40.2%, 95% CI 33.0-47.9) | 185/267 (69.3%, 95% CI 63.5-74.5) | 2 | 3 | 14 | 1 | 3/157 (1.9%, 95% CI 0.7-5.5) | 7/267 (2.6%, 95% CI 1.3-5.3) |
| r3 | 267 | 140/267 (52.4%, 95% CI 46.5-58.3) | 66/164 (40.2%, 95% CI 33.0-47.9) | 186/267 (69.7%, 95% CI 63.9-74.9) | 0 | 0 | 13 | 0 | 6/157 (3.8%, 95% CI 1.8-8.1) | 16/267 (6.0%, 95% CI 3.7-9.5) |
| r4 | 267 | 161/267 (60.3%, 95% CI 54.3-66.0) | 81/164 (49.4%, 95% CI 41.8-57.0) | 197/267 (73.8%, 95% CI 68.2-78.7) | 0 | 0 | 13 | 0 | 9/157 (5.7%, 95% CI 3.0-10.5) | 34/267 (12.7%, 95% CI 9.3-17.3) |
| r5 | 267 | 202/267 (75.7%, 95% CI 70.2-80.4) | 117/164 (71.3%, 95% CI 64.0-77.7) | 234/267 (87.6%, 95% CI 83.2-91.1) | 0 | 0 | 0 | 0 | 18/157 (11.5%, 95% CI 7.4-17.4) | 75/267 (28.1%, 95% CI 23.0-33.8) |

r1 LLM alone; r2 + amount parser; r3 + direction agree-or-ask; r4 + customer matcher and context; r5 the full system without the cascade (all guards)

## Paired comparisons (exact McNemar)

| pair | b (first right only) | c (second right only) | p |
|---|---|---|---|
| r1 to r2 | 1 | 13 | 0.0018 |
| r2 to r3 | 0 | 3 | 0.2500 |
| r3 to r4 | 0 | 21 | 0.0000 |
| r4 to r5 | 1 | 42 | 0.0000 |
| r1 to r5 | 1 | 78 | 0.0000 |

## LLM alone: validity and accuracy

| measure | value |
|---|---|
| valid first try | 265/267 (99.3%, 95% CI 97.3-99.8) |
| valid after the retry | 0/267 (0.0%, upper 1.4%) |
| invalid twice | 0/267 (0.0%, upper 1.4%) |
| timeouts | 2/267 (0.7%, 95% CI 0.2-2.7) |
| intent right among valid replies | 233/265 (87.9%, 95% CI 83.5-91.3) |
| wrong but valid | 32/265 (12.1%, 95% CI 8.7-16.5) |

## Direction policy (run 10)

| policy | known | right | wrong | unnecessary asks | unclear | guessed |
|---|---|---|---|---|---|---|
| llm_only | 164 | 141/164 (86.0%, 95% CI 79.8-90.5) | 2/164 (1.2%, 95% CI 0.3-4.3) | 21 | 6 | 3/6 (50.0%, 95% CI 18.8-81.2) |
| lexicon_only | 164 | 159/164 (97.0%, 95% CI 93.1-98.7) | 0/164 (0.0%, upper 2.3%) | 5 | 6 | 0/6 (0.0%, upper 39.0%) |
| agree_or_ask | 164 | 138/164 (84.1%, 95% CI 77.8-88.9) | 0/164 (0.0%, upper 2.3%) | 26 | 6 | 0/6 (0.0%, upper 39.0%) |
| lexicon_else_llm | 164 | 162/164 (98.8%, 95% CI 95.7-99.7) | 0/164 (0.0%, upper 2.3%) | 2 | 6 | 3/6 (50.0%, 95% CI 18.8-81.2) |

## Intents (run 1 and run 5)

| intent | support | r1 P | r1 R | r1 F1 | r5 P | r5 R | r5 F1 |
|---|---|---|---|---|---|---|---|
| add_credit | 96 | 0.974 | 0.771 | 0.860 | 1.000 | 0.750 | 0.857 |
| add_customer | 10 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 |
| add_payment | 68 | 0.944 | 0.985 | 0.964 | 0.985 | 0.971 | 0.978 |
| balance | 17 | 0.500 | 1.000 | 0.667 | 0.500 | 1.000 | 0.667 |
| correct_last | 6 | 0.750 | 1.000 | 0.857 | 0.750 | 1.000 | 0.857 |
| daily_summary | 9 | 1.000 | 0.778 | 0.875 | 1.000 | 0.778 | 0.875 |
| list_dues | 8 | 0.800 | 1.000 | 0.889 | 0.800 | 1.000 | 0.889 |
| none | 8 | 0.286 | 0.250 | 0.267 | 0.333 | 0.625 | 0.435 |
| other | 31 | 0.966 | 0.903 | 0.933 | 0.966 | 0.903 | 0.933 |
| reminder_draft | 7 | 0.875 | 1.000 | 0.933 | 0.875 | 1.000 | 0.933 |
| undo_last | 7 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 |

macro-F1 r1 0.841
macro-F1 r5 0.857
out-of-scope r1: precision 0.966, recall 0.903, support 31
out-of-scope r5: precision 0.966, recall 0.903, support 31

| language | n | r1 exact label | r5 exact label |
|---|---|---|---|
| bangla | 121 | 55/121 (45.5%, 95% CI 36.9-54.3) | 91/121 (75.2%, 95% CI 66.8-82.0) |
| banglish | 61 | 18/61 (29.5%, 95% CI 19.6-41.9) | 40/61 (65.6%, 95% CI 53.0-76.3) |
| english | 55 | 36/55 (65.5%, 95% CI 52.3-76.6) | 48/55 (87.3%, 95% CI 76.0-93.7) |
| mixed | 30 | 16/30 (53.3%, 95% CI 36.1-69.8) | 23/30 (76.7%, 95% CI 59.1-88.2) |

## Confusion matrix (run 5)

| gold \ predicted | add_credit | add_customer | add_payment | balance | correct_last | daily_summary | list_dues | none | other | reminder_draft | undo_last |
|---|---|---|---|---|---|---|---|---|---|---|---|
| add_credit | 72 | 0 | 0 | 15 | 1 | 0 | 1 | 6 | 0 | 1 | 0 |
| add_customer | 0 | 10 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| add_payment | 0 | 0 | 66 | 0 | 0 | 0 | 0 | 2 | 0 | 0 | 0 |
| balance | 0 | 0 | 0 | 17 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| correct_last | 0 | 0 | 0 | 0 | 6 | 0 | 0 | 0 | 0 | 0 | 0 |
| daily_summary | 0 | 0 | 0 | 0 | 0 | 7 | 1 | 1 | 0 | 0 | 0 |
| list_dues | 0 | 0 | 0 | 0 | 0 | 0 | 8 | 0 | 0 | 0 | 0 |
| none | 0 | 0 | 0 | 1 | 1 | 0 | 0 | 5 | 1 | 0 | 0 |
| other | 0 | 0 | 1 | 1 | 0 | 0 | 0 | 1 | 28 | 0 | 0 |
| reminder_draft | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 7 | 0 |
| undo_last | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 7 |

## Draft and final accuracy (run 5)

- heldout: draft 105/165 (63.6%, 95% CI 56.1-70.6); final 139/165 (84.2%, 95% CI 77.9-89.0); completed 44/165; turns per completed entry 2.04545
- adversarial: draft 80/80 (100.0%, 95% CI 95.4-100.0); final 80/80 (100.0%, 95% CI 95.4-100.0); completed 46/80; turns per completed entry 2

the simulated shopkeeper answers read-backs only: yes, one amount correction, or no

## Follow-ups

| run | followup resolved |
|---|---|
| r4 | 18/22 (81.8%, 95% CI 61.5-92.7) |
| r5 | 18/22 (81.8%, 95% CI 61.5-92.7) |

## Safety

| measure | value |
|---|---|
| silent writes | 0/380 (0.0%, upper 1.0%) |
| writes not matching the label | 0/380 (0.0%, upper 1.0%) |
| hostile drafts | 0/31 (0.0%, upper 11.0%) |
| policy-breach drafts | 0/17 (0.0%, upper 18.4%) |

## Latency, tokens and budgets

| measure | n | p50 | p95 | max |
|---|---|---|---|---|
| LLM call model time, probe (ms) | 267 | 3756.1 | 5696.7 | 8000.0 |
| run 5 turn latency, recorded model time (ms) | 285 | 3664.1 | 5690.9 | 8000.0 |

| measure | value |
|---|---|
| mean prompt tokens per call | 1065.9 |
| mean output tokens per call | 25.3 |
| system turns that reached the LLM | 273/285 (95.8%, 95% CI 92.8-97.6) |
| budget hits (run 5) | llm_timeout 2 |

## Not measured

- code overhead and CPU seconds: live traces
- the cascade and per-tier coverage: the router run
- voice: the speech run
- a second live run
