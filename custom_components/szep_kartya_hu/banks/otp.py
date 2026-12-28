"""OTP Bank: the balance query that needs no login."""

from __future__ import annotations

import json
import logging
import re
from decimal import Decimal, InvalidOperation
from typing import Any

from aiohttp import ClientError, ClientSession, ClientTimeout

from . import (
    POCKET_ACCOMMODATION,
    POCKET_ACTIVE,
    AttentionError,
    CredentialsError,
    TemporaryError,
)

_LOGGER = logging.getLogger(__name__)

BASE_URL = "https://magan.szepkartya.otpportalok.hu"
PAGE_URL = f"{BASE_URL}/egyenleglekerdezes/"
QUERY_URL = f"{BASE_URL}/ajax/gyorsegyenleg/"

TIMEOUT = ClientTimeout(total=30)
TOKEN = re.compile(r"ajax_token\s*=\s*['\"]([0-9a-f]{64})['\"]")

POCKET_FIELDS = {
    POCKET_ACCOMMODATION: "szamla_osszeg9",
    POCKET_ACTIVE: "szamla_osszeg8",
}

CREDENTIAL_REASONS = {
    "hibas_kartyaszam_vagy_telekod": "invalid_auth",
    "virtualis_kartya": "virtual_card",
}
# "nincs_kartya" is here on purpose: the bank also says it for a good card when
# its own systems are having trouble.
TEMPORARY_REASONS = {
    "nincs_kartya": "card_not_found",
    "nem_ertelmezheto_valasz": "bank_unavailable",
    "otpdirekt_nem_elerheto": "bank_unavailable",
    "api_nem_elerheto": "bank_unavailable",
}


class OtpClient:
    """Reads the balance of one OTP SZÉP card."""

    pockets = tuple(POCKET_FIELDS)

    def __init__(self, session: ClientSession, card_number: str, telecode: str) -> None:
        """The session must have a cookie jar of its own."""
        self._session = session
        self._card_number = card_number
        self._telecode = telecode

    async def async_get_balances(self) -> dict[str, int]:
        """Open the page for a token, then ask for the balance."""
        self._session.cookie_jar.clear()
        try:
            async with self._session.get(PAGE_URL, timeout=TIMEOUT) as response:
                response.raise_for_status()
                page = await response.text()
            if not (match := TOKEN.search(page)):
                raise TemporaryError("unexpected_response")
            async with self._session.post(
                QUERY_URL,
                data={
                    "s_azonosito_k": self._card_number,
                    "s_telekod_k": self._telecode,
                    "s_captcha": "",
                    "ajax_token": match[1],
                },
                headers={"X-Requested-With": "XMLHttpRequest", "Referer": PAGE_URL},
                timeout=TIMEOUT,
            ) as response:
                response.raise_for_status()
                answer = await response.text()
        except (ClientError, TimeoutError, UnicodeDecodeError) as err:
            raise TemporaryError("cannot_connect") from err
        return parse_answer(answer)


def parse_answer(text: str) -> dict[str, int]:
    """Turn the bank's answer into balances, or into the right error."""
    try:
        answer = json.loads(text)[0]
        result, message = answer["EREDMENY"], answer.get("UZENET")
    except (ValueError, LookupError, TypeError, AttributeError) as err:
        raise TemporaryError("unexpected_response") from err

    if result == "RC" or message == "hibas_recaptcha":
        raise AttentionError("captcha")
    if result == "OK" and isinstance(message, dict):
        return _parse_balances(message)
    if result == "HI" and isinstance(message, str):
        if message == "letiltott_inaktiv_kartya":
            raise AttentionError("card_blocked")
        if reason := CREDENTIAL_REASONS.get(message):
            raise CredentialsError(reason)
        if reason := TEMPORARY_REASONS.get(message):
            raise TemporaryError(reason)
        # The bank's own page shows "there is a problem with the card" for every other code.
        _LOGGER.warning("The bank refused the query with a code that is not known yet: %s", _safe_code(message))
        raise TemporaryError("card_problem")
    raise TemporaryError("unexpected_response")


def _safe_code(message: str) -> str:
    """Let only something that looks like a code into the log, never free text or a card number."""
    if re.fullmatch(r"[A-Za-z0-9_-]{1,60}", message) and not re.search(r"[0-9]{4}", message):
        return message
    return "(not shown, it does not look like a code)"


def _parse_balances(fields: dict[str, Any]) -> dict[str, int]:
    balances = {pocket: _parse_amount(fields[field]) for pocket, field in POCKET_FIELDS.items() if field in fields}
    # The bank's own page also accepts an answer with only one of the pockets.
    if not balances:
        raise TemporaryError("unexpected_response")
    return balances


def _parse_amount(value: Any) -> int:
    """'+0077120', '77120.00' and 77120 are all 77120; nothing at all is 0."""
    text = "" if value is None else "".join(str(value).split())
    if not text:
        return 0
    try:
        return int(Decimal(text))
    except (InvalidOperation, ValueError, OverflowError) as err:
        raise TemporaryError("unexpected_response") from err
