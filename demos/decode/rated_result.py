"""Evaluate the common 30-second window of the 32-channel 1080p25 test."""
import argparse
import json
import math
from pathlib import Path


def evaluate(stages):
    if len(stages) != 1:
        raise ValueError("Expected one 32-channel stage")
    stage = stages[0]
    if stage["status"] not in ("measured", "fps_pass", "fps_fail") or stage["streams"] != 32:
        raise ValueError("Incomplete 32-channel measurement")
    if len(stage["windows"]) != 1:
        raise ValueError("Expected one common measurement window")
    window = stage["windows"][0]
    seconds, rates = window["seconds"], window["fps"]
    if not math.isfinite(seconds) or seconds < 30 or seconds != stage["measured_seconds"]:
        raise ValueError("Incomplete 30-second window")
    if len(rates) != 32 or any(not math.isfinite(rate) or rate <= 0 for rate in rates):
        raise ValueError("Each of the 32 streams must produce frames")
    # The sampler saves FPS as integer frame delta divided by the common duration.
    frames = [round(rate * seconds) for rate in rates]
    if min(frames) < 1:
        raise ValueError("No decoded frames from one or more streams")
    total = sum(frames)
    return {"status": "pass" if total > 800 * seconds else "fail",
            "criterion": "total_fps > 800", "total_fps": total / seconds,
            "frames_by_stream_id": frames, "measured_seconds": seconds}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    directory = parser.parse_args().directory
    stages = json.loads((directory / "summary.json").read_text(encoding="utf-8"))
    try:
        rated = evaluate(stages)
    except (KeyError, ValueError, TypeError) as exc:
        rated = {"status": "invalid", "reason": str(exc)}
    path = directory / "rated.json"
    path.write_text(json.dumps(rated, indent=2) + "\n", encoding="utf-8")
    print(f"{path}: {rated['status']}", flush=True)
    return 0 if rated["status"] == "pass" else 1


if __name__ == "__main__":
    raise SystemExit(main())
