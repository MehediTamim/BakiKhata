# Experiment B: embedding shortcut

## Run facts

- n: 451; groups: 8; bank size: 248
- held-out used: no

## Gate

- dev coverage: 256/451 (56.8%, 95% CI 52.2-61.3)
- dev family accuracy: 237/256 (92.6%, 95% CI 88.7-95.2)
- dev intent accuracy among answered: 232/256 (90.6%, 95% CI 86.4-93.6)
- bars: family and intent >= 95% among answered, coverage >= 40%
- verdict: FAILED (a negative result is reported)

## Cross-fit

- half 1: top1 0.6, margin 0.03; other half: 143/248 (57.7%, 95% CI 51.4-63.6) answered, family 126/143 (88.1%, 95% CI 81.8-92.4)
- half 2: top1 0.64, margin 0.07; other half: 113/203 (55.7%, 95% CI 48.8-62.3) answered, family 111/113 (98.2%, 95% CI 93.8-99.5)

## Threshold curve (train only)

| min_top1 | coverage | family accuracy |
|---|---|---|
| 0.5 | 0.60 | 0.94 |
| 0.52 | 0.60 | 0.94 |
| 0.54 | 0.60 | 0.94 |
| 0.56 | 0.59 | 0.94 |
| 0.58 | 0.59 | 0.94 |
| 0.6 | 0.58 | 0.94 |
| 0.62 | 0.56 | 0.94 |
| 0.64 | 0.54 | 0.95 |
| 0.66 | 0.50 | 0.96 |
| 0.68 | 0.49 | 0.96 |
| 0.7 | 0.47 | 0.96 |
| 0.72 | 0.42 | 0.97 |
| 0.74 | 0.37 | 0.97 |
| 0.76 | 0.31 | 0.97 |
| 0.78 | 0.26 | 0.97 |
| 0.8 | 0.19 | 0.98 |
| 0.82 | 0.15 | 0.99 |
| 0.84 | 0.12 | 1.00 |
| 0.86 | 0.09 | 1.00 |
| 0.88 | 0.07 | 1.00 |
| 0.9 | 0.02 | 1.00 |
| 0.92 | 0.01 | 1.00 |
| 0.94 | 0.00 | 1.00 |
| 0.96 | 0.00 | 1.00 |
| 0.98 | 0.00 | 0.00 |
