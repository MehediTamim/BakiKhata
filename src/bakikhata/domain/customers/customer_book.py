"""The shop's customers and strict matching of spoken names against them.
A name matches only as a whole token or a known form plus a case suffix; anything looser asks."""

from dataclasses import dataclass

from bakikhata.domain.customers.customer import Customer, CustomerId
from bakikhata.domain.customers.honorifics import fold, strip_honorifics

# Longest first. A suffix is only stripped when the rest is a known form, so
# "করিমগঞ্জ" (a place) never reaches a customer.
_SUFFIXES = ("ের", "এর", "কে", "রে", "er", "ke", "re", "র", "ে", "r")
_MIN_NEAR_LEN = 3
_MIN_SHORT_SUFFIX_STEM = 4
_BANGLA_VOWEL_SIGNS = range(0x09BE, 0x09CD)
_BANGLA_VOWELS = range(0x0985, 0x0995)
_GENITIVE_R = ("r", "র")

Tokens = tuple[str, ...]
Index = dict[Tokens, list[Customer]]


@dataclass(frozen=True, slots=True)
class Found:
    customer: Customer


@dataclass(frozen=True, slots=True)
class NotFound:
    pass


@dataclass(frozen=True, slots=True)
class Ambiguous:
    candidates: tuple[Customer, ...]


@dataclass(frozen=True, slots=True)
class DuplicateName:
    existing: Customer


CustomerMatch = Found | NotFound | Ambiguous


def _form_tokens(form: str) -> Tokens:
    return tuple(strip_honorifics(form).split()) or tuple(fold(form).split())


def _forms(customer: Customer) -> tuple[Tokens, ...]:
    raw = (customer.name.value, *customer.spellings)
    if customer.nickname:
        raw = (*raw, customer.nickname)
    return tuple(tokens for tokens in map(_form_tokens, raw) if tokens)


def _index(customers: tuple[Customer, ...]) -> Index:
    index: Index = {}
    for customer in customers:
        for tokens in _forms(customer):
            owners = index.setdefault(tokens, [])
            if customer not in owners:
                owners.append(customer)
    return index


def _ends_in_vowel(stem: str) -> bool:
    last = stem[-1]
    return last in "aeiou" or ord(last) in _BANGLA_VOWEL_SIGNS or ord(last) in _BANGLA_VOWELS


def _can_strip(stem: str, suffix: str) -> bool:
    """One-letter suffixes are strict: on short stems they turn other words into names."""
    if suffix in _GENITIVE_R:
        return len(stem) >= _MIN_SHORT_SUFFIX_STEM and _ends_in_vowel(stem)
    if suffix == "ে":
        return len(stem) >= _MIN_SHORT_SUFFIX_STEM
    return True


def _stems(token: str) -> Tokens:
    return tuple(
        token[: -len(s)]
        for s in _SUFFIXES
        if token.endswith(s) and len(token) > len(s) and _can_strip(token[: -len(s)], s)
    )


def _owners(index: Index, span: Tokens) -> list[Customer]:
    """Customers whose form is the span, exactly or with a case suffix on its last token."""
    if exact := index.get(span):
        return exact
    found: dict[CustomerId, Customer] = {}
    for stem in _stems(span[-1]):
        for customer in index.get((*span[:-1], stem), ()):
            found[customer.id] = customer
    return list(found.values())


def _one_edit_apart(a: str, b: str) -> bool:
    """Levenshtein distance exactly 1 over code points: one substitution, insertion or deletion."""
    if a == b or abs(len(a) - len(b)) > 1:
        return False
    if len(a) < len(b):
        a, b = b, a
    first = next((i for i, (x, y) in enumerate(zip(a, b, strict=False)) if x != y), len(b))
    return a[first + 1 :] == b[first + (len(a) == len(b)) :]


@dataclass(frozen=True, slots=True)
class CustomerBook:
    customers: tuple[Customer, ...]

    def get(self, customer_id: CustomerId) -> Customer:
        for customer in self.customers:
            if customer.id == customer_id:
                return customer
        raise KeyError(customer_id)

    def scan(self, text: str) -> CustomerMatch:
        """Find known names anywhere in the text; the longest form at each position wins."""
        index = _index(self.customers)
        tokens = tuple(strip_honorifics(text).split())
        longest = max(map(len, index), default=0)
        hits: dict[CustomerId, Customer] = {}
        position = 0
        while position < len(tokens):
            size, owners = self._longest_at(index, tokens[position:], longest)
            hits.update((c.id, c) for c in owners)
            position += size if owners else 1
        return self._result(hits)

    def lookup(self, name_text: str) -> CustomerMatch:
        """Match a whole name text, such as the model's customer_text."""
        tokens = tuple(strip_honorifics(name_text).split())
        while len(tokens) > 1 and tokens[-1] in _SUFFIXES and _can_strip(tokens[-2], tokens[-1]):
            tokens = tokens[:-1]
        if not tokens:
            return NotFound()
        return self._result({c.id: c for c in _owners(_index(self.customers), tokens)})

    def near(self, name_text: str) -> tuple[Customer, ...]:
        """Customers with a form exactly one edit away from the text, for 'did you mean'."""
        query = " ".join(strip_honorifics(name_text).split())
        if len(query) < _MIN_NEAR_LEN:
            return ()
        return tuple(c for c in self.customers if self._is_near(query, c))

    def add(self, customer: Customer) -> "CustomerBook | DuplicateName":
        """Names are unique after honorifics; a clash asks for a full name."""
        if any(existing.id == customer.id for existing in self.customers):
            raise ValueError(f"duplicate customer id {customer.id}")
        key = _form_tokens(customer.name.value)
        for existing in self.customers:
            if _form_tokens(existing.name.value) == key:
                return DuplicateName(existing)
        return CustomerBook((*self.customers, customer))

    def _result(self, hits: dict[CustomerId, Customer]) -> CustomerMatch:
        ordered = tuple(c for c in self.customers if c.id in hits)
        if not ordered:
            return NotFound()
        return Found(ordered[0]) if len(ordered) == 1 else Ambiguous(ordered)

    @staticmethod
    def _longest_at(index: Index, tokens: Tokens, longest: int) -> tuple[int, list[Customer]]:
        for size in range(min(longest, len(tokens)), 0, -1):
            if owners := _owners(index, tokens[:size]):
                return size, owners
        return 0, []

    @staticmethod
    def _is_near(query: str, customer: Customer) -> bool:
        forms = (" ".join(tokens) for tokens in _forms(customer))
        return any(len(f) >= _MIN_NEAR_LEN and _one_edit_apart(query, f) for f in forms)
