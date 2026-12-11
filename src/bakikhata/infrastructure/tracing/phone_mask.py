"""Masks Bangladeshi mobile numbers in trace values: Latin or Bangla digits, optional +880 or 880
prefix, single spaces or dashes between digit groups. No number may reach traces.jsonl or the UI."""

import re
from typing import Final

from bakikhata.application.ports import TraceValue

_D = "[0-9০-৯]"
PHONE: Final = re.compile(
    rf"(?<!{_D})(?:\+?(?:880|৮৮০)[\s-]?[0০]?[1১]|[0০][1১])[3-9৩-৯](?:[\s-]?{_D}){{8}}(?!{_D})"
)


def mask(value: TraceValue) -> TraceValue:
    return PHONE.sub("<phone>", value) if isinstance(value, str) else value
