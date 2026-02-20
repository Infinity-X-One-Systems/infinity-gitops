"""system_integrator — delegates to codegen_agents.py"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent.parent))
from src.agents.codegen.codegen_agents import run_system_integrator
if __name__ == "__main__":
    run_system_integrator()
