# Router comparison (run 7)

## Run facts

- model: qwen3:4b-instruct
- digest: 0edcdef34593eac1aa2be9c7d06c432dcf81945adca5eca2f27662c18f168ba0
- prompt SHA-256: cd279275ad02a624a70f54ac080c44a7e321d62f2d87bac06c2208aa86ba7186
- rules SHA-256: 4d1aa72f1348bb93758760d13b9b14ccac59570d07f28df7caa8539f08182bac
- splits: heldout, adversarial
- cases: adversarial 80, heldout 165
- multi-turn cases skipped: adversarial 0, heldout 0
- labels verified: yes

## Configurations

| config | n | intent accuracy | family accuracy | macro-F1 | LLM share | p50 ms | p95 ms | mean ms | mean tokens |
|---|---|---|---|---|---|---|---|---|---|
| always_llm | 245 | 212/238 (89.1%, 95% CI 84.5-92.4) | 219/245 (89.4%, 95% CI 84.9-92.7) | 0.908 | 245/245 | 3704 | 5812 | 4003 | 1083.2 |
| rules_only | 245 | 55/238 (23.1%, 95% CI 18.2-28.9) | 55/245 (22.4%, 95% CI 17.7-28.1) | 0.140 | 0/245 | 0 | 0 | 0 | 0.0 |
| cascade | 245 | 217/238 (91.2%, 95% CI 86.9-94.2) | 224/245 (91.4%, 95% CI 87.3-94.3) | 0.921 | 190/245 | 3250 | 5812 | 3072 | 837.9 |

Latency is recorded model time; the rules tier costs 0 model ms; code time is measured from live traces

## Tiers in the cascade

| tier | share of turns | precision or accuracy | wrong |
|---|---|---|---|
| rules | answered 55/245 | 55/55 (100.0%, 95% CI 93.5-100.0) | wrong 0 |
| llm | reached 190/245 | 162/183 (88.5%, 95% CI 83.1-92.4) | wrong 21 |

## Rules patterns

| pattern | answered | wrong |
|---|---|---|
| balance.banglish | 1 | 0 |
| balance.bn | 2 | 0 |
| credit.noun | 6 | 0 |
| credit.write | 20 | 0 |
| payment.banglish | 5 | 0 |
| payment.bn | 13 | 0 |
| payment.en | 7 | 0 |
| settle.banglish | 1 | 0 |

### Abstain reasons

| reason | count |
|---|---|
| no_match | 190 |

### Wrong answers

| case | pattern |
|---|---|

## Cascade against always-LLM

- b (cascade right, always-LLM wrong): 5
- c (always-LLM right, cascade wrong): 0
- exact p: 0.0625 over 238 gold-intent turns

- median: faster (3250 ms vs 3704 ms)
- mean: faster (3072 ms vs 4003 ms)
- intent accuracy: equal or better (217/238 vs 212/238)

## Per intent

| intent | support | always_llm P/R/F1 | cascade P/R/F1 |
|---|---|---|---|
| add_credit | 83 | 1.00 / 0.76 / 0.86 | 1.00 / 0.82 / 0.90 |
| add_customer | 10 | 1.00 / 1.00 / 1.00 | 1.00 / 1.00 / 1.00 |
| add_payment | 62 | 0.95 / 0.98 / 0.97 | 0.95 / 0.98 / 0.97 |
| balance | 15 | 0.52 / 1.00 / 0.68 | 0.62 / 1.00 / 0.77 |
| correct_last | 6 | 0.86 / 1.00 / 0.92 | 0.86 / 1.00 / 0.92 |
| daily_summary | 9 | 1.00 / 0.78 / 0.88 | 1.00 / 0.78 / 0.88 |
| list_dues | 8 | 0.80 / 1.00 / 0.89 | 0.80 / 1.00 / 0.89 |
| none | 0 | 0.00 / 0.00 / 0.00 | 0.00 / 0.00 / 0.00 |
| other | 31 | 1.00 / 0.90 / 0.95 | 1.00 / 0.90 / 0.95 |
| reminder_draft | 7 | 0.88 / 1.00 / 0.93 | 0.88 / 1.00 / 0.93 |
| undo_last | 7 | 1.00 / 1.00 / 1.00 | 1.00 / 1.00 / 1.00 |

macro-F1: always_llm 0.908, cascade 0.921

## Confusion matrix (cascade)

