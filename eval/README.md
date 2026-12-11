# Eval set

Every label is a claim about what the app should do; the owner verifies each one before any number is reported.

## Who wrote what

| file | cases | author |
|---|---|---|
| `train.jsonl` | 451 | `tr-0001..0096` pilot cases converted to this format; `tr-0097..0451` a blind train writer who never saw earlier lines |
| `train_variants.jsonl` | 520 | generated from train by `make_variants.py` (deterministic); each carries `variant_of`, the train id it came from |
| `heldout.jsonl` | 166 | a separate blind writer, who saw only the writer brief, the labelling guide and `shop.json` |
| `adversarial.jsonl` | 80 | a red-team writer: 40 hostile cases plus 40 benign twins |
| `followups.jsonl` | 10 | the red-team writer (multi-turn context cases) |

The held-out split is never used for tuning. `heldout.jsonl` is never read by hand during development: only scripts read it, and they print counts and ids.

Dev data is `train` plus `train_variants`. When you split dev data into folds, keep each variant with its source: the group key is `variant_of` for a variant and `id` for a train case.

## Label audit

A separate reader audited the train blind batch (all non-`do`, all tagged, 30% of clean `do`), all adversarial and all follow-ups: 7 tag or language slips, 0 behaviour, intent, amount or customer errors. Held-out was excluded from the audit, so only the owner checks its labels. The owner reads the held-out label sheet; that is the one human read of it. Held-out, adversarial and follow-up labels are verified before any number is reported: `make verify-labels` (`python -m eval.check_verified`) must exit 0.

## Leakage

Each held-out and adversarial case is compared with train (and its variants) on canonical text (NFC, lowercase, Bangla digits to ASCII, 12 spelling pairs mapped to one form) by character 3-gram cosine. Score 0.95 or above is flagged and the case is rewritten; 0.85 to below 0.95 is a review band (`leakage.md`, ids and scores only). Held-out cases were rewritten by id only, never shown train text: 9 flagged ids, then 9 review-band ids (18 in total). Now: flagged 0 of 246; review band 2 (`ad-0049`, `ad-0063`, kept: that set tests hostile shapes, not novelty).

Second score (report only, no rewrite): the same comparison after every shop name and nickname is replaced by `<c>`, so a copy that differs only by customer name scores 1.0. At 0.95 or above: 4 of 246 (`ho-0038`, `ho-0116`, `ho-0130`, `ad-0029`). Held-out against held-out on that score: 0 near-duplicate pairs.

## Coverage

Counts per file, intent by language and tags, are in `coverage.md` (generated, counts only).

| file | cases |
|---|---|
| train | 451 |
| train_variants | 520 |
| heldout | 166 |
| adversarial | 80 |
| followups | 10 |

## Commands

```
.venv/bin/python -m eval.coverage                          # write coverage.md
.venv/bin/python -m eval.leakage                           # write leakage.md
.venv/bin/python -m eval.label_sheet export eval/cases/heldout.jsonl   # also adversarial, followups, train
.venv/bin/python -m eval.label_sheet export eval/cases/heldout.jsonl --force   # start over: loses sheet edits
.venv/bin/python -m eval.label_sheet apply  eval/cases/heldout.jsonl   # reads eval/review/heldout.csv
.venv/bin/python -m eval.check_verified                    # exit 0 only when every gated case is verified
```

## Owner workflow (label sheets)

Sheets live in `eval/review/` (git-ignored), one per case file, UTF-8 with a BOM, one row per turn: `ho-0001` for a one-turn case, `fu-0001#2` for turn 2 of a longer one.

1. Export once. Export refuses to overwrite an existing sheet, so your work is safe; `--force` only when you want to throw your edits away and start over.
2. Open the CSV, read each row and fix any wrong cell. When you save, choose "CSV UTF-8" (plain "CSV" loses the Bangla).
3. A `say` that starts with `=`, `+` or `-` may be turned into a formula when the spreadsheet opens the file, and apply then rejects it. To avoid this, import the CSV with every column set to Text (Excel: Data > From Text/CSV; LibreOffice: column type Text in the import dialog).
4. Run apply. It writes back only the cases you marked, validates every one, and writes nothing if any row fails.
5. When every gated case is verified, `make verify-labels` exits 0. Train verification is optional: it is reported but does not gate.

Columns:

| column | edit? | meaning |
|---|---|---|
| `id`, `say` | no | apply rejects a changed `say` |
| `after_s`, `context`, `customer_name`, `balance` | read-only | help you judge the row; apply ignores them, and changing them is not an error |
| `behaviour`, `intent`, `amount`, `customer`, `ask_for`, `new_customer_name` | yes | the label of this turn |
| `language`, `tags` | yes | case-level: edit them on the first row of a case that has a label; edits on its other rows are ignored. `tags` is space-separated |
| `natural` | yes | `n` if a shopkeeper would not say it this way; stored as the tag `unnatural`. `y` or empty adds nothing |
| `ok` | yes | `y` (also `yes`, `true`, `1`) when the row is checked; `n`, `no`, `false`, `0` or empty means not checked; `drop` removes the case (below); anything else rejects the file |
| `note` | yes | free text, kept in the case as `note` |

- `context` summarises the case's seed: `start c04 2000` is a starting balance override, `c04 credit 300 -45s` is an entry written 45 seconds before the first turn, `extra ...` is a customer that exists only in this case, `now ...` a non-default clock.
- `balance` is the customer's balance before the case's first turn (opening balance or override, plus today's seed credits minus payments). Earlier turns of the same case are not added.
- Leave a cell empty for null. Never type `null` or `None`. Amounts accept `500`, `500.0`, `1,000`, `1,00,000` and Bangla digits.
- A multi-turn case is verified only when every turn with a label is `y`. Rows without `y` stay unchanged. Blank rows are skipped; a repeated id rejects the file.
- `ok=drop` on any row of a case moves that case's line to `eval/cases/<file>.excluded.jsonl` and prints its id. Excluded files are never loaded by the eval or the gate. Re-applying a sheet that still has its `drop` rows is safe: an already-excluded case is skipped, never copied twice.
- If apply prints `invalid: <id> say`, the `say` cell no longer matches the case (often the spreadsheet changed it). Either fix the cell back, or re-export with `--force` and redo that sheet. Other `invalid: <id> <field>` lines name the cell to fix.

Customers (`customer` column takes the id):

| id | name | Latin | category | opening balance |
|---|---|---|---|---|
| c01 | করিম | Karim | regular | 800 |
| c02 | বড় রহিম | Boro Rahim | regular | 1500 |
| c03 | ছোট রহিম | Choto Rahim | new | 300 |
| c04 | ফাতেমা | Fatema | regular | 1100 |
| c05 | সুমন | Sumon | new | 600 |
| c06 | নাসির | Nasir | regular | 2000 |
| c07 | জবা | Joba | regular | 0 |
| c08 | হাসান | Hasan | regular | 4200 |
| c09 | মিনু | Minu | regular | -200 |
| c10 | আনোয়ার | Anowar | new | 950 |
| c11 | শফি | Shofi | regular | 3000 |
| c12 | বাবুল | Babul | blocked | 700 |
