"""Spending and top-ups."""

from datetime import datetime

from custom_components.szep_kartya_hu.ledger import Ledger

DEC = datetime.fromisoformat("2026-12-27T20:00:00+01:00")
JAN = datetime.fromisoformat("2027-01-01T00:30:00+01:00")


def test_first_reading_is_no_change() -> None:
    ledger = Ledger()
    assert ledger.apply({"a": 100, "b": 5}, DEC) == []
    assert (ledger.total, ledger.spent, ledger.last_change) == (105, 0, None)


def test_spending_and_top_up() -> None:
    ledger = Ledger()
    ledger.apply({"a": 100, "b": 5}, DEC)
    changes = ledger.apply({"a": 70, "b": 25}, DEC)
    assert [(c.pocket, c.amount, c.balance) for c in changes] == [("a", -30, 70), ("b", 20, 25)]
    ledger.apply({"a": 60, "b": 25}, DEC)
    assert (ledger.spent, ledger.topped_up) == (40, 20)
    assert ledger.last_change.amount == -10
    assert ledger.apply({"a": 60, "b": 25}, DEC) == []


def test_new_month_starts_from_zero_even_before_a_reading() -> None:
    ledger = Ledger()
    ledger.apply({"a": 100}, DEC)
    ledger.apply({"a": 70}, DEC)
    assert ledger.spent_in_month(DEC) == 30
    assert ledger.spent_in_month(JAN) == 0
    ledger.apply({"a": 65}, JAN)
    assert ledger.spent_in_month(JAN) == 5


def test_missing_pocket_keeps_its_value() -> None:
    ledger = Ledger()
    ledger.apply({"a": 100, "b": 5}, DEC)
    assert ledger.apply({"a": 100}, DEC) == []
    assert ledger.apply({"a": 100, "b": 5}, DEC) == []
    assert ledger.total == 105


def test_round_trip() -> None:
    ledger = Ledger()
    assert Ledger.from_dict(ledger.as_dict()) == ledger
    ledger.apply({"a": 100}, DEC)
    ledger.apply({"a": 70}, DEC)
    assert Ledger.from_dict(ledger.as_dict()) == ledger
