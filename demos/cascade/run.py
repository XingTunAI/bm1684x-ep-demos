"""Route a YOLO detection to a text summary or a visual question on the same or another PCIe card."""
import argparse
import hashlib
import json
import math
import runpy
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SAMPLES = ROOT / "third_party/sophon-demo/sample"
YOLO = SAMPLES / "YOLOv8_plus_det"
generation = runpy.run_path(str(ROOT / "demos/common/generation.py"))
generate = generation["generate"]


def save(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def matched_boxes(result_path, image_name, classes, target, min_score):
    rows = json.loads(result_path.read_text(encoding="utf-8"))
    if not isinstance(rows, list) or len(rows) != 1 or not isinstance(rows[0], dict):
        raise ValueError("Expected one image result in detections.json")
    row = rows[0]
    if row.get("image_name") != image_name or not isinstance(row.get("bboxes"), list):
        raise ValueError("Missing boxes or mismatched image name in detections.json")
    matches = []
    for index, box in enumerate(row["bboxes"]):
        if not isinstance(box, dict):
            raise ValueError(f"Invalid detection at index {index}")
        category, score, bbox = box.get("category_id"), box.get("score"), box.get("bbox")
        if (type(category) is not int or not 0 <= category < len(classes)
                or type(score) not in (int, float) or not 0 <= score <= 1
                or not isinstance(bbox, list) or len(bbox) != 4
                or not all(type(n) in (int, float) and math.isfinite(n) for n in bbox)
                or bbox[2] <= 0 or bbox[3] <= 0):
            raise ValueError(f"Invalid class, score or box at detection index {index}")
        if classes[category] == target and score >= min_score:
            matches.append(box)
    return matches


def run(args):
    args.output.mkdir(parents=True, exist_ok=True)
    directory = Path(tempfile.mkdtemp(prefix="event-", dir=args.output.resolve()))
    print(f"Results: {directory}", flush=True)
    image = directory / ("input" + args.image.suffix.lower())
    event = {"status": "detecting", "detector_device": args.detector_device,
             "review_device": args.review_device, "target": args.target,
             "reviewer": args.reviewer, "min_score": args.min_score, "source": str(args.image.resolve())}
    try:
        names = YOLO / "datasets/coco.names"
        classes = names.read_text(encoding="utf-8").splitlines()
        if args.target not in classes:
            raise ValueError(f"Unknown class {args.target!r} in {names}")
        shutil.copyfile(args.image, image)
        event["image_sha256"] = hashlib.sha256(image.read_bytes()).hexdigest()
        detected = directory / "detections.json"
        with (directory / "detector.log").open("w") as log:
            start = time.monotonic()
            subprocess.run([ROOT / "tools/diagnostics/build/detector_check.pcie",
                            str(args.detector_device), YOLO / "models/BM1684X/yolov8s_int8_1b.bmodel",
                            names, detected, image], stdout=log, stderr=subprocess.STDOUT, check=True, timeout=args.timeout)
        event["detector_process_elapsed_s"] = round(time.monotonic() - start, 4)
        event["matches"] = matched_boxes(detected, image.name, classes, args.target, args.min_score)
        if not event["matches"]:
            event["status"] = "no_match"
        else:
            event["status"] = "review_pending"
            if args.reviewer == "llm":
                count = len(event["matches"])
                best = max(box["score"] for box in event["matches"])
                event["question"] = (f"检测器报告：类别 {args.target}，数量 {count}，最高置信度 {best:.2f}。"
                                     "请用一句中文转述，仅使用给定事实。")
            else:
                event["question"] = f"图中是否能看到 {args.target}？请简短描述你实际看到的内容。"
            save(directory / "event.json", event)
            if not args.detect_only:
                generate(args, directory, event, image)
    except (OSError, ValueError, subprocess.SubprocessError, KeyError) as exc:
        event.update(status="error", failed_stage=event["status"], error=str(exc))
        raise
    finally:
        save(directory / "event.json", event)
    print(event["status"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("image", type=Path)
    parser.add_argument("--reviewer", choices=["llm", "vlm"], default="llm")
    parser.add_argument("--target", default="person", help="COCO class name")
    parser.add_argument("--min-score", type=float, default=0.5)
    parser.add_argument("--detector-device", type=int, default=0)
    parser.add_argument("--review-device", type=int, help="Defaults to the detector device")
    parser.add_argument("--detect-only", action="store_true", help="Save a matching event without loading the large model")
    parser.add_argument("--timeout", type=int, default=300, help="Maximum seconds for each stage, including model load")
    parser.add_argument("--output", type=Path, default=ROOT / "data/results/cascade")
    generation["model_arguments"](parser)
    args = parser.parse_args()
    if args.review_device is None:
        args.review_device = args.detector_device
    if min(args.detector_device, args.review_device) < 0 or not 0.25 <= args.min_score <= 1 or args.timeout < 1:
        parser.error("Use nonnegative device IDs, an event score in [0.25,1] and a positive timeout")
    if not args.image.is_file():
        parser.error(f"Image not found: {args.image}")
    try:
        run(args)
    except (ValueError, OSError, subprocess.SubprocessError, KeyError) as exc:
        sys.exit(str(exc))