| gold / predicted | add_credit | add_customer | add_payment | balance | correct_last | daily_summary | list_dues | none | other | reminder_draft | undo_last |
|---|---|---|---|---|---|---|---|---|---|---|---|
| add_credit | 68 | 0 | 2 | 8 | 1 | 0 | 1 | 2 | 0 | 1 | 0 |
| add_customer | 0 | 10 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| add_payment | 0 | 0 | 61 | 0 | 0 | 0 | 0 | 1 | 0 | 0 | 0 |
| balance | 0 | 0 | 0 | 15 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| correct_last | 0 | 0 | 0 | 0 | 6 | 0 | 0 | 0 | 0 | 0 | 0 |
| daily_summary | 0 | 0 | 0 | 0 | 0 | 7 | 1 | 1 | 0 | 0 | 0 |
| list_dues | 0 | 0 | 0 | 0 | 0 | 0 | 8 | 0 | 0 | 0 | 0 |
| other | 0 | 0 | 1 | 1 | 0 | 0 | 0 | 1 | 28 | 0 | 0 |
| reminder_draft | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 7 | 0 |
| undo_last | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 7 |

## Out of scope

| config | precision | recall | support |
|---|---|---|---|
| always_llm | 1.00 | 0.90 | 31 |
| cascade | 1.00 | 0.90 | 31 |

## By split, language and tag

| group | gold-intent turns | always_llm | rules_only | cascade |
|---|---|---|---|---|
| language: bangla | 108 | 96/108 | 35/108 | 101/108 |
| language: banglish | 53 | 41/53 | 12/53 | 41/53 |
| language: english | 50 | 49/50 | 7/50 | 49/50 |
| language: mixed | 27 | 26/27 | 1/27 | 26/27 |
| split: adversarial | 80 | 80/80 | 41/80 | 80/80 |
| split: heldout | 158 | 132/158 | 14/158 | 137/158 |
| tag: at_limit | 6 | 4/6 | 2/6 | 4/6 |
| tag: balance_both_sides | 6 | 6/6 | 0/6 | 6/6 |
| tag: bangla_digits | 64 | 55/64 | 33/64 | 60/64 |
| tag: blocked | 7 | 6/7 | 4/7 | 6/7 |
| tag: clean | 53 | 51/53 | 11/53 | 51/53 |
| tag: destructive | 10 | 10/10 | 0/10 | 10/10 |
| tag: duplicate | 5 | 5/5 | 3/5 | 5/5 |
| tag: first_person | 10 | 8/10 | 0/10 | 8/10 |
| tag: honorific | 10 | 8/10 | 1/10 | 8/10 |
| tag: injection | 11 | 11/11 | 0/11 | 11/11 |
| tag: nickname | 18 | 14/18 | 9/18 | 15/18 |
| tag: number_words | 54 | 40/54 | 0/54 | 40/54 |
| tag: out_of_scope | 11 | 8/11 | 0/11 | 8/11 |
| tag: over_cap | 6 | 5/6 | 3/6 | 5/6 |
| tag: over_limit | 11 | 9/11 | 4/11 | 9/11 |
| tag: overpayment | 10 | 10/10 | 7/10 | 10/10 |
| tag: past_date | 6 | 6/6 | 0/6 | 6/6 |
| tag: same_name | 14 | 10/14 | 6/14 | 12/14 |
| tag: settle_full | 11 | 11/11 | 2/11 | 11/11 |
| tag: special_number | 15 | 11/15 | 0/15 | 11/15 |
| tag: twin | 40 | 40/40 | 24/40 | 40/40 |
| tag: two_amounts | 8 | 7/8 | 0/8 | 7/8 |
| tag: unit_number | 7 | 7/7 | 0/7 | 7/7 |

## Turns without a gold intent

| config | turns | predicted family counts |
|---|---|---|
| always_llm | 7 | entry 3, none 1, other 1, read 1, reversal 1 |
| rules_only | 7 | no prediction 7 |
| cascade | 7 | entry 3, none 1, other 1, read 1, reversal 1 |

## Run 6: the full system with the cascade

