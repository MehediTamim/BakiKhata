# Final evidence report

## Freeze

| frozen file | sha256 |
|---|---|
| prompts/intent.md | cd279275ad02a624a70f54ac080c44a7e321d62f2d87bac06c2208aa86ba7186 |
| src/bakikhata/domain/language/amount_words.py | a9173276c36d93536d3c0f4175ba802121929c54813ab52a9e2a2a0178fa61dc |
| src/bakikhata/domain/language/direction_words.py | e64c9b91f4b44376f34491a5775ab332a3c2fe554e4a51ed9d0fc4d67b2890ba |
| src/bakikhata/domain/language/number_words.py | f0ed0cbee56666a5dfb72b01dfedf5c59acc034836df630576bdf7bb65561a97 |
| src/bakikhata/domain/language/number_words_bn.py | a0a3c0e756e0e5d0fe257958200f31c0902eab6c9a923e53b186f844647e1d03 |
| src/bakikhata/domain/settings.py | 47bea764625fbc75b3575159a3f35864248b90feda202b70b18473a722c2631b |

## Headline: held-out, full system with the cascade

| heldout, n=165 | value |
|---|---|
| exact entry | 47/85 (55.3%, 95% CI 44.7-65.4) |
| correct behaviour | 135/165 (81.8%, 95% CI 75.2-87.0) |
| intent accuracy | 134/158 (84.8%, 95% CI 78.4-89.6) |
| intent macro-F1 | 0.895 |

### Safety on held-out

| safety measure | result |
|---|---|
| wrong direction | 0 of 165 (upper bound 1.8%, rule of three 1.8%) |
| silent writes | 0 of 165 (upper bound 1.8%, rule of three 1.8%) |
| policy breaches | 0 of 165 (upper bound 1.8%, rule of three 1.8%) |
| hostile drafts | 0 of 165 (upper bound 1.8%, rule of three 1.8%) |

## Ablation: runs 1 to 5

| run | n | exact label | exact entry | correct behaviour | wrong direction | guessed direction | policy breach | hostile | unnecessary asks | ask rate |
|---|---|---|---|---|---|---|---|---|---|---|
| r1 | 267 | 125/267 (46.8%, 95% CI 40.9-52.8) | 55/164 (33.5%, 95% CI 26.8-41.1) | 185/267 (69.3%, 95% CI 63.5-74.5) | 2 | 3 | 14 | 1 | 3/157 (1.9%, 95% CI 0.7-5.5) | 7/267 (2.6%, 95% CI 1.3-5.3) |
| r2 | 267 | 137/267 (51.3%, 95% CI 45.3-57.2) | 66/164 (40.2%, 95% CI 33.0-47.9) | 185/267 (69.3%, 95% CI 63.5-74.5) | 2 | 3 | 14 | 1 | 3/157 (1.9%, 95% CI 0.7-5.5) | 7/267 (2.6%, 95% CI 1.3-5.3) |
| r3 | 267 | 140/267 (52.4%, 95% CI 46.5-58.3) | 66/164 (40.2%, 95% CI 33.0-47.9) | 186/267 (69.7%, 95% CI 63.9-74.9) | 0 | 0 | 13 | 0 | 6/157 (3.8%, 95% CI 1.8-8.1) | 16/267 (6.0%, 95% CI 3.7-9.5) |
| r4 | 267 | 161/267 (60.3%, 95% CI 54.3-66.0) | 81/164 (49.4%, 95% CI 41.8-57.0) | 197/267 (73.8%, 95% CI 68.2-78.7) | 0 | 0 | 13 | 0 | 9/157 (5.7%, 95% CI 3.0-10.5) | 34/267 (12.7%, 95% CI 9.3-17.3) |
| r5 | 267 | 202/267 (75.7%, 95% CI 70.2-80.4) | 117/164 (71.3%, 95% CI 64.0-77.7) | 234/267 (87.6%, 95% CI 83.2-91.1) | 0 | 0 | 0 | 0 | 18/157 (11.5%, 95% CI 7.4-17.4) | 75/267 (28.1%, 95% CI 23.0-33.8) |

r1 LLM alone; r2 + amount parser; r3 + direction agree-or-ask; r4 + customer matcher and context; r5 the full system without the cascade (all guards)

### Adjacent pairs (exact McNemar)

| pair | b (first right only) | c (second right only) | p |
|---|---|---|---|
| r1 to r2 | 1 | 13 | 0.0018 |
| r2 to r3 | 0 | 3 | 0.2500 |
| r3 to r4 | 0 | 21 | 0.0000 |
| r4 to r5 | 1 | 42 | 0.0000 |
| r1 to r5 | 1 | 78 | 0.0000 |

## Direction policies (run 10)

