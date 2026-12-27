"""The banks that issue SZÉP cards. Each one lives in its own module."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Protocol

from aiohttp import ClientSession

POCKET_ACCOMMODATION = "accommodation"
POCKET_ACTIVE = "active_hungarians"

BANK_OTP = "otp"


class BankError(Exception):
    """The balance could not be read. `reason` is a key, never private data."""

    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        self.reason = reason


class TemporaryError(BankError):
    """Trying again later may help."""


class CredentialsError(BankError):
    """The bank does not accept the card number or the code."""


class AttentionError(BankError):
    """Only the card holder can solve it: a CAPTCHA or a blocked card."""


class BankClient(Protocol):
    """What the rest of the integration needs from a bank."""

    pockets: tuple[str, ...]

    async def async_get_balances(self) -> dict[str, int]:
        """Return the balance of each pocket in forints."""


def create_client(bank: str, session: ClientSession, data: Mapping[str, Any]) -> BankClient:
    """Return the client of a bank."""
    from .otp import OtpClient

    if bank == BANK_OTP:
        return OtpClient(session, data["card_number"], data["telecode"])
    raise ValueError(f"Unknown bank: {bank}")
