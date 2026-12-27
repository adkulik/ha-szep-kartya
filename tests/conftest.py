"""Shared fixtures."""

import pytest

import custom_components  # noqa: F401  (ours must be imported before the loader looks for one)


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations):
    """Let Home Assistant load the integration from custom_components."""