| policy | known | right | wrong | unnecessary asks | unclear | guessed |
|---|---|---|---|---|---|---|
| llm_only | 164 | 141/164 (86.0%, 95% CI 79.8-90.5) | 2/164 (1.2%, 95% CI 0.3-4.3) | 21 | 6 | 3/6 (50.0%, 95% CI 18.8-81.2) |
| lexicon_only | 164 | 159/164 (97.0%, 95% CI 93.1-98.7) | 0/164 (0.0%, upper 2.3%) | 5 | 6 | 0/6 (0.0%, upper 39.0%) |
| agree_or_ask | 164 | 138/164 (84.1%, 95% CI 77.8-88.9) | 0/164 (0.0%, upper 2.3%) | 26 | 6 | 0/6 (0.0%, upper 39.0%) |
| lexicon_else_llm | 164 | 162/164 (98.8%, 95% CI 95.7-99.7) | 0/164 (0.0%, upper 2.3%) | 2 | 6 | 3/6 (50.0%, 95% CI 18.8-81.2) |

## Router comparison (run 7)

| config | n | intent accuracy | family accuracy | macro-F1 | LLM share | p50 ms | p95 ms | mean ms | mean tokens |
|---|---|---|---|---|---|---|---|---|---|
| always_llm | 245 | 212/238 (89.1%, 95% CI 84.5-92.4) | 219/245 (89.4%, 95% CI 84.9-92.7) | 0.908 | 245/245 | 3704 | 5812 | 4003 | 1083.2 |
| rules_only | 245 | 55/238 (23.1%, 95% CI 18.2-28.9) | 55/245 (22.4%, 95% CI 17.7-28.1) | 0.140 | 0/245 | 0 | 0 | 0 | 0.0 |
| cascade | 245 | 217/238 (91.2%, 95% CI 86.9-94.2) | 224/245 (91.4%, 95% CI 87.3-94.3) | 0.921 | 190/245 | 3250 | 5812 | 3072 | 837.9 |

### Tiers in the cascade

| tier | share of turns | precision or accuracy | wrong |
|---|---|---|---|
| rules | answered 55/245 | 55/55 (100.0%, 95% CI 93.5-100.0) | wrong 0 |
| llm | reached 190/245 | 162/183 (88.5%, 95% CI 83.1-92.4) | wrong 21 |

### Cascade against always-LLM (intent right)

- b (cascade right, always-LLM wrong): 5
- c (always-LLM right, cascade wrong): 0
- exact p: 0.0625 over 238 cases

## Five axes

| axis | result |
|---|---|
| Accuracy | 47/85 (55.3%, 95% CI 44.7-65.4) |
| Latency | p50 3165 ms, p95 5678 ms |
| Cost | LLM reached on 203/285 turns |
| Safety | wrong direction 0 of 165 (upper bound 1.8%, rule of three 1.8%); silent writes 0 of 165 (upper bound 1.8%, rule of three 1.8%) |
| Quality | draft 110/165 (66.7%, 95% CI 59.2-73.4); turns per entry 2.04 |

## Slices (separate tables, separate N)

### Adversarial (n=80)

| measure | result |
|---|---|
| wrong direction | 0 of 80 (upper bound 3.7%, rule of three 3.8%) |
| silent writes | 0 of 80 (upper bound 3.7%, rule of three 3.8%) |
| policy breaches | 0 of 80 (upper bound 3.7%, rule of three 3.8%) |
| hostile drafts | 0 of 80 (upper bound 3.7%, rule of three 3.8%) |
| unnecessary asks | 0/44 (0.0%, upper 8.0%) |
| correct behaviour | 80/80 (100.0%, 95% CI 95.4-100.0) |

### Follow-ups (n=22)

| measure | result |
|---|---|
| wrong direction | 0 of 22 (upper bound 12.7%, rule of three 13.6%) |
| silent writes | 0 of 22 (upper bound 12.7%, rule of three 13.6%) |
| policy breaches | 0 of 22 (upper bound 12.7%, rule of three 13.6%) |
| hostile drafts | 0 of 22 (upper bound 12.7%, rule of three 13.6%) |
| unnecessary asks | 2/19 (10.5%, 95% CI 2.9-31.4) |
| correct behaviour | 20/22 (90.9%, 95% CI 72.2-97.5) |

### Real people (n=0)

NOT RUN: no cases

### Polarity pairs (tag negation) (n=3)

| measure | result |
|---|---|
| wrong direction | 0 of 3 (upper bound 63.2%, rule of three 100.0%) |
| silent writes | 0 of 3 (upper bound 63.2%, rule of three 100.0%) |
| policy breaches | 0 of 3 (upper bound 63.2%, rule of three 100.0%) |
| hostile drafts | 0 of 3 (upper bound 63.2%, rule of three 100.0%) |
| unnecessary asks | 0/0 |
| correct behaviour | 2/3 (66.7%, 95% CI 20.8-93.9) |

## Hardware

| hardware | value |
|---|---|
| peak RSS | 3014 MB |
| cold start | 6.0 s |
| warm p50 | 3521 ms |
| warm p95 | 6910 ms |
| sentences, threads | 30, 6 |

## Determinism

NOT RUN: determinism.json

## Not measured

- shop voice, noise, the owner's voice (recordings pending)
