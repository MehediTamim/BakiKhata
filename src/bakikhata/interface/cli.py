"""The `bakikhata` command line. `verify` checks a khata file without changing it."""

import argparse
import sys
from collections.abc import Sequence
from datetime import datetime
from pathlib import Path
from typing import Final
from zoneinfo import ZoneInfo

from bakikhata.application.errors import KhataCorrupted, KhataReadFailed
from bakikhata.domain.settings import Settings
from bakikhata.infrastructure.storage.jsonl_khata import JsonlKhata
from bakikhata.infrastructure.storage.khata_check import check_file
from bakikhata.infrastructure.storage.roster_file import load_roster
from bakikhata.interface.demo_seed import seed_demo

DEFAULT_KHATA: Final = Path("var/khata.jsonl")
DEFAULT_ROSTER: Final = Path("eval/cases/shop.json")


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="bakikhata")
    commands = parser.add_subparsers(dest="command", required=True)
    verify = commands.add_parser("verify", help="check the khata file without changing it")
    verify.add_argument("--khata", type=Path, default=DEFAULT_KHATA)
    seed = commands.add_parser("seed-demo", help="fill a new khata with demo customers' entries")
    seed.add_argument("--khata", type=Path, default=DEFAULT_KHATA)
    seed.add_argument("--roster", type=Path, default=DEFAULT_ROSTER)
    args = parser.parse_args(argv)
    if args.command == "seed-demo":
        return _seed_demo(args.khata, args.roster)
    return _verify(args.khata)


def _seed_demo(khata: Path, roster_path: Path) -> int:
    settings = Settings()
    tz = ZoneInfo(settings.timezone)
    try:
        roster = load_roster(roster_path, settings.max_customer_name_chars)
        written = seed_demo(JsonlKhata(khata), roster, datetime.now(tz), settings)
    except ValueError as error:
        sys.stderr.write(f"{error}\n")
        return 2 if str(error).startswith("roster") else 1
    except (KhataCorrupted, KhataReadFailed) as error:
        sys.stderr.write(f"khata unusable: {error}\n")
        return 2
    sys.stdout.write(f"seeded {written} demo lines into {khata}\n")
    return 0


def _verify(path: Path) -> int:
    try:
        result = check_file(path)
    except KhataCorrupted as error:
        sys.stderr.write(f"khata broken at line {error.line_number} ({error.reason})\n")
        return 1
    except KhataReadFailed as error:
        sys.stderr.write(f"khata unreadable: {error}\n")
        return 2
    sys.stdout.write(f"khata ok: {result.lines} lines\n")
    if result.torn_tail_bytes:
        sys.stdout.write(
            f"torn tail: {result.torn_tail_bytes} bytes after the last full line "
            f"(left in place; the app moves it to {path.name}.torn on start)\n"
        )
    return 0
