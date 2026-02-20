"""chaos_engineer — delegates to validation_suite.py"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent.parent))
from src.agents.validation.validation_suite import run_chaos_engineer
if __name__ == "__main__":
    run_chaos_engineer()
