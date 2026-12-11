#!/usr/bin/env python3
from pathlib import Path
import runpy

if __name__ == "__main__":
    generation = runpy.run_path(str(Path(__file__).resolve().parents[1] / "common/generation.py"))
    raise SystemExit(generation["main"]("llm"))