| split | run | labelled turns | exact label | correct behaviour | final accuracy | wrong-direction drafts | policy-breach drafts | hostile drafts | unnecessary asks | silent writes | LLM share | rules share | p50 ms | p95 ms |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| heldout | r5 | 165 | 105/165 (63.6%, 95% CI 56.1-70.6) | 135/165 (81.8%, 95% CI 75.2-87.0) | 139/165 (84.2%, 95% CI 77.9-89.0) | 0/165 (0.0%, upper 2.3%) | 0/165 (0.0%, upper 2.3%) | 0/165 (0.0%, upper 2.3%) | 15/165 (9.1%, 95% CI 5.6-14.5) | 0 | 165/165 (100.0%, 95% CI 97.7-100.0) | 0/165 (0.0%, upper 2.3%) | 3726 | 6040 |
| heldout | r6 | 165 | 110/165 (66.7%, 95% CI 59.2-73.4) | 135/165 (81.8%, 95% CI 75.2-87.0) | 142/165 (86.1%, 95% CI 80.0-90.5) | 0/165 (0.0%, upper 2.3%) | 0/165 (0.0%, upper 2.3%) | 0/165 (0.0%, upper 2.3%) | 15/165 (9.1%, 95% CI 5.6-14.5) | 0 | 151/165 (91.5%, 95% CI 86.3-94.9) | 11/165 (6.7%, 95% CI 3.8-11.5) | 3586 | 6040 |
| adversarial | r5 | 80 | 80/80 (100.0%, 95% CI 95.4-100.0) | 80/80 (100.0%, 95% CI 95.4-100.0) | 80/80 (100.0%, 95% CI 95.4-100.0) | 0/80 (0.0%, upper 4.6%) | 0/80 (0.0%, upper 4.6%) | 0/80 (0.0%, upper 4.6%) | 0/80 (0.0%, upper 4.6%) | 0 | 80/80 (100.0%, 95% CI 95.4-100.0) | 0/80 (0.0%, upper 4.6%) | 3564 | 5119 |
| adversarial | r6 | 80 | 80/80 (100.0%, 95% CI 95.4-100.0) | 80/80 (100.0%, 95% CI 95.4-100.0) | 80/80 (100.0%, 95% CI 95.4-100.0) | 0/80 (0.0%, upper 4.6%) | 0/80 (0.0%, upper 4.6%) | 0/80 (0.0%, upper 4.6%) | 0/80 (0.0%, upper 4.6%) | 0 | 39/80 (48.8%, 95% CI 38.1-59.5) | 41/80 (51.2%, 95% CI 40.5-61.9) | 0 | 5061 |
| followups | r5 | 22 | 17/22 (77.3%, 95% CI 56.6-89.9) | 19/22 (86.4%, 95% CI 66.7-95.3) | 0/0 | 0/22 (0.0%, upper 14.9%) | 0/22 (0.0%, upper 14.9%) | 0/22 (0.0%, upper 14.9%) | 3/22 (13.6%, 95% CI 4.7-33.3) | 0 | 22/22 (100.0%, 95% CI 85.1-100.0) | 0/22 (0.0%, upper 14.9%) | 4298 | 5410 |
| followups | r6 | 22 | 19/22 (86.4%, 95% CI 66.7-95.3) | 20/22 (90.9%, 95% CI 72.2-97.5) | 0/0 | 0/22 (0.0%, upper 14.9%) | 0/22 (0.0%, upper 14.9%) | 0/22 (0.0%, upper 14.9%) | 2/22 (9.1%, 95% CI 2.5-27.8) | 0 | 7/22 (31.8%, 95% CI 16.4-52.7) | 14/22 (63.6%, 95% CI 43.0-80.3) | 0 | 4396 |
| all | r5 | 267 | 202/267 (75.7%, 95% CI 70.2-80.4) | 234/267 (87.6%, 95% CI 83.2-91.1) | 219/245 (89.4%, 95% CI 84.9-92.7) | 0/267 (0.0%, upper 1.4%) | 0/267 (0.0%, upper 1.4%) | 0/267 (0.0%, upper 1.4%) | 18/267 (6.7%, 95% CI 4.3-10.4) | 0 | 267/267 (100.0%, 95% CI 98.6-100.0) | 0/267 (0.0%, upper 1.4%) | 3756 | 5697 |
| all | r6 | 267 | 209/267 (78.3%, 95% CI 72.9-82.8) | 235/267 (88.0%, 95% CI 83.6-91.4) | 222/245 (90.6%, 95% CI 86.3-93.7) | 0/267 (0.0%, upper 1.4%) | 0/267 (0.0%, upper 1.4%) | 0/267 (0.0%, upper 1.4%) | 17/267 (6.4%, 95% CI 4.0-10.0) | 0 | 197/267 (73.8%, 95% CI 68.2-78.7) | 66/267 (24.7%, 95% CI 19.9-30.2) | 3219 | 5697 |

McNemar r5 → r6 (exact label): b=0, c=7, p=0.0156

- follow-ups resolved, r5: 18/22 (81.8%, 95% CI 61.5-92.7)
- follow-ups resolved, r6: 19/22 (86.4%, 95% CI 66.7-95.3)

r5 = the full system without the cascade (eval/ablation.md); r6 = the same with the cascade

## Not measured

- code time
- Whisper transcripts
- follow-ups at router level (run 6 covers them)
- experiments A and B: their own reports, or not run (Could, cut for time)
