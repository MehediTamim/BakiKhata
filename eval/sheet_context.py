"""Read-only context cells for the label sheet: who the customer is, their balance, the seed.
Balance follows labelling.md: opening (or seed override) plus today's credits minus payments."""

from eval.schema import DEFAULT_NOW, Case, Customer


def _customers(case: Case, shop: tuple[Customer, ...]) -> dict[str, Customer]:
    return {c.id: c for c in (*shop, *case.seed.extra_customers)}


def customer_name(customer_id: str | None, case: Case, shop: tuple[Customer, ...]) -> str:
    """The nickname when there is one (it tells the two রহিম apart), else the name."""
    found = _customers(case, shop).get(customer_id or "")
    return "" if found is None else found.nickname_bn or found.name_bn


def balance(customer_id: str | None, case: Case, shop: tuple[Customer, ...]) -> str:
    """Balance before the case's first turn; earlier turns of the same case are not added."""
    found = _customers(case, shop).get(customer_id or "")
    if found is None:
        return ""
    start = (case.seed.balances or {}).get(found.id, found.opening_balance)
    sign = {"credit": 1, "payment": -1}
    moved = sum(sign[e.kind] * e.amount for e in case.seed.today if e.customer == found.id)
    return str(start + moved)


def context(case: Case) -> str:
    """A short seed summary, e.g. `start c04 2000; c04 credit 300 -45s`; empty for no seed."""
    parts = [f"start {cid} {value}" for cid, value in (case.seed.balances or {}).items()]
    parts += [f"{e.customer} {e.kind} {e.amount} -{e.ago_s}s" for e in case.seed.today]
    parts += [
        f"extra {c.id} {c.name_bn} {c.category} {c.opening_balance}"
        for c in case.seed.extra_customers
    ]
    if case.now != DEFAULT_NOW:
        parts.append(f"now {case.now}")
    return "; ".join(parts)
