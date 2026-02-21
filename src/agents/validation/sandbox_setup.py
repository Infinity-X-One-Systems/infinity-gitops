"""sandbox_setup — delegates to validation_suite.py"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent.parent))
from src.agents.validation.validation_suite import run_sandbox_setup
if __name__ == "__main__":
    run_sandbox_setup()
