"""Legacy smoke entry point; pytest tests are in tests/."""
from agent.ops_agent import run_batch

if __name__ == "__main__":
    print(run_batch([{"title": "CPU load", "description": "High CPU on Kubernetes node"}]))
