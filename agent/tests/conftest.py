import pytest
from fastapi.testclient import TestClient
from langchain_core.language_models.fake_chat_models import GenericFakeChatModel

from agent import main
from backend.main import app


class StubModel(GenericFakeChatModel):
    """A chat model that gives scripted replies in place of a real model."""

    def bind_tools(self, tools, **kwargs):
        return self


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("UNDERCOVER_DB", str(tmp_path / "agent.db"))
    test_client = TestClient(app)
    monkeypatch.setattr(main, "backend", lambda: TestClient(app))
    return test_client


@pytest.fixture
def stub():
    return lambda replies: StubModel(messages=iter(replies))
