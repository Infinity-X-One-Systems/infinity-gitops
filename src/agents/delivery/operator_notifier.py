"""operator_notifier — delegates to delivery_agents.py"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent.parent))
from src.agents.delivery.delivery_agents import run_operator_notifier
if __name__ == "__main__":
    run_operator_notifier()
