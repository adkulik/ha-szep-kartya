"""Constants of the SZÉP Kártya integration."""

from datetime import timedelta

DOMAIN = "szep_kartya_hu"

CONF_BANK = "bank"
CONF_CARD_NUMBER = "card_number"
CONF_TELECODE = "telecode"

CURRENCY = "HUF"

UPDATE_INTERVAL = timedelta(hours=1)
# After a failure the next reading comes later and later, up to the limit.
MAX_BACKOFF = timedelta(hours=6)
# The bank wants a human: leave it alone for much longer.
ATTENTION_BACKOFF = timedelta(hours=12)
# Without a successful reading for this long, a repair issue is raised.
STALE_AFTER = timedelta(hours=24)

EVENT_SPENDING = "spending"
EVENT_TOP_UP = "top_up"
