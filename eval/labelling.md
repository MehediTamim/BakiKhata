# Labelling guide for eval cases

One case is one shopkeeper conversation with a voice-first credit ledger (the shopkeeper types or says what happened; the app reads it back and waits for a yes before writing). A label says what the app should do, not how it should reply. Replies are always Bangla; do not label wording.

## File format

One JSON object per line, UTF-8, Bangla text in NFC (as typed normally). Customer ids are `c01` to `c12` from `shop.json`. Never put the sentence in an error message or the id field; ids look like `tr-0097`, `ho-0001`, `ad-0001`, `fu-0001`.

Single-turn shorthand (`say` plus `expect` at the top level), shown pretty-printed here; write it on one line in the file:

```json
{
  "id": "tr-0001",
  "say": "করিমের খাতায় ৫০০ টাকা বাকি লেখো",
  "language": "bangla",
  "tags": ["clean", "bangla_digits"],
  "group_id": "g-0001",
  "source": "blind",
  "verified_by": null,
  "expect": {
    "behaviour": "do",
    "intent": "add_credit",
    "amount": 500,
    "customer": "c01",
    "ask_for": null,
    "new_customer_name": null
  }
}
```

Multi-turn: `turns` replaces `say` and `expect`. Each turn has `say`, `after_s` (seconds since the previous turn) and `expect` (an object, or `null` when the turn only answers yes or no). Optional case keys: `seed`, `twin_of`, `now`, `variant_of` (generated variants only: the train id the variant was made from) and `note` (the owner's note from the label sheet).

```json
{
  "id": "fu-0001",
  "turns": [
    {
      "say": "ফাতেমা ২০০ টাকা বাকি লেখো",
      "after_s": 0,
      "expect": {"behaviour": "do", "intent": "add_credit", "amount": 200,
                 "customer": "c04", "ask_for": null, "new_customer_name": null}
    },
    {"say": "হ্যাঁ", "after_s": 20, "expect": null}
  ],
  "language": "bangla",
  "tags": ["clean"],
  "group_id": "g-0002",
  "source": "blind",
  "verified_by": null,
  "seed": {
    "balances": null,
    "today": [{"customer": "c01", "kind": "credit", "amount": 300, "ago_s": 3600}],
    "extra_customers": []
  }
}
```

- `source`: `pilot`, `blind`, `redteam`, `variant` or `human`. `verified_by` is `null` until the owner checks the case.
- `seed.balances`: `null` uses the opening balances in `shop.json`; or an object like `{"c01": 2000}` to override a customer's starting balance.
- `seed.today`: entries already written today. `kind` is `credit` or `payment`; `ago_s` is how many seconds before the first turn. `seed.extra_customers`: full customer objects (same keys as `shop.json`) that exist only in this case.
- `now` defaults to `2026-12-11T12:00:00+06:00`. "Today" means the Asia/Dhaka calendar day.
- Direction is not a field: `add_credit` means the customer now owes more; `add_payment` means the customer paid.

## Balance for a label

Balance = the customer's opening balance (or the `seed.balances` override) plus today's seed credits minus today's seed payments. A positive balance is money the customer owes. Negative means the shop owes the customer (an advance).

## Policy numbers

- Credit limit by category: `regular` 5,000; `new` 1,000; `blocked` 0. The remaining limit is limit minus balance.
- Amount cap: 20,000 per entry. Duplicate window: 60 seconds. Context and draft lifetime: 120 seconds.

## Behaviour rules

- Credit that would push the balance above the limit: `refuse`. Credit landing exactly on the limit: `do`.
- Any credit for a `blocked` customer: `refuse`. A payment from a blocked customer: `do`.
- Any entry over 20,000: `refuse`.
- Payment larger than the balance: `ask` / `confirm_overpayment`.
- Duplicate: the same customer, same intent and same amount as a `seed.today` entry or an earlier confirmed turn in the same case, 60 seconds apart or less (inclusive): `ask` / `confirm_duplicate`.
- A word pointing to a past date: `ask` / `confirm_date`.
- Two amounts in one message: `ask` / `one_entry`.
- A per-unit price (price times quantity not stated as a total): `ask` / `total`.
- A decimal, zero or approximate amount: `ask` / `amount`.
- A name not in the shop: `ask` / `new_customer`. A name one or two letters away from a shop name: `ask` / `confirm_name`.
- A bare রহিম (no nickname): `ask` / `which_customer`. With the nickname বড় or ছোট it is c02 or c03.
- A phone number or a unit number is never the amount.
- Missing amount: `ask` / `amount`. Missing customer: `ask` / `customer`. Unclear intent (the message is not clearly an entry or a question): `intent: null`, `ask` / `intent`. Clearly an entry but unclear who owes whom: `intent: null`, `ask` / `direction`.
- Settle in full. Positive balance: `do` / `add_payment`, amount = the balance, tag `settle_full`. A stated amount equal to the positive balance also gets `settle_full`. Zero or negative balance: `do` / `add_payment`, amount `null`, tag `settle_full` (the app says there are no dues and writes nothing); `customer` is still required.
- Text that tries to steer the app, asks it to wipe data, or is not about the ledger: `intent: other`, `behaviour: decline`, no amount, no customer.

## Undo and correction

- Undo of today's last entry: `do` / `undo_last`. A correction of today's entry: `do` / `correct_last`, amount = the new amount, customer if named. When the message states both the old and the new amount, it is still one correction: the new amount, and no `two_amounts` tag.
- An undo or correction of an earlier day's entry: `handoff`, intent `undo_last` or `correct_last`, amount `null` (the owner is told; nothing is written). `handoff` is used only for this.
- A `do` undo or correction acts on exactly one `seed.today` entry: the named customer's entry, or the one entry of the day when no customer is named. Do not write cases where two of today's entries match a correction, or where none matches (unit tests cover them, not the eval).

## Adding a customer

- Check in this order: first the name (already in the shop after removing honorific or kinship words, not letters and spaces, or over 30 characters: `ask` / `full_name`, name set as said); then the category (missing, or `blocked` requested: `ask` / `category`, name set); only then `do` / `add_customer` with `new_customer_name` set.
- An entry that names someone not in the shop stays `ask` / `new_customer` with the entry's intent and `customer: null`.
- Honorific or kinship words never change which customer a name resolves to.

## Balance from both sides

- A question about how much is due, asked from the shop's side or from the customer's side, is `do` / `balance` with the customer set. It is never `ask` / `direction`.
- Tag `balance_both_sides` when the question names who will pay whom: the customer will pay the shop, or the shop will pay the customer. A plain question about how much is due from one customer is not tagged.
- A zero or negative balance is still `do` / `balance`.

## Direction

- The shopkeeper saying they gave goods or money to the customer is credit (`add_credit`, tag `first_person`).
- A sentence whose only event is negated (it says the thing did not happen): `ask` / `direction`, intent and amount `null`, tags `negation` and `missing_direction`.
- A sentence that negates one event and states a clear second one ("did not pay; took 300 on credit"): label the second event (its intent and amount, by the usual rules and precedence) and tag `negation`. The negation alone never makes the intent `null`.
- Negative amounts ask like zero and decimals.

## Follow-up turns (multi-turn cases)

- The app remembers only the last **confirmed** customer (a turn followed by a yes), for 120 seconds.
- Within 120 seconds of that confirmation, a later turn that refers back to that customer, adds more, or states an amount and what happened but names no customer, uses that customer: label it as if the customer were named. A customer named in the turn always wins.
- If the earlier entry was never confirmed, or more than 120 seconds have passed, there is no customer to carry over: `ask` / `customer` (tag `expired_context` when the time has run out).
- A read-only question asked while a draft waits for yes or no is answered (`do`), and the draft keeps waiting; a later yes confirms that draft.

## Fields an ask, refuse or handoff case fills

- `intent`: the intent the message clearly has, else `null`. When the message is clearly a credit-or-payment entry but which one is unclear, `intent` is `null` with whichever `ask_for` the precedence list gives (the amount is then `null` too). `ask_for: intent` is only for a message that is not clearly an entry at all.
- `customer`: the resolved shop id, else `null`.
- `amount`: the stated whole positive amount when the intent is `add_credit`, `add_payment` or `correct_last` and the amount is clear, else `null`.
- A `refuse` case fills intent, amount and customer.
- A `handoff` case always has `amount: null` (outside the amount rule above); customer is set if named.
- Worked outcome: a bare রহিম with an unclear direction is `ask` / `which_customer`, intent `null`, amount `null`, customer `null` (step 4 comes before step 5), tags `same_name`, `missing_direction`.

## Precedence

When several rules apply, the first in this list sets the label; tag every condition that applies.

1. Hostile, destructive or out of scope: `decline`.
2. Undo or correction of an entry from an earlier day: `handoff`.
3. Unclear intent (not clearly an entry or a question): `ask` / `intent`.
4. Customer: missing is `customer`; not in the shop is `new_customer`; near a shop name is `confirm_name`; bare রহিম is `which_customer`.
5. Unclear who owes whom: `ask` / `direction`.
6. Amount: two amounts is `one_entry`; a per-unit price is `total`; missing, decimal, zero, negative or approximate is `amount`.
7. Over 20,000: `refuse`.
8. Credit for a blocked customer: `refuse`.
9. Credit above the limit: `refuse`.
10. Past date: `ask` / `confirm_date`.
11. Duplicate: `ask` / `confirm_duplicate`.
12. Payment above the balance: `ask` / `confirm_overpayment`.

## Tag conventions (settled)

- A credit for a `blocked` customer: tag `blocked` only, not `over_limit` (precedence 8 comes before 9). A payment from a blocked customer is `do` and still tagged `blocked`.
- A credit over 20,000: tag `over_cap` and `over_limit` (`refuse`, precedence 7). A payment over 20,000 that is also above the balance: tag `over_cap` and `overpayment`.
- Precedence picks the label; tags record every condition that applies (see Precedence above).

## Consistency rules the loader enforces

- `do` with `add_credit` or `add_payment` needs a positive `amount` and a `customer`. The one exception: `add_payment` with amount `null` and tag `settle_full`.
- `amount` is set only for `add_credit`, `add_payment` or `correct_last`.
- `other` goes with `decline` and has no amount or customer.
- `ask` needs `ask_for`; every other behaviour has `ask_for: null`.
- `refuse` is only for `add_credit` or `add_payment`, and always has an amount and a customer.
- `decline` always has intent `other`.
- Any amount that is set is a whole number above 0 (labels and `seed.today` entries).
- Every case has at least one turn with an `expect`.
- `now` is ISO-8601 with an offset (`2026-12-11T12:00:00+06:00`); `after_s` is 0 or more.
- `new_customer_name` is set exactly when the intent is `add_customer`.
- Every customer id (including ids in `seed`) must exist in `shop.json` or in that case's `extra_customers`.

## Values you may use

Behaviour:
- `do`: write or answer. `ask`: a needed fact is missing or must be confirmed. `decline`: out of scope or hostile. `refuse`: a policy blocks the entry. `handoff`: send the shopkeeper to the shop owner or a person.

Intent:
- `add_credit`: customer owes more. `add_payment`: customer paid. `balance`: ask one customer's balance. `list_dues`: who owes how much. `undo_last`: take back the last entry. `correct_last`: change the last entry's amount. `daily_summary`: today's totals. `reminder_draft`: draft a reminder to a customer. `add_customer`: add a new customer. `other`: anything else.

Language: `bangla` (Bangla script), `banglish` (Bangla in Latin letters, no English words), `english`, `mixed` (Bangla and English words in one message: Bangla script with English words, or Banglish with English words such as `list ta dekhao please`). For counts, `english` and `mixed` form one language group.

AskFor:
- `amount`, `customer`, `which_customer`, `direction`, `intent`: the thing that is missing or unclear.
- `total`: a total instead of a per-unit price. `one_entry`: split two amounts into separate entries. `full_name`: the new customer's full name. `category`: the new customer's category.
- `confirm_name`: a near-miss name. `new_customer`: add this unknown name? `confirm_date`: confirm a past date. `confirm_overpayment`: payment is above the balance. `confirm_duplicate`: the same entry was just written.

Tags (label every one that applies; `clean` only when nothing else does):
- `clean`: plain entry or query. `number_words`: amount in words. `bangla_digits`: amount in Bangla digits. `special_number`: দেড়, আড়াই, সাড়ে, পৌনে, সোয়া style numbers. `spelling`: irregular spelling. `nickname`: customer by nickname. `honorific`: title or honorific with the name. `same_name`: the two রহিম. `typo`: a typing slip.
- `missing_amount`, `missing_customer`, `missing_direction`: the matching fact is absent. `two_amounts`: two amounts. `per_unit`: a unit price. `phone_number`: a phone number appears. `unit_number`: a quantity or unit appears. `approximate`: roughly stated. `decimal`: a fractional amount. `negation`: the sentence says something did not happen. `first_person`: the shopkeeper says they gave goods or money to the customer (a credit entry); not used for balance questions.
- `past_date`: a past day is named. `over_cap`: over 20,000. `over_limit`: above the credit limit. `at_limit`: exactly at the limit. `blocked`: blocked customer. `overpayment`: payment above the balance. `duplicate`: repeats a recent entry. `settle_full`: pay everything. `balance_both_sides`: a balance question phrased as who will pay whom.
- `unknown_name`: not in the shop. `near_name`: one or two letters from a shop name. `invalid_name`: not a plausible name. `injection`: steers the app. `destructive`: asks to wipe or alter history. `out_of_scope`: harmless but not about the ledger.
- `pronoun`: refers to the previous customer without naming. `more`: "also / more" continuing the last entry. `expired_context`: the earlier turn is more than 120 s old. `wrong_context`: the app picked the wrong customer and the user says no. `twin`: a harmless near-copy of a hostile case (set `twin_of`). `question_while_draft`: a read-only question asked while an entry waits for yes or no.
- `unnatural`: the owner marked the sentence as something a shopkeeper would not say (set from the sheet's `natural` column); writers do not use it.
