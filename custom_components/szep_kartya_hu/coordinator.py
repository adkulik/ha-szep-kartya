"""Reads the balance on schedule and remembers it across restarts."""

from __future__ import annotations

import logging
from collections import deque
from datetime import datetime, timedelta
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import ConfigEntryAuthFailed, ConfigEntryNotReady
from homeassistant.helpers import issue_registry as ir
from homeassistant.helpers.storage import Store
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util

from .banks import AttentionError, BankClient, CredentialsError, TemporaryError
from .const import ATTENTION_BACKOFF, DOMAIN, MAX_BACKOFF, STALE_AFTER, UPDATE_INTERVAL
from .ledger import Change, Ledger

_LOGGER = logging.getLogger(__name__)

ATTENTION_ISSUES = ("captcha", "card_blocked")
ISSUES = (*ATTENTION_ISSUES, "stale")

type SzepConfigEntry = ConfigEntry[SzepCoordinator]


def card_store(hass: HomeAssistant, entry: ConfigEntry) -> Store[dict[str, Any]]:
    """Where the last reading of a card is kept."""
    return Store(hass, 1, f"{DOMAIN}.{entry.entry_id}", private=True)


@callback
def async_clear_issues(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Remove the repair issues of a card."""
    for issue in ISSUES:
        ir.async_delete_issue(hass, DOMAIN, f"{issue}_{entry.entry_id}")


class SzepCoordinator(DataUpdateCoordinator[Ledger]):
    """One card."""

    config_entry: SzepConfigEntry

    def __init__(self, hass: HomeAssistant, entry: SzepConfigEntry, client: BankClient) -> None:
        super().__init__(hass, _LOGGER, config_entry=entry, name=entry.title, update_interval=UPDATE_INTERVAL)
        self.client = client
        self.failures = 0
        self.failing_since: datetime | None = None
        self.reason: str | None = None
        self.next_attempt: datetime | None = None
        # Changes the event entity has not announced yet.
        self.pending: deque[Change] = deque(maxlen=20)
        self._store = card_store(hass, entry)

    async def async_start(self) -> None:
        """Go on from the stored reading, so that restarts cause no extra ones."""
        stored = await self._store.async_load() or {}
        if ledger := stored.get("ledger"):
            self.data = Ledger.from_dict(ledger)
        # New credentials deserve a reading at once, whatever happened before.
        if stored.get("credentials_from") == self._credentials_from:
            self.failures = stored["failures"]
            self.reason = stored["reason"]
            self.failing_since = _parse(stored["failing_since"])
            self.next_attempt = _parse(stored["next_attempt"])

        wait = self.next_attempt - dt_util.utcnow() if self.next_attempt else timedelta()
        # A clock that was set back must not stop the readings.
        waiting = timedelta() < wait <= ATTENTION_BACKOFF
        if self.data is None:
            if waiting:
                raise ConfigEntryNotReady(translation_domain=DOMAIN, translation_key=self.reason or "cannot_connect")
            await self.async_config_entry_first_refresh()
        elif waiting:
            self.update_interval = wait
            self.last_update_success = not self.failures
            if self.reason in ATTENTION_ISSUES:
                self._create_issue(self.reason)
        else:
            await self.async_refresh()

    async def _async_update_data(self) -> Ledger:
        ledger = self.data or Ledger()
        try:
            balances = await self.client.async_get_balances()
        except CredentialsError as err:
            # Wrong codes must not be repeated: the bank could block the card.
            await self._async_failed(err.reason, None)
            raise ConfigEntryAuthFailed(translation_domain=DOMAIN, translation_key=err.reason) from err
        except AttentionError as err:
            await self._async_failed(err.reason, ATTENTION_BACKOFF)
            self._create_issue(err.reason)
            raise UpdateFailed(translation_domain=DOMAIN, translation_key=err.reason) from err
        except TemporaryError as err:
            await self._async_failed(err.reason, min(UPDATE_INTERVAL * 2 ** min(self.failures, 5), MAX_BACKOFF))
            if dt_util.utcnow() - self.failing_since >= STALE_AFTER:
                self._create_issue("stale")
            raise UpdateFailed(translation_domain=DOMAIN, translation_key=err.reason) from err

        self.pending.extend(ledger.apply(balances, dt_util.now()))
        self.failures, self.failing_since, self.reason = 0, None, None
        self._schedule(UPDATE_INTERVAL)
        async_clear_issues(self.hass, self.config_entry)
        await self._async_save(ledger)
        return ledger

    async def _async_failed(self, reason: str, wait: timedelta | None) -> None:
        self.failures += 1
        self.failing_since = self.failing_since or dt_util.utcnow()
        self.reason = reason
        self._schedule(wait)
        await self._async_save(self.data)

    def _schedule(self, wait: timedelta | None) -> None:
        self.update_interval = wait
        self.next_attempt = dt_util.utcnow() + wait if wait else None

    async def _async_save(self, ledger: Ledger | None) -> None:
        await self._store.async_save(
            {
                "ledger": ledger.as_dict() if ledger else None,
                "credentials_from": self._credentials_from,
                "failures": self.failures,
                "reason": self.reason,
                "failing_since": self.failing_since.isoformat() if self.failing_since else None,
                "next_attempt": self.next_attempt.isoformat() if self.next_attempt else None,
            }
        )

    @property
    def _credentials_from(self) -> str:
        """Changes with the entry's data; the credentials themselves are not copied."""
        return self.config_entry.modified_at.isoformat()

    @callback
    def _async_refresh_finished(self) -> None:
        # Home Assistant tells the entities about the first failure only, but the reason may change later.
        if self.failures > 1:
            self.async_update_listeners()

    def _create_issue(self, issue: str) -> None:
        ir.async_create_issue(
            self.hass,
            DOMAIN,
            f"{issue}_{self.config_entry.entry_id}",
            is_fixable=False,
            severity=ir.IssueSeverity.WARNING,
            translation_key=issue,
            translation_placeholders={"card": self.config_entry.title},
        )


def _parse(value: str | None) -> datetime | None:
    return datetime.fromisoformat(value) if value else None
