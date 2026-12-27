import pytest

from app import a2a_agents


@pytest.fixture(autouse=True)
def no_typing_effect(monkeypatch):
    monkeypatch.setattr(a2a_agents, "STREAM_SECONDS", 0)
