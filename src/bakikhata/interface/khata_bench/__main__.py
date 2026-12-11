"""Command: python -m bakikhata.interface.khata_bench --out eval/khata-bench.md.
Builds 1k, 10k and 50k-line khatas in a temp folder and writes the timing table."""

import argparse
import sys
import tempfile
from pathlib import Path

from bakikhata.interface.khata_bench.bench import SIZES, measure, table


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=Path("eval/khata-bench.md"))
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as folder:
        rows = {size: measure(size, Path(folder)) for size in SIZES}
    args.out.write_text(table(rows), encoding="utf-8")
    sys.stdout.write(table(rows))


if __name__ == "__main__":
    main()
