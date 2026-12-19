"""
An environment that sets no CONCIERGE_MODEL must still get a live model.

The default was claude-sonnet-4-20250514, retired by Anthropic and answering
404. Production never hit it — the deploy sets the variable — but any environment
without the variable (a fresh deploy, a new dev machine, a staging service)
started with a concierge that could not answer a single WhatsApp message.

Retired ids are only ever added to this list, never removed: an id Anthropic
has retired does not come back.
"""

import pytest
from pydantic_settings import SettingsConfigDict

from app.core.config import Settings

RETIRED_MODELS = {
    "claude-sonnet-4-20250514",  # retired; 404 as of 2026-09
}


@pytest.fixture
def default_settings(monkeypatch):
    """Settings as a machine with nothing configured would build them.

    The env var and the dotenv file are both taken away, so what is left is the
    literal default in config.py — the value the broken environments used.
    """
    monkeypatch.delenv("CONCIERGE_MODEL", raising=False)

    class _NoDotenv(Settings):
        model_config = SettingsConfigDict(env_file=None, extra="ignore")

    return _NoDotenv()


def test_the_bare_default_is_not_a_retired_model(default_settings):
    assert default_settings.CONCIERGE_MODEL not in RETIRED_MODELS


def test_the_bare_default_names_some_model(default_settings):
    """An empty default would fail at request time instead of at startup."""
    assert default_settings.CONCIERGE_MODEL.strip()


def test_an_environment_variable_still_wins(monkeypatch):
    """Production pins its own model; the default must never override it."""
    monkeypatch.setenv("CONCIERGE_MODEL", "claude-opus-5")

    class _NoDotenv(Settings):
        model_config = SettingsConfigDict(env_file=None, extra="ignore")

    assert _NoDotenv().CONCIERGE_MODEL == "claude-opus-5"
