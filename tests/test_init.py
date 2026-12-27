"""The integration inside Home Assistant."""

import json
from datetime import timedelta
from pathlib import Path

import pytest
from freezegun.api import FrozenDateTimeFactory
from homeassistant.config_entries import SOURCE_REAUTH, ConfigEntryState
from homeassistant.helpers import issue_registry as ir
from pytest_homeassistant_custom_component.common import MockConfigEntry, async_fire_time_changed

from custom_components.szep_kartya_hu.banks.otp import PAGE_URL, QUERY_URL
from custom_components.szep_kartya_hu.const import DOMAIN
from custom_components.szep_kartya_hu.diagnostics import async_get_config_entry_diagnostics

from .common import CARD, PAGE, TELECODE, error, ok

P = "otp_szep_kartya_0000"
TOTAL = f"sensor.{P}_total_balance"
PROBLEM = f"binary_sensor.{P}_reading_problem"
EVENT = f"event.{P}_transaction"


@pytest.fixture(autouse=True)
async def clock(hass, freezer: FrozenDateTimeFactory):
    await hass.config.async_set_time_zone("Europe/Budapest")
    freezer.move_to("2026-12-27T12:00:00+01:00")
    return freezer


@pytest.fixture
def bank(aioclient_mock):
    """Set what the bank says; returns the number of queries through .count()."""

    class Bank:
        def says(self, text: str) -> None:
            queries = self.count()
            aioclient_mock.clear_requests()
            self.before = queries
            aioclient_mock.get(PAGE_URL, text=PAGE)
            aioclient_mock.post(QUERY_URL, text=text)

        before = 0

        def count(self) -> int:
            return self.before + sum(call[0] == "POST" for call in aioclient_mock.mock_calls)

    bank = Bank()
    bank.says(ok(70000, 5000))
    return bank


@pytest.fixture
def entry(hass) -> MockConfigEntry:
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="OTP SZÉP Kártya 0000",
        unique_id="x",
        data={"bank": "otp", "card_number": CARD, "telecode": TELECODE},
    )
    entry.add_to_hass(hass)
    return entry


async def setup(hass, entry) -> None:
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()


async def later(hass, clock, **delta) -> None:
    clock.tick(timedelta(**delta) + timedelta(seconds=2))
    async_fire_time_changed(hass)
    await hass.async_block_till_done(wait_background_tasks=True)


def value(hass, entity_id: str) -> str:
    return hass.states.get(entity_id).state


async def test_sensors(hass, entry, bank) -> None:
    await setup(hass, entry)
    assert value(hass, f"sensor.{P}_accommodation_pocket") == "70000"
    assert value(hass, f"sensor.{P}_active_hungarians_pocket") == "5000"
    assert value(hass, TOTAL) == "75000"
    assert value(hass, f"sensor.{P}_spent_this_month") == "0"
    assert value(hass, f"sensor.{P}_last_change") == "unknown"
    assert value(hass, f"sensor.{P}_last_successful_reading") == "2026-12-27T11:00:00+00:00"
    assert value(hass, PROBLEM) == "off"
    assert value(hass, EVENT) == "unknown"
    assert hass.states.get(TOTAL).attributes["unit_of_measurement"] == "HUF"


async def test_spending_and_event(hass, entry, bank, clock) -> None:
    await setup(hass, entry)
    seen = []
    hass.bus.async_listen(
        "state_changed",
        lambda e: seen.append(e.data["new_state"].attributes) if e.data["entity_id"] == EVENT else None,
    )
    bank.says(ok(66780, 15000))
    await later(hass, clock, hours=1)
    assert [(a["event_type"], a["amount"], a["pocket"]) for a in seen] == [
        ("spending", 3220, "accommodation"),
        ("top_up", 10000, "active_hungarians"),
    ]
    assert value(hass, f"sensor.{P}_spent_this_month") == "3220"
    assert value(hass, f"sensor.{P}_topped_up_this_month") == "10000"
    await later(hass, clock, hours=1)
    assert len(seen) == 2


async def test_failure_keeps_the_value_and_backs_off(hass, entry, bank, clock) -> None:
    await setup(hass, entry)
    bank.says(error("HI", "nincs_kartya"))
    await later(hass, clock, hours=1)
    assert value(hass, TOTAL) == "75000"
    state = hass.states.get(PROBLEM)
    assert (state.state, state.attributes["reason"]) == ("on", "card_not_found")
    queries = bank.count()
    await later(hass, clock, hours=1)
    assert bank.count() == queries + 1
    await later(hass, clock, hours=1)  # now it waits two hours
    assert bank.count() == queries + 1
    bank.says(error("HI", "api_nem_elerheto"))
    await later(hass, clock, hours=1)
    assert hass.states.get(PROBLEM).attributes["reason"] == "bank_unavailable"
    assert hass.config_entries.flow.async_progress() == []

    for _ in range(5):
        await later(hass, clock, hours=6)
    issues = ir.async_get(hass)
    assert issues.async_get_issue(DOMAIN, f"stale_{entry.entry_id}")

    bank.says(ok(70000, 5000))
    await later(hass, clock, hours=6)
    assert value(hass, PROBLEM) == "off"
    assert not issues.async_get_issue(DOMAIN, f"stale_{entry.entry_id}")
    queries = bank.count()
    await later(hass, clock, hours=1)
    assert bank.count() == queries + 1


