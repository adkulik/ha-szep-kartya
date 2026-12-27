"""Adding and changing a card."""

import pytest
from homeassistant.config_entries import SOURCE_USER
from homeassistant.data_entry_flow import FlowResultType
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.szep_kartya_hu.banks.otp import PAGE_URL, QUERY_URL
from custom_components.szep_kartya_hu.config_flow import _unique_id
from custom_components.szep_kartya_hu.const import DOMAIN

from .common import CARD, PAGE, TELECODE, error, ok

NEW_CARD = "6101324211111111"


def bank(mock, text: str) -> None:
    mock.clear_requests()
    mock.get(PAGE_URL, text=PAGE)
    mock.post(QUERY_URL, text=text)


@pytest.fixture
def entry(hass) -> MockConfigEntry:
    data = {"bank": "otp", "card_number": CARD, "telecode": TELECODE}
    entry = MockConfigEntry(domain=DOMAIN, title="OTP SZÉP Kártya 0000", unique_id=_unique_id(data), data=data)
    entry.add_to_hass(hass)
    return entry


async def open_form(hass) -> str:
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    assert result["type"] is FlowResultType.MENU
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"next_step_id": "otp"})
    assert result["type"] is FlowResultType.FORM
    return result["flow_id"]


async def test_add_card(hass, aioclient_mock) -> None:
    flow = await open_form(hass)
    result = await hass.config_entries.flow.async_configure(flow, {"card_number": "123", "telecode": "x"})
    assert result["errors"] == {"card_number": "card_number_format", "telecode": "telecode_format"}

    for text, reason in (
        (error("HI", "hibas_kartyaszam_vagy_telekod"), "invalid_auth"),
        (error("HI", "nincs_kartya"), "card_not_found"),
        (error("RC"), "captcha"),
        ("x", "unexpected_response"),
    ):
        bank(aioclient_mock, text)
        result = await hass.config_entries.flow.async_configure(flow, {"card_number": CARD, "telecode": TELECODE})
        assert result["errors"] == {"base": reason}

    bank(aioclient_mock, ok(1, 2))
    result = await hass.config_entries.flow.async_configure(
        flow, {"card_number": "6101 3242-0000 0000", "telecode": TELECODE}
    )
    await hass.async_block_till_done()
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "OTP SZÉP Kártya 0000"
    assert result["data"] == {"bank": "otp", "card_number": CARD, "telecode": TELECODE}
    assert CARD not in result["result"].unique_id


async def test_same_card_twice(hass, aioclient_mock, entry) -> None:
    flow = await open_form(hass)
    result = await hass.config_entries.flow.async_configure(flow, {"card_number": CARD, "telecode": TELECODE})
    assert result["reason"] == "already_configured"
    assert aioclient_mock.call_count == 0


async def test_reauth_reads_at_once(hass, aioclient_mock, entry) -> None:
    bank(aioclient_mock, error("HI", "hibas_kartyaszam_vagy_telekod"))
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    (flow,) = hass.config_entries.flow.async_progress()
    result = await hass.config_entries.flow.async_configure(flow["flow_id"], {"telecode": "111"})
    assert result["errors"] == {"base": "invalid_auth"}
    bank(aioclient_mock, ok(10, 2))
    result = await hass.config_entries.flow.async_configure(flow["flow_id"], {"telecode": "222"})
    await hass.async_block_till_done()
    assert result["reason"] == "reauth_successful"
    assert entry.data["telecode"] == "222"
    assert hass.states.get("sensor.otp_szep_kartya_0000_total_balance").state == "12"


async def test_new_card_keeps_the_entities(hass, aioclient_mock, entry) -> None:
    bank(aioclient_mock, ok(10, 2))
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    result = await entry.start_reconfigure_flow(hass)
    bank(aioclient_mock, ok(20, 2))
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"card_number": NEW_CARD, "telecode": "111"}
    )
    await hass.async_block_till_done()
    assert result["reason"] == "reconfigure_successful"
    assert entry.title == "OTP SZÉP Kártya 1111"
    assert hass.states.get("sensor.otp_szep_kartya_0000_total_balance").state == "22"
