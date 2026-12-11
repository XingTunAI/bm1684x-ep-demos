"""Compatibility entry point for the multi-stream encoding demo."""
from pathlib import Path
import runpy


if __name__ == "__main__":
    runner = Path(__file__).resolve().parents[2] / "demos" / "encode" / "run.py"
    runpy.run_path(str(runner), run_name="__main__")
