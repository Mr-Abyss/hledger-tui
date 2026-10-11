"""Tests for the statistics widget's use of the backend."""

import pytest

from hledger_tui.ui.widgets import hledger_statistics
from hledger_tui.ui.widgets.hledger_statistics import HLedgerStatistics


@pytest.fixture
def widget_with_mock_backend(monkeypatch, mock_backend):
    monkeypatch.setattr(hledger_statistics, "ShellHLedgerBackend", lambda: mock_backend)
    return HLedgerStatistics()


def test_unmarked_transactions_come_from_backend_print(widget_with_mock_backend, mock_backend):
    assert widget_with_mock_backend._count_unmarked_transactions() == 1
    assert mock_backend.print_calls == [{}]


def test_unmarked_transactions_last_days_pass_begin_date(widget_with_mock_backend, mock_backend):
    widget_with_mock_backend._count_unmarked_transactions(days=30)

    assert list(mock_backend.print_calls[0]) == ["begin"]
    assert len(mock_backend.print_calls[0]["begin"]) == len("2024-01-01")
