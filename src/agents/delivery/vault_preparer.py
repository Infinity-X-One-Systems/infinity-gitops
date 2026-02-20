"""vault_preparer — delegates to delivery_agents.py"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent.parent))
from src.agents.delivery.delivery_agents import run_vault_preparer
if __name__ == "__main__":
    run_vault_preparer()
