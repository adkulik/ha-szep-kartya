"""Shared by the tests. The card number is invented."""

import json

CARD = "6101324200000000"
TELECODE = "000"
TOKEN = "0123456789abcdef" * 4
PAGE = f"<script defer>var ajax_token = '{TOKEN}';var menus = [];</script>"


def ok(accommodation, active) -> str:
    """An answer with balances."""
    return json.dumps(
        [{"EREDMENY": "OK", "REG": "N", "UZENET": {"szamla_osszeg9": accommodation, "szamla_osszeg8": active}}]
    )


def error(result: str, message: str = "") -> str:
    """An answer without balances."""
    return json.dumps([{"EREDMENY": result, "UZENET": message}])
