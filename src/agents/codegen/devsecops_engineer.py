"""devsecops_engineer — delegates to codegen_agents.py"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent.parent))
from src.agents.codegen.codegen_agents import run_devsecops_engineer
if __name__ == "__main__":
    run_devsecops_engineer()
