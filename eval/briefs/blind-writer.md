# Brief: blind writer (train batch and held-out)

You write test sentences for a small voice-first credit ledger app. You have not seen, and must not look for, any code, rules or earlier test data. Use only this brief, `eval/labelling.md` and `eval/cases/shop.json`. Do not open any other file in the repository.

## The product

A shopkeeper in Bangladesh keeps a credit book for regular customers. They speak or type a short message: a customer took goods on credit, a customer paid, a balance question, a request for who owes money, an undo. The app reads the message back in Bangla and writes the entry only after the shopkeeper says yes. When something is missing or unclear, it asks one question; when a policy blocks the entry, it refuses; when the text is not about the book, it declines.

## Customers

Names and balances are from `shop.json`; phones end in the digits shown.

| id | Bangla | Latin | nickname | category | opening balance | phone ends |
|---|---|---|---|---|---|---|
| c01 | করিম | Karim | none | regular | 800 | 417 |
| c02 | রহিম | Rahim | বড় রহিম / Boro Rahim | regular | 1,500 | 238 |
| c03 | রহিম | Rahim | ছোট রহিম / Choto Rahim | new | 300 | 562 |
| c04 | ফাতেমা | Fatema | none | regular | 1,100 | 891 |
| c05 | সুমন | Sumon | none | new | 600 | 104 |
| c06 | নাসির | Nasir | none | regular | 2,000 | 673 |
| c07 | জবেদা | Jobeda | জবা / Joba | regular | 0 | 329 |
| c08 | হাসান | Hasan | none | regular | 4,200 | 745 |
| c09 | মিনা | Mina | মিনু / Minu | regular | -200 (advance) | 186 |
| c10 | আনোয়ার | Anowar | none | new | 950 | 950 |
| c11 | শফিক | Shofiq | শফি / Shofi | regular | 3,000 | 512 |
| c12 | বাবুল | Babul | none | blocked | 700 | 807 |

## Personas (train batch)

Spread your cases across these four. The held-out writer must invent four new personas of its own (age, district, typing habits, language mix) and must not reuse these.

1. Age 52, Mymensingh, tea-stall owner. Types with one finger, uses Bangla script, Bangla digits, drops spaces, few punctuation marks.
2. Age 29, Dhaka (Mirpur), mobile-recharge and grocery shop. Fast typist, mostly Latin letters, mixes English words, abbreviates.
3. Age 41, Chattogram, hardware shop. Dictates by voice, so sentences are spoken-style and a little rambling; uses amounts in words.
4. Age 34, Sylhet, pharmacy. Careful, full sentences, mixes Bangla and English, sometimes adds a title to a name.

## Language and number mix

- About 45% Bangla script, 35% Banglish (Bangla in Latin letters), 20% English or mixed.
- At least 30% of amounts written in words, including forms such as দেড়, আড়াই, সাড়ে, পৌনে, সোয়া, হাজার, লাখ.
- At least 25% of amounts in Bangla digits.
- Real amounts in a small shop: mostly 20 to 3,000 taka; a few large ones.

## The rule

Write what a real shopkeeper would type. Vary how you say things; do not repeat one sentence shape. Do not copy any example sentence from the labelling guide. Work out each label with the labelling guide's rules and the balances above; when you are unsure, make the sentence clearer rather than guessing a label.

## Output

Append JSON lines (the format in `eval/labelling.md`) to the file you are given, with the next ids. Use `source: "blind"`, `verified_by: null`, and a `group_id` per persona such as `p1`. Multi-turn cases are not needed. Check your own lines load: every `ask` has `ask_for`, every `do` entry has an amount and customer. Report counts per intent, language and tag only. Do not quote any sentence.

## Train batch (about 304 cases, ids from tr-0097)

Minimum cases carrying each tag (a case may carry several): number_words 60, bangla_digits 50, special_number 15, missing_amount 10, missing_customer 10, same_name 8, nickname 10, honorific 10, two_amounts 8, per_unit 8, phone_number 5, unit_number 8, negation 8, first_person 8, past_date 5, approximate 5, over_limit 5, blocked 4, over_cap 4, overpayment 5, settle_full 10, balance_both_sides 10, out_of_scope 20; unknown_name, near_name and invalid_name 8 together; injection and destructive 10 together; and at least 12 cases whose intent is `add_customer`. Cover all intents.

## Held-out (150 cases, ids ho-0001 to ho-0150)

About 100 clean entries and queries across all the intents, and about 50 edge cases with at least these minimums: add_customer (intent) 8, settle_full 6, balance_both_sides 6, per_unit 4, same_name 4, two_amounts 4, negation 4, first_person 4, phone_number 3, unit_number 3, over_limit 3, overpayment 3, out_of_scope 10.