async def test_captcha_waits_and_raises_an_issue(hass, entry, bank, clock) -> None:
    await setup(hass, entry)
    bank.says(error("RC"))
    await later(hass, clock, hours=1)
    assert ir.async_get(hass).async_get_issue(DOMAIN, f"captcha_{entry.entry_id}")
    # the issue survives a restart, and the wait too
    ir.async_get(hass).async_delete(DOMAIN, f"captcha_{entry.entry_id}")
    await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    assert ir.async_get(hass).async_get_issue(DOMAIN, f"captcha_{entry.entry_id}")
    queries = bank.count()
    for _ in range(11):
        await later(hass, clock, hours=1)
    assert bank.count() == queries

    bank.says(ok(1, 1))
    await hass.services.async_call("button", "press", {"entity_id": f"button.{P}_read_now"}, blocking=True)
    await hass.async_block_till_done()
    assert value(hass, TOTAL) == "2"
    assert not ir.async_get(hass).async_get_issue(DOMAIN, f"captcha_{entry.entry_id}")


async def test_wrong_code_is_not_repeated(hass, entry, bank, clock) -> None:
    await setup(hass, entry)
    bank.says(error("HI", "hibas_kartyaszam_vagy_telekod"))
    await later(hass, clock, hours=1)
    queries = bank.count()
    for _ in range(8):
        await later(hass, clock, hours=6)
    assert bank.count() == queries
    flows = hass.config_entries.flow.async_progress()
    assert [flow["context"]["source"] for flow in flows] == [SOURCE_REAUTH]
    assert value(hass, TOTAL) == "75000"


async def test_restart_uses_the_stored_reading(hass, entry, bank, clock) -> None:
    await setup(hass, entry)
    bank.says(ok(60000, 5000))
    clock.tick(timedelta(minutes=40))
    await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    assert bank.count() == 1
    assert value(hass, TOTAL) == "75000"
    await later(hass, clock, minutes=20)
    assert bank.count() == 2
    assert value(hass, TOTAL) == "65000"


async def test_change_while_home_assistant_was_off(hass, entry, bank, clock) -> None:
    await setup(hass, entry)
    await hass.config_entries.async_unload(entry.entry_id)
    bank.says(ok(60000, 5000))
    clock.tick(timedelta(hours=5))
    await setup(hass, entry)
    assert hass.states.get(EVENT).attributes["amount"] == 10000


async def test_restart_while_the_bank_is_down(hass, entry, bank, clock) -> None:
    await setup(hass, entry)
    bank.says("<html>karbantartás</html>")
    clock.tick(timedelta(hours=2))
    await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.LOADED
    assert value(hass, TOTAL) == "75000"
    assert value(hass, PROBLEM) == "on"
    # and it is still a problem after one more restart, without another query
    queries = bank.count()
    await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    assert value(hass, PROBLEM) == "on"
    assert bank.count() == queries


async def test_first_reading_fails_without_hammering_the_bank(hass, entry, bank, clock) -> None:
    bank.says(error("RC"))
    await setup(hass, entry)
    assert entry.state is ConfigEntryState.SETUP_RETRY
    for _ in range(6):
        await later(hass, clock, minutes=5)
    assert bank.count() == 1


async def test_new_month(hass, entry, bank, clock) -> None:
    await setup(hass, entry)
    bank.says(ok(69000, 5000))
    await later(hass, clock, hours=1)
    assert value(hass, f"sensor.{P}_spent_this_month") == "1000"
    clock.move_to("2027-01-01T00:00:06+01:00")
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    state = hass.states.get(f"sensor.{P}_spent_this_month")
    assert state.state == "0"
    assert state.attributes["last_reset"] == "2027-01-01T00:00:00+01:00"


async def test_removing_the_card_removes_its_traces(hass, entry, bank, clock, hass_storage) -> None:
    await setup(hass, entry)
    key = f"{DOMAIN}.{entry.entry_id}"
    assert key in hass_storage
    assert CARD not in json.dumps(hass_storage[key])
    bank.says(error("RC"))
    await later(hass, clock, hours=1)
    await hass.config_entries.async_remove(entry.entry_id)
    await hass.async_block_till_done()
    assert key not in hass_storage
    assert not ir.async_get(hass).issues


async def test_nothing_private_leaks(hass, entry, bank, clock, caplog) -> None:
    caplog.set_level("DEBUG", logger="custom_components.szep_kartya_hu")
    await setup(hass, entry)
    for text in ("<html>x</html>", error("HI", "hibas_kartyaszam_vagy_telekod")):
        bank.says(text)
        await later(hass, clock, hours=1)
    diagnostics = json.dumps(await async_get_config_entry_diagnostics(hass, entry), default=str)
    assert "invalid_auth" in diagnostics
    ours = "\n".join(r.getMessage() for r in caplog.records if "szep_kartya_hu" in r.name)
    assert CARD not in diagnostics + ours
    assert "70000" not in diagnostics


def test_translations_match() -> None:
    folder = Path("custom_components/szep_kartya_hu")

    def keys(node, path=""):
        if not isinstance(node, dict):
            return {(path, tuple(sorted(p for p in ("{card}",) if p in node)))}
        return set().union(*(keys(v, f"{path}/{k}") for k, v in node.items()))

    strings, en, hu = (
        json.loads((folder / name).read_text())
        for name in ("strings.json", "translations/en.json", "translations/hu.json")
    )
    assert strings == en
    assert keys(en) == keys(hu)
