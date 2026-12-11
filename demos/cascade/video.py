#!/usr/bin/env python3
"""Review rate-limited snapshots from a running YOLOv8 stream on a second device."""
import argparse
from collections import Counter, deque
import json
import math
import os
from pathlib import Path
import signal
import subprocess
import sys
import tempfile
import time

from video_report import write_report

ROOT = Path(__file__).resolve().parents[2]


def positive_seconds(value):
    value = float(value)
    if not math.isfinite(value) or value <= 0:
        raise argparse.ArgumentTypeError("expected positive finite seconds")
    return value


def arguments(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=ROOT / "data/showcase/mckinney-2026.mp4",
                        help="Local video file; repeats during the measurement window")
    parser.add_argument("--detector-device", type=int, choices=range(4), default=0)
    parser.add_argument("--review-device", type=int, choices=range(4), default=1)
    parser.add_argument("--reviewer", choices=("vlm", "llm"), default="vlm")
    parser.add_argument("--target", default="bus", help="COCO class, score >= 0.5")
    parser.add_argument("--duration", type=positive_seconds, default=30, help="Detector measurement seconds")
    parser.add_argument("--event-interval", type=positive_seconds, default=5,
                        help="Minimum seconds between repeated detections submitted as events")
    parser.add_argument("--queue-size", type=int, default=1, help="Maximum waiting events, excluding one active review")
    parser.add_argument("--timeout", type=int, default=120, help="Maximum seconds per model invocation")
    parser.add_argument("--output", type=Path, default=ROOT / "data/results/cascade")
    args = parser.parse_args(argv)
    args.input = args.input.resolve()
    if not args.input.is_file():
        parser.error(f"Video file not found: {args.input}")
    if args.queue_size < 0 or args.timeout < 1:
        parser.error("Queue size must be nonnegative and timeout must be positive")
    return args


def detector_command(args, output):
    return ["bash", str(ROOT / "demos/yolov8/run.sh"), "--devices", str(args.detector_device),
            "--streams", "1", "--input", str(args.input),
            "--mode", "analysis", "--snapshot-class", args.target, "--event-interval", str(args.event_interval),
            "--duration", str(args.duration), "--warmup", "2", "--output", str(output)]


def load_index(index, directory, target):
    data = json.loads(index.read_text(encoding="utf-8"))
    frame = data["frame"]
    if (type(frame) is not int or frame < 0 or index.stem != f"frame-{frame:012d}" or
            data["class"] != target or type(data["score"]) not in (int, float) or not .5 <= data["score"] <= 1):
        raise ValueError(f"Unexpected detection metadata in {index}")
    event = {key: data[key] for key in ("frame", "source_frame", "source_time_s", "class", "score", "box_xyxy",
                                        "roi_xywh", "captured_monotonic_s")}
    if not math.isfinite(event["captured_monotonic_s"]) or not 0 <= event["captured_monotonic_s"] <= time.monotonic():
        raise ValueError(f"Invalid capture clock in {index}")
    event["id"] = index.stem
    for name in ("image", "roi"):
        path = index.parent / data[name]
        expected_name = event["id"] + ("-roi.jpg" if name == "roi" else ".jpg")
        if data[name] != expected_name or not path.is_file() or path.stat().st_size == 0:
            raise ValueError(f"Missing or invalid {name} in {index}")
        event[name] = path.relative_to(directory).as_posix()
    return event


def review_command(args, event, directory, output):
    if args.reviewer == "vlm":
        question = "用一句中文描述画面中最显眼的目标及其外观。无法确认的细节请省略。"
    else:
        question = f"检测器本次抓拍一个目标，类别 {args.target}，置信度 {event['score']:.2f}。请用一句中文转述，仅使用给出的事实。"
    command = [sys.executable, str(ROOT / "demos" / args.reviewer / "run.py"),
               "--device", str(args.review_device), "--question", question,
               "--timeout", str(args.timeout), "--output", str(output)]
    if args.reviewer == "vlm":
        command.extend(["--image", str(directory / event["roi"])])
    return command


def start(command, log):
    with log.open("wb") as stream:
        return subprocess.Popen(command, cwd=ROOT, stdin=subprocess.DEVNULL, stdout=stream,
                                stderr=subprocess.STDOUT, start_new_session=os.name == "posix")


def stop(process):
    if process is None or process.poll() is not None:
        return
    def send(force):
        try:
            if os.name == "posix":
                os.killpg(process.pid, signal.SIGKILL if force else signal.SIGTERM)
            elif force:
                process.kill()
            else:
                process.terminate()
        except ProcessLookupError:
            pass

    send(False)
    try:
        process.wait(timeout=30)  # YOLO's launcher owns and reaps its separate worker groups.
    except subprocess.TimeoutExpired:
        send(True)
        process.wait()


