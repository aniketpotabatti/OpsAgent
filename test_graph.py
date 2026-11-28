"""Legacy smoke entry point; pytest tests are in tests/."""
from agent.graph import run_agent

if __name__ == "__main__":
    print(run_agent({"title": "Security breach", "description": "Suspected security breach", "severity": "critical"}))
