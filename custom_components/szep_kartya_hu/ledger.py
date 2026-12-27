"""Works out spending and top-ups from balances that follow each other."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime
from typing import Any, Self


@dataclass(frozen=True, slots=True)
class Change:
    """A pocket's balance went up or down."""

    pocket: str
    amount: int  # negative: spending
    balance: int
    time: datetime


@dataclass(slots=True)
class Ledger:
    """The last known balances and this month's totals."""

    balances: dict[str, int] = field(default_factory=dict)
    updated_at: datetime | None = None
    last_change: Change | None = None
    month: str = ""
    spent: int = 0
    topped_up: int = 0

    @property
    def total(self) -> int:
        """All pockets together."""
        return sum(self.balances.values())

    def apply(self, balances: dict[str, int], now: datetime) -> list[Change]:
        """Take over new balances; `now` is local time. Return what changed."""
        if self.month != _month(now):
            self.month, self.spent, self.topped_up = _month(now), 0, 0
        changes = [
            Change(pocket, balance - self.balances[pocket], balance, now)
            for pocket, balance in balances.items()
            if pocket in self.balances and balance != self.balances[pocket]
        ]
        for change in changes:
            if change.amount < 0:
                self.spent -= change.amount
            else:
                self.topped_up += change.amount
            self.last_change = change
        # A pocket missing from one answer keeps its last value.
        self.balances = {**self.balances, **balances}
        self.updated_at = now
        return changes

    def spent_in_month(self, now: datetime) -> int:
        """Spending in the month of `now`, also before its first reading."""
        return self.spent if self.month == _month(now) else 0

    def topped_up_in_month(self, now: datetime) -> int:
        """Top-ups in the month of `now`, also before its first reading."""
        return self.topped_up if self.month == _month(now) else 0

    def as_dict(self) -> dict[str, Any]:
        """Return a form that can be stored as JSON."""
        data = asdict(self)
        data["updated_at"] = self.updated_at.isoformat() if self.updated_at else None
        if self.last_change:
            data["last_change"]["time"] = self.last_change.time.isoformat()
        return data

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Self:
        """Restore what `as_dict` returned."""
        data = dict(data)
        if data.get("updated_at"):
            data["updated_at"] = datetime.fromisoformat(data["updated_at"])
        if change := data.get("last_change"):
            data["last_change"] = Change(**{**change, "time": datetime.fromisoformat(change["time"])})
        return cls(**data)


def _month(now: datetime) -> str:
    return now.strftime("%Y-%m")
