"""Adding a card in the UI."""

from __future__ import annotations

import hashlib
import logging
import re
from collections.abc import Mapping
from typing import Any

import voluptuous as vol
from homeassistant.config_entries import ConfigFlow, ConfigFlowResult
from homeassistant.helpers.aiohttp_client import async_create_clientsession
from homeassistant.helpers.selector import TextSelector, TextSelectorConfig, TextSelectorType

from .banks import BANK_OTP, BankError, create_client
from .const import CONF_BANK, CONF_CARD_NUMBER, CONF_TELECODE, DOMAIN

_LOGGER = logging.getLogger(__name__)

SECRET = TextSelector(TextSelectorConfig(type=TextSelectorType.PASSWORD, autocomplete="off"))
TELECODE_SCHEMA = vol.Schema({vol.Required(CONF_TELECODE): SECRET})
CARD_SCHEMA = vol.Schema(
    {
        vol.Required(CONF_CARD_NUMBER): TextSelector(TextSelectorConfig(autocomplete="off")),
        vol.Required(CONF_TELECODE): SECRET,
    }
)


class SzepConfigFlow(ConfigFlow, domain=DOMAIN):
    """Pick the bank, then enter the card."""

    VERSION = 1

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """One menu item per bank."""
        return self.async_show_menu(step_id="user", menu_options=[BANK_OTP])

    async def async_step_otp(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """An OTP card."""
        errors: dict[str, str] = {}
        if user_input is not None:
            data, errors = _clean(user_input)
            if not errors:
                await self.async_set_unique_id(_unique_id(data))
                self._abort_if_unique_id_configured()
                errors = await self._async_try(data)
            if not errors:
                return self.async_create_entry(title=_title(data), data=data)
        return self.async_show_form(step_id="otp", data_schema=self._refill(CARD_SCHEMA, user_input), errors=errors)

    async def async_step_reconfigure(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """A new card or TeleKód; the history stays."""
        entry = self._get_reconfigure_entry()
        errors: dict[str, str] = {}
        if user_input is not None:
            data, errors = _clean(user_input)
            if not errors:
                unique_id = _unique_id(data)
                if unique_id != entry.unique_id:
                    await self.async_set_unique_id(unique_id)
                    self._abort_if_unique_id_configured()
                errors = await self._async_try(data)
            if not errors:
                # A title the user has chosen is left alone.
                title = _title(data) if entry.title == _title(entry.data) else entry.title
                return self.async_update_reload_and_abort(entry, unique_id=unique_id, title=title, data=data)
        return self.async_show_form(
            step_id="reconfigure",
            data_schema=self._refill(CARD_SCHEMA, user_input or {CONF_CARD_NUMBER: entry.data[CONF_CARD_NUMBER]}),
            errors=errors,
        )

    async def async_step_reauth(self, entry_data: Mapping[str, Any]) -> ConfigFlowResult:
        """The bank did not accept the TeleKód."""
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Ask for the TeleKód again."""
        entry = self._get_reauth_entry()
        errors: dict[str, str] = {}
        if user_input is not None:
            data, errors = _clean({**entry.data, **user_input})
            if not errors and not (errors := await self._async_try(data)):
                return self.async_update_reload_and_abort(entry, data=data)
        return self.async_show_form(
            step_id="reauth_confirm",
            data_schema=TELECODE_SCHEMA,
            description_placeholders={"card": entry.title},
            errors=errors,
        )

    async def _async_try(self, data: dict[str, str]) -> dict[str, str]:
        client = create_client(data[CONF_BANK], async_create_clientsession(self.hass), data)
        try:
            await client.async_get_balances()
        except BankError as err:
            return {"base": err.reason}
        except Exception:
            _LOGGER.exception("Unexpected error while checking a card")
            return {"base": "unknown"}
        return {}

    def _refill(self, schema: vol.Schema, values: Mapping[str, Any] | None) -> vol.Schema:
        """Keep the card number, but never send a TeleKód back to the browser."""
        if not values:
            return schema
        return self.add_suggested_values_to_schema(schema, {CONF_CARD_NUMBER: values.get(CONF_CARD_NUMBER)})


def _clean(user_input: Mapping[str, Any]) -> tuple[dict[str, str], dict[str, str]]:
    """Return the data to store and the mistakes in it."""
    card_number = re.sub(r"[\s-]", "", user_input[CONF_CARD_NUMBER])
    telecode = user_input[CONF_TELECODE].strip()
    errors = {}
    if not re.fullmatch(r"[0-9]{16}", card_number):
        errors[CONF_CARD_NUMBER] = "card_number_format"
    if not re.fullmatch(r"[0-9]{3}", telecode):
        errors[CONF_TELECODE] = "telecode_format"
    return {CONF_BANK: BANK_OTP, CONF_CARD_NUMBER: card_number, CONF_TELECODE: telecode}, errors


def _unique_id(data: Mapping[str, str]) -> str:
    """Tell cards apart without showing the number where unique IDs are listed."""
    return hashlib.sha256(f"{data[CONF_BANK]}:{data[CONF_CARD_NUMBER]}".encode()).hexdigest()[:32]


def _title(data: Mapping[str, str]) -> str:
    return f"OTP SZÉP Kártya {data[CONF_CARD_NUMBER][-4:]}"
