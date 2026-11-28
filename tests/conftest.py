import pytest

@pytest.fixture(autouse=True)
def offline_llm(monkeypatch):
    monkeypatch.setenv("LANGSMITH_TRACING", "false")
    monkeypatch.setenv("LANGCHAIN_TRACING_V2", "false")
    def unavailable(*args, **kwargs):
        raise ValueError("offline test")
    monkeypatch.setattr("agent.ops_agent.get_llm", unavailable)
