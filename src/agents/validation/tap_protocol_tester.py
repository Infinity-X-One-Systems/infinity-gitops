"""tap_protocol_tester — delegates to validation_suite.py"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent.parent))
from src.agents.validation.validation_suite import run_tap_protocol_tester
if __name__ == "__main__":
    run_tap_protocol_tester()
