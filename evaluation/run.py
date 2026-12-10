"""Replay the checked-in synthetic suite without using a live model or workspace."""

import argparse
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--variant",
        choices=("dense", "lexical", "hybrid", "reranked", "corrective"),
        default="hybrid",
    )
    parser.add_argument(
        "--split", choices=("all", "development", "held-out"), default="all"
    )
    parser.add_argument("--trials", type=int, choices=range(1, 4), default=1)
    parser.add_argument(
        "--output", type=Path, default=ROOT / "evaluation/runs/latest.json"
    )
    options = parser.parse_args()
    env = {
        **os.environ,
        "NEXUS_EVAL_VARIANT": options.variant,
        "NEXUS_EVAL_SPLIT": options.split,
        "NEXUS_EVAL_TRIALS": str(options.trials),
        "NEXUS_EVAL_OUTPUT": str(options.output.resolve()),
    }
    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "pytest",
            "tests/test_evaluation_lab.py",
            "-q",
            "--tb=short",
        ],
        cwd=ROOT / "apps/api",
        env=env,
        check=False,
    )
    if result.returncode == 0:
        print(f"Evaluation artifact saved to {options.output.resolve()}")
    return result.returncode


if __name__ == "__main__":
    raise SystemExit(main())
