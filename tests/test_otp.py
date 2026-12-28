"""The OTP client."""

import json

import aiohttp
import pytest
from homeassistant.helpers.aiohttp_client import async_create_clientsession

from custom_components.szep_kartya_hu.banks import (
    AttentionError,
    CredentialsError,
    TemporaryError,
    create_client,
)
from custom_components.szep_kartya_hu.banks.otp import (
    PAGE_URL,
    QUERY_URL,
    OtpClient,
    parse_answer,
)

from .common import CARD, PAGE, TELECODE, TOKEN, ok


def test_both_pockets() -> None:
    assert parse_answer(ok("+0077120", "12500.00")) == {
        "accommodation": 77120,
        "active_hungarians": 12500,
    }


def test_blank_is_zero_and_missing_active_pocket_is_left_out() -> None:
    assert parse_answer(ok(" ", None)) == {"accommodation": 0, "active_hungarians": 0}
    only = json.dumps([{"EREDMENY": "OK", "UZENET": {"szamla_osszeg9": 5}}])
    assert parse_answer(only) == {"accommodation": 5}


@pytest.mark.parametrize(
    ("result", "message", "error", "reason"),
    [
        ("RC", "", AttentionError, "captcha"),
        ("HI", "hibas_recaptcha", AttentionError, "captcha"),
        ("HI", "letiltott_inaktiv_kartya", AttentionError, "card_blocked"),
        ("HI", "hibas_kartyaszam_vagy_telekod", CredentialsError, "invalid_auth"),
        ("HI", "virtualis_kartya", CredentialsError, "virtual_card"),
        ("HI", "nincs_kartya", TemporaryError, "card_not_found"),
        ("HI", "api_nem_elerheto", TemporaryError, "bank_unavailable"),
        ("HI", "valami_uj", TemporaryError, "card_problem"),
    ],
)
def test_errors(result, message, error, reason) -> None:
    with pytest.raises(error) as caught:
        parse_answer(json.dumps([{"EREDMENY": result, "UZENET": message}]))
    assert caught.value.reason == reason


@pytest.mark.parametrize(
    "text",
    [
        "<html>karbantartás</html>",
        "[]",
        "{}",
        "null",
        '["err",[["ures_pedig_kotelezo_param-s_azonosito_k",""]]]',
        '[{"EREDMENY":"OK","UZENET":{}}]',
        '[{"EREDMENY":"OK","UZENET":"x"}]',
        '[{"EREDMENY":"OK","UZENET":{"szamla_osszeg9":"sok"}}]',
        '[{"EREDMENY":"OK","UZENET":{"szamla_osszeg9":"NaN"}}]',
        '[{"EREDMENY":"HI","UZENET":{"a":1}}]',
    ],
)
def test_nonsense_is_temporary(text) -> None:
    with pytest.raises(TemporaryError) as caught:
        parse_answer(text)
    assert caught.value.reason == "unexpected_response"


async def test_request(hass, aioclient_mock) -> None:
    aioclient_mock.get(PAGE_URL, text=PAGE)
    aioclient_mock.post(QUERY_URL, text=ok(100, 20))
    client = OtpClient(async_create_clientsession(hass), CARD, TELECODE)
    assert await client.async_get_balances() == {
        "accommodation": 100,
        "active_hungarians": 20,
    }
    assert aioclient_mock.mock_calls[1][2] == {
        "s_azonosito_k": CARD,
        "s_telekod_k": TELECODE,
        "s_captcha": "",
        "ajax_token": TOKEN,
    }


@pytest.mark.parametrize("kwargs", [{"status": 503}, {"exc": aiohttp.ClientError()}, {"exc": TimeoutError()}])
async def test_no_connection(hass, aioclient_mock, kwargs) -> None:
    aioclient_mock.get(PAGE_URL, **kwargs)
    client = OtpClient(async_create_clientsession(hass), CARD, TELECODE)
    with pytest.raises(TemporaryError) as caught:
        await client.async_get_balances()
    assert caught.value.reason == "cannot_connect"


async def test_page_without_token(hass, aioclient_mock) -> None:
    aioclient_mock.get(PAGE_URL, text="<html></html>")
    client = OtpClient(async_create_clientsession(hass), CARD, TELECODE)
    with pytest.raises(TemporaryError):
        await client.async_get_balances()
    assert aioclient_mock.call_count == 1


def test_unknown_bank() -> None:
    with pytest.raises(ValueError):
        create_client("bank", None, {})


def test_accommodation_pocket_may_be_missing() -> None:
    only = json.dumps([{"EREDMENY": "OK", "UZENET": {"szamla_osszeg8": 5}}])
    assert parse_answer(only) == {"active_hungarians": 5}


@pytest.mark.parametrize(
    ("message", "logged"),
    [("valami_uj", True), (f"hiba_{CARD}", False), ("Kedves Teszt Elek", False)],
)
def test_unknown_code_is_logged_only_if_it_is_a_code(caplog, message, logged) -> None:
    with pytest.raises(TemporaryError):
        parse_answer(json.dumps([{"EREDMENY": "HI", "UZENET": message}]))
    assert (message in caplog.text) is logged
    assert "refused the query" in caplog.text
