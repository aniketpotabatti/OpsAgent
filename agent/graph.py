"""Compatibility entry point: all processing uses the canonical workflow."""
from agent.ops_agent import ops_agent, run_ops_agent, run_batch

def run_agent(incident_input):
    return run_ops_agent(incident_input)

def build_graph():
    return ops_agent

graph = ops_agent

if __name__ == "__main__":
    print(run_agent({"title": "High CPU", "description": "CPU usage exceeds 90%", "severity": "high"}))
