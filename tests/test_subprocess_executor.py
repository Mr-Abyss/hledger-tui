"""Tests for the subprocess executor and the hledger argv it produces."""

import subprocess
import sys

import pytest

from hledger_tui.core import service
from hledger_tui.core.service import HLedger, ShellHLedgerBackend
from hledger_tui.core.subprocess_executor import CommandError, SubprocessExecutor


def _python(code: str) -> list[str]:
    """Command running ``code`` with the current interpreter (portable across OSes)."""
    return [sys.executable, "-c", code]


def _fake_run(stdout: str = "", returncode: int = 0, calls: list | None = None):
    """Build a replacement for subprocess.run that records the call."""

    def fake(argv, **kwargs):
        if calls is not None:
            calls.append((argv, kwargs))
        return subprocess.CompletedProcess(argv, returncode, stdout=stdout, stderr="")

    return fake


@pytest.mark.parametrize(
    ("kwargs", "expected"),
    [
        ({"cost": True}, ["--cost"]),
        ({"depth": 3}, ["--depth", "3"]),
        ({"no_total": True}, ["--no-total"]),
        ({"output_format": "csv"}, ["--output-format", "csv"]),
        ({"V": True}, ["-V"]),
        ({"b": "2024-01-01"}, ["-b", "2024-01-01"]),
        ({"verbose": False}, []),
        ({"verbose": None}, []),
        (
            {"cost": True, "depth": 2, "b": "2024-01-01"},
            ["--cost", "--depth", "2", "-b", "2024-01-01"],
        ),
    ],
)
def test_kwargs_to_args(kwargs, expected):
    assert SubprocessExecutor._kwargs_to_args(kwargs) == expected


@pytest.mark.parametrize(
    ("extra_options", "expected"),
    [
        (["-V"], ["-V"]),
        (["-b", "2024-01-01"], ["-b", "2024-01-01"]),
        (["-b 2024-01-01"], ["-b", "2024-01-01"]),
        (["-b=2024-01-01"], ["-b", "2024-01-01"]),
        (["--cost", "--no-total"], ["--cost", "--no-total"]),
        (["--depth=3"], ["--depth", "3"]),
        (["--depth", "3"], ["--depth", "3"]),
    ],
)
def test_parsed_extra_options_round_trip_to_argv(extra_options, expected):
    kwargs = HLedger._parse_extra_options(extra_options)
    assert SubprocessExecutor._kwargs_to_args(kwargs) == expected


def test_extra_options_reach_hledger_argv(monkeypatch):
    """Configured short flags are passed to hledger unchanged."""
    calls: list = []
    monkeypatch.setattr(subprocess, "run", _fake_run("account,balance\n", calls=calls))
    monkeypatch.setattr(service.config, "commodity", "")
    monkeypatch.setattr(service.config.extra_options, "balance", ["-V", "-b", "2024-01-01"])

    HLedger(backend=ShellHLedgerBackend()).balance()

    argv = calls[0][0]
    assert argv[:2] == ["hledger", "balance"]
    assert "-V" in argv
    assert argv[argv.index("-b") + 1] == "2024-01-01"
    assert "--V" not in argv
    assert "--b" not in argv


def test_run_returns_stdout_decoded_as_utf8():
    # Write UTF-8 bytes explicitly so the result does not depend on the locale.
    code = "import sys; sys.stdout.buffer.write('café €'.encode('utf-8'))"
    assert SubprocessExecutor().run(_python(code)) == "café €"


def test_run_closes_stdin():
    # Would block forever if the child inherited the terminal's stdin.
    code = "import sys; sys.stdout.write(repr(sys.stdin.read()))"
    assert SubprocessExecutor().run(_python(code)) == "''"


def test_run_appends_kwargs_after_command():
    code = "import sys; print(sys.argv[1:])"
    output = SubprocessExecutor().run(_python(code), V=True, b="2024-01-01")
    assert output.strip() == "['-V', '-b', '2024-01-01']"


def test_run_passes_utf8_and_devnull_to_subprocess(monkeypatch):
    calls: list = []
    monkeypatch.setattr(subprocess, "run", _fake_run("out", calls=calls))

    SubprocessExecutor().run(["hledger", "stats"])

    assert calls[0][0] == ["hledger", "stats"]
    assert calls[0][1]["encoding"] == "utf-8"
    assert calls[0][1]["stdin"] == subprocess.DEVNULL


def test_run_raises_command_error_on_failure():
    code = "import sys; sys.stderr.write('boom'); sys.exit(3)"

    with pytest.raises(CommandError) as exc_info:
        SubprocessExecutor().run(_python(code))

    assert exc_info.value.returncode == 3
    assert exc_info.value.stderr == "boom"
    assert "boom" in str(exc_info.value)


def test_missing_hledger_names_hledger(monkeypatch, tmp_path):
    monkeypatch.setenv("PATH", str(tmp_path))  # empty directory: nothing to find

    with pytest.raises(FileNotFoundError, match="hledger"):
        SubprocessExecutor().run(["hledger", "balance"])


def test_backend_runs_hledger_with_queries_before_flags(monkeypatch):
    calls: list = []
    monkeypatch.setattr(subprocess, "run", _fake_run("", calls=calls))

    ShellHLedgerBackend().balance(["expenses", "tag:x"], V=True, depth=2)

    assert calls[0][0] == ["hledger", "balance", "expenses", "tag:x", "-V", "--depth", "2"]


def test_backend_print_renders_kwargs(monkeypatch):
    calls: list = []
    monkeypatch.setattr(subprocess, "run", _fake_run("", calls=calls))

    ShellHLedgerBackend().print(begin="2024-01-01")

    assert calls[0][0] == ["hledger", "print", "--begin", "2024-01-01"]
