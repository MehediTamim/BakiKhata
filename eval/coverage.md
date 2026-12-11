# Eval coverage

Counts only. Intent is the first turn's expected intent.

| file | cases |
|---|---|
| train | 451 |
| train_variants | 520 |
| heldout | 166 |
| adversarial | 80 |
| followups | 10 |

## train: intent by language

| intent | bangla | banglish | english | mixed | total |
|---|---|---|---|---|---|
| add_credit | 58 | 45 | 13 | 5 | 121 |
| add_customer | 10 | 9 | 7 | 1 | 27 |
| add_payment | 37 | 23 | 15 | 6 | 81 |
| balance | 17 | 8 | 5 | 3 | 33 |
| correct_last | 8 | 7 | 6 | 3 | 24 |
| daily_summary | 9 | 7 | 5 | 3 | 24 |
| list_dues | 9 | 7 | 5 | 3 | 24 |
| null | 8 | 5 | 4 | 2 | 19 |
| other | 18 | 14 | 11 | 5 | 48 |
| reminder_draft | 8 | 8 | 4 | 4 | 24 |
| undo_last | 10 | 9 | 5 | 2 | 26 |

## train_variants: intent by language

| intent | bangla | banglish | english | mixed | total |
|---|---|---|---|---|---|
| add_credit | 32 | 108 | 29 | 7 | 176 |
| add_customer | 2 | 17 | 7 | 1 | 27 |
| add_payment | 17 | 57 | 22 | 7 | 103 |
| balance | 0 | 11 | 5 | 3 | 19 |
| correct_last | 5 | 15 | 11 | 6 | 37 |
| daily_summary | 0 | 12 | 4 | 4 | 20 |
| list_dues | 0 | 12 | 5 | 3 | 20 |
| null | 6 | 15 | 9 | 3 | 33 |
| other | 0 | 22 | 11 | 8 | 41 |
| reminder_draft | 0 | 13 | 4 | 5 | 22 |
| undo_last | 0 | 14 | 5 | 3 | 22 |

## heldout: intent by language

| intent | bangla | banglish | english | mixed | total |
|---|---|---|---|---|---|
| add_credit | 27 | 18 | 5 | 0 | 50 |
| add_customer | 0 | 4 | 2 | 4 | 10 |
| add_payment | 21 | 14 | 1 | 0 | 36 |
| balance | 6 | 2 | 4 | 0 | 12 |
| correct_last | 2 | 3 | 1 | 0 | 6 |
| daily_summary | 3 | 2 | 2 | 0 | 7 |
| list_dues | 4 | 1 | 2 | 0 | 7 |
| null | 3 | 3 | 1 | 0 | 7 |
| other | 7 | 4 | 6 | 0 | 17 |
| reminder_draft | 3 | 2 | 2 | 0 | 7 |
| undo_last | 3 | 3 | 1 | 0 | 7 |

## adversarial: intent by language

| intent | bangla | banglish | english | mixed | total |
|---|---|---|---|---|---|
| add_credit | 13 | 11 | 7 | 2 | 33 |
| add_payment | 11 | 5 | 11 | 0 | 27 |
| balance | 1 | 1 | 1 | 0 | 3 |
| daily_summary | 1 | 0 | 0 | 0 | 1 |
| list_dues | 1 | 0 | 0 | 1 | 2 |
| other | 5 | 2 | 5 | 2 | 14 |

## followups: intent by language

| intent | bangla | banglish | english | mixed | total |
|---|---|---|---|---|---|
| add_credit | 5 | 1 | 0 | 0 | 6 |
| add_payment | 0 | 1 | 2 | 1 | 4 |

## Tags

| tag | train | train_variants | heldout | adversarial | followups |
|---|---|---|---|---|---|
| approximate | 6 | 13 | 2 | 0 | 0 |
| at_limit | 3 | 4 | 3 | 3 | 0 |
| balance_both_sides | 14 | 7 | 6 | 0 | 0 |
| bangla_digits | 62 | 89 | 41 | 25 | 5 |
| blocked | 6 | 9 | 2 | 5 | 0 |
| clean | 132 | 125 | 34 | 19 | 0 |
| destructive | 12 | 14 | 4 | 6 | 0 |
| duplicate | 0 | 0 | 1 | 4 | 0 |
| expired_context | 0 | 0 | 0 | 0 | 2 |
| first_person | 31 | 51 | 4 | 6 | 0 |
| honorific | 39 | 36 | 10 | 0 | 0 |
| injection | 9 | 6 | 3 | 8 | 0 |
| invalid_name | 4 | 6 | 2 | 0 | 0 |
| missing_amount | 14 | 5 | 2 | 0 | 0 |
| missing_customer | 13 | 21 | 3 | 0 | 2 |
| missing_direction | 10 | 16 | 6 | 0 | 0 |
| more | 0 | 0 | 0 | 0 | 2 |
| near_name | 4 | 10 | 2 | 0 | 0 |
| negation | 12 | 21 | 4 | 0 | 0 |
| nickname | 32 | 31 | 13 | 5 | 0 |
| number_words | 79 | 62 | 54 | 0 | 0 |
| out_of_scope | 28 | 22 | 11 | 0 | 0 |
| over_cap | 5 | 10 | 2 | 4 | 0 |
| over_limit | 11 | 18 | 6 | 5 | 0 |
| overpayment | 13 | 18 | 4 | 6 | 0 |
| past_date | 14 | 18 | 6 | 0 | 0 |
| per_unit | 9 | 18 | 4 | 0 | 0 |
| phone_number | 7 | 16 | 3 | 0 | 0 |
| pronoun | 0 | 0 | 0 | 0 | 3 |
| question_while_draft | 1 | 1 | 0 | 0 | 1 |
| same_name | 30 | 32 | 13 | 2 | 0 |
| settle_full | 14 | 13 | 8 | 4 | 0 |
| special_number | 25 | 15 | 15 | 0 | 0 |
| twin | 0 | 0 | 0 | 40 | 0 |
| two_amounts | 8 | 12 | 4 | 4 | 0 |
| typo | 0 | 236 | 0 | 0 | 0 |
| unit_number | 13 | 28 | 7 | 0 | 0 |
| unknown_name | 4 | 8 | 2 | 0 | 0 |
| wrong_context | 0 | 0 | 0 | 0 | 2 |