class Reviews:
    def __init__(self, args, directory):
        self.args, self.directory = args, directory
        self.events = []
        self.pending = deque()
        self.active = None
        self.seen = set()

    def start_review(self, event):
        folder = self.directory / "reviews" / event["id"]
        folder.mkdir(parents=True)
        event["review_directory"] = folder.relative_to(self.directory).as_posix()
        event["queue_wait_s"] = round(time.monotonic() - event["enqueued_monotonic_s"], 4)
        event["status"] = "reviewing"
        self.active = (start(review_command(self.args, event, self.directory, folder), folder / "launcher.log"), event)

    def capture(self, index):
        if index in self.seen:
            return False
        event = load_index(index, self.directory, self.args.target)
        self.seen.add(index)
        self.events.append(event)
        if self.active and len(self.pending) >= self.args.queue_size:
            event.update(status="dropped", reason="queue_full")
        else:
            event.update(status="queued", enqueued_monotonic_s=time.monotonic())
            if self.active:
                self.pending.append(event)
            else:
                self.start_review(event)
        return True

    def poll(self):
        if self.active is None:
            return False
        process, event = self.active
        if process.poll() is None:
            return False
        self.active = None
        folder = self.directory / event["review_directory"]
        try:
            files = list(folder.glob(f"{self.args.reviewer}-*/answer.json"))
            if len(files) != 1:
                raise ValueError(f"Expected one answer.json, found {len(files)}; see {event['review_directory']}/launcher.log")
            result = json.loads(files[0].read_text(encoding="utf-8"))
            if process.returncode != 0 or result.get("status") not in ("reported", "reviewed"):
                raise ValueError(result.get("error") or f"Reviewer exit code {process.returncode}")
            if not isinstance(result.get("answer"), str) or not result["answer"].strip():
                raise ValueError("Empty model answer")
            event.update({key: result[key] for key in ("answer", "model", "first_token_s", "tokens_per_s", "process_elapsed_s")})
            event.update(status="reviewed", event_to_answer_s=round(time.monotonic() - event["captured_monotonic_s"], 4))
        except (OSError, ValueError, KeyError) as exc:
            event.update(status="failed", error=str(exc))
        if self.pending:
            self.start_review(self.pending.popleft())
        return True

    def cancel(self):
        if self.active:
            stop(self.active[0])
        for event in self.events:
            if event["status"] in ("reviewing", "queued"):
                event.update(status="cancelled")
        self.pending.clear()
        self.active = None


def publish(directory, summary, reviews):
    statuses = Counter(e["status"] for e in reviews.events)
    summary["counts"] = {"captured": len(reviews.events), **{k: statuses[k] for k in
                          ("reviewed", "dropped", "failed", "cancelled", "queued", "reviewing")}}
    temp = directory / "summary.json.tmp"
    temp.write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    temp.replace(directory / "summary.json")
    write_report(directory, summary)


def run(args):
    args.output.mkdir(parents=True, exist_ok=True)
    directory = Path(tempfile.mkdtemp(prefix="video-", dir=args.output.resolve()))
    print(f"Results: {directory}", flush=True)
    reviews = Reviews(args, directory)
    summary = dict(status="running", input=str(args.input), target=args.target, reviewer=args.reviewer,
                   detector_device=args.detector_device, review_device=args.review_device, queue_size=args.queue_size,
                   duration_s=args.duration, event_interval_s=args.event_interval, events=reviews.events)
    detector = None
    try:
        publish(directory, summary, reviews)
        folder = directory / "detector"
        detector = start(detector_command(args, folder), directory / "detector.log")
        stream = None
        verified = False
        while True:
            code = detector.poll()
            changed = reviews.poll()
            if stream is None:
                stream = next(folder.glob(f"*/device_{args.detector_device}/*/step_01/stream_00"), None)
            if stream:
                # Published indices are immutable; a scan after exit includes the last capture.
                for index in sorted((stream / "events").glob("frame-*.json")):
                    if reviews.capture(index):
                        changed = True
            if code is not None and not verified:
                if code:
                    raise RuntimeError(f"Detector exited with {code}; see detector.log")
                if stream is None:
                    raise ValueError("Detector produced no stream directory")
                worker = json.loads((stream / "worker_summary.json").read_text(encoding="utf-8"))
                if worker["event_count"] != len(reviews.events) or worker["frames_analyzed"] < 1:
                    raise ValueError("Detector frame/event totals do not match the captured indices")
                summary["frames_analyzed"] = worker["frames_analyzed"]
                verified = changed = True
            if verified and reviews.active is None:
                break
            if changed:
                publish(directory, summary, reviews)
            time.sleep(.1)
        summary["status"] = "completed" if reviews.events else "no_match"
        if any(e["status"] == "failed" for e in reviews.events):
            summary.update(status="failed", error="One or more event reviews failed")
    except KeyboardInterrupt:
        summary.update(status="interrupted", error="Interrupted by user")
    except (OSError, ValueError, TypeError, KeyError, RuntimeError, subprocess.SubprocessError) as exc:
        summary.update(status="failed", error=str(exc))
    finally:
        stop(detector)
        reviews.cancel()
        publish(directory, summary, reviews)
    print(summary["status"], flush=True)
    return directory, summary


if __name__ == "__main__":
    def interrupt(_signum, _frame):
        raise KeyboardInterrupt
    signal.signal(signal.SIGTERM, interrupt)
    _, result = run(arguments())
    sys.exit(130 if result["status"] == "interrupted" else int(result["status"] == "failed"))
