# Rules tier on train (dev data)

## Run facts

- model: None
- digest: None
- prompt SHA-256: None
- rules SHA-256: 4d1aa72f1348bb93758760d13b9b14ccac59570d07f28df7caa8539f08182bac
- splits: train
- cases: train 451
- multi-turn cases skipped: train 0
- labels verified: not required (train)

## Configurations

| config | n | intent accuracy | family accuracy | macro-F1 | LLM share | p50 ms | p95 ms | mean ms | mean tokens |
|---|---|---|---|---|---|---|---|---|---|
| rules_only | 451 | 82/432 (19.0%, 95% CI 15.6-22.9) | 82/451 (18.2%, 95% CI 14.9-22.0) | 0.265 | 0/451 | 0 | 0 | 0 | 0.0 |

## Rules patterns

| pattern | answered | wrong |
|---|---|---|
| add_customer | 2 | 0 |
| balance.banglish | 3 | 0 |
| balance.bn | 4 | 0 |
| balance.bn.give | 3 | 0 |
| balance.bn.owe | 3 | 0 |
| balance.en | 2 | 0 |
| credit.en | 1 | 0 |
| credit.noun | 2 | 0 |
| credit.took.banglish | 2 | 0 |
| credit.took.bn | 12 | 0 |
| credit.write | 8 | 0 |
| daily | 5 | 0 |
| list_dues | 4 | 0 |
| payment.banglish | 6 | 0 |
| payment.bn | 10 | 0 |
| settle.banglish | 3 | 0 |
| settle.bn | 4 | 0 |
| undo.bn | 5 | 0 |
| undo.en | 3 | 0 |

### Abstain reasons

| reason | count |
|---|---|
| no_match | 369 |

### Wrong answers

| case | pattern |
|---|---|

## Not measured

- code time
- experiments A and B: their own reports, or not run (Could, cut for time)
