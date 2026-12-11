"""`make report` works with the models stopped: no socket, no bakikhata import."""

import socket
import subprocess
import sys
from pathlib import Path

import pytest
from eval.report import build

ROOT = Path(__file__).resolve().parents[2]


def test_report_opens_no_socket(report_root: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    def refuse(*_args: object, **_kwargs: object) -> None:
        raise AssertionError("the report opened a network connection")

    monkeypatch.setattr(socket.socket, "connect", refuse)
    monkeypatch.setattr(socket, "create_connection", refuse)
    text, _ = build(report_root / "runs", report_root)
    assert text.startswith("# Final evidence report")


def test_report_build_imports_nothing_from_bakikhata() -> None:
    code = "import sys, eval.report; sys.exit(any('bakikhata' in m for m in sys.modules))"
    done = subprocess.run([sys.executable, "-c", code], cwd=ROOT, check=False)  # noqa: S603
    assert done.returncode == 0


def test_make_report_runs_the_steps_in_order() -> None:
    plan = subprocess.run(
        ["make", "-n", "report"],  # noqa: S607
        cwd=ROOT, capture_output=True, text=True, check=True,
    ).stdout  # fmt: skip
    steps = ["eval.freeze check", "eval.check_verified", "ablation replay", "router_eval replay",
             "eval.report", "eval.fill_note --check"]  # fmt: skip
    positions = [plan.index(step) for step in steps]
    assert positions == sorted(positions)
    assert "flock" not in plan
