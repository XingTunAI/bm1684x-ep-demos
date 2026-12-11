import json
from pathlib import Path
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

with patch.object(sys, "path", [str(Path(__file__).resolve().parents[1]), *sys.path]):
    import video


class Finished:
    def __init__(self, code=0):
        self.returncode = code

    def poll(self):
        return self.returncode


def create_index(folder, frame):
    name = f"frame-{frame:012d}"
    data = dict(frame=frame, source_frame=frame, source_time_s=frame / 24, score=.9,
                roi_xywh=[1, 2, 3, 4], box_xyxy=[1, 2, 4, 6], captured_monotonic_s=time.monotonic(),
                image=name + ".jpg", roi=name + "-roi.jpg")
    data["class"] = "bus"
    for kind in ("image", "roi"):
        (folder / data[kind]).write_bytes(b"mock JPEG")
    index = folder / (name + ".json")
    index.write_text(json.dumps(data))
    return index


class VideoEventTests(unittest.TestCase):
    def simulate(self, frames, queue_size=1, fail=False, mismatched=False):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            video_file = root / "street.mp4"
            video_file.touch()
            args = video.arguments(["--input", str(video_file), "--output", temp, "--reviewer", "vlm",
                                    "--queue-size", str(queue_size)])
            reviews = []

            def launch(cmd, log):
                output = Path(cmd[cmd.index("--output") + 1])
                if cmd[0] == "bash":
                    self.assertIn("--event-interval", cmd)
                    stream = output / "run/device_0/step/step_01/stream_00"
                    folder = stream / "events"
                    folder.mkdir(parents=True)
                    for i in frames:
                        create_index(folder, i)
                    summary = dict(frames_analyzed=101, event_count=len(frames) + int(mismatched))
                    (stream / "worker_summary.json").write_text(json.dumps(summary))
                else:
                    roi = Path(cmd[cmd.index("--image") + 1])
                    self.assertTrue(roi.is_file())
                    self.assertEqual(cmd[cmd.index("--device") + 1], "1")
                    reviews.append(roi.name)
                    dest = output / "vlm-123"
                    dest.mkdir()
                    result = dict(status="reviewed", model="vlm", answer="红色车辆", first_token_s=1,
                                  tokens_per_s=8, process_elapsed_s=2)
                    if fail:
                        result.update(status="error", error="out of memory")
                    (dest / "answer.json").write_text(json.dumps(result))
                    return Finished(int(fail))
                return Finished()

            with patch.object(video, "start", side_effect=launch), patch.object(video.time, "sleep"):
                directory, outcome = video.run(args)
            self.assertEqual(json.loads((directory / "summary.json").read_text(encoding="utf-8")), outcome)
            self.assertTrue((directory / "report.html").is_file())
            return outcome, reviews

    def test_backpressure_and_final_drain(self):
        summary, reviews = self.simulate([1, 2, 3])
        self.assertEqual(summary["status"], "completed")
        self.assertEqual(summary["counts"]["reviewed"], 2)
        self.assertEqual(summary["counts"]["dropped"], 1)
        self.assertEqual(reviews, ["frame-000000000001-roi.jpg", "frame-000000000002-roi.jpg"])
        self.assertEqual(summary["events"][2]["reason"], "queue_full")
        self.assertGreaterEqual(summary["events"][0]["event_to_answer_s"], 0)

    def test_no_match_never_loads_model(self):
        summary, reviews = self.simulate([])
        self.assertEqual((summary["status"], summary["frames_analyzed"], reviews), ("no_match", 101, []))

    def test_capture_count_mismatch_fails(self):
        summary, _ = self.simulate([], mismatched=True)
        self.assertEqual(summary["status"], "failed")

    def test_reviewer_failure_recorded_without_losing_detector_result(self):
        summary, _ = self.simulate([1, 2], queue_size=0, fail=True)
        self.assertEqual((summary["status"], summary["counts"]["failed"], summary["counts"]["dropped"]),
                         ("failed", 1, 1))
        self.assertEqual(summary["events"][0]["error"], "out of memory")

    def test_interruption_marks_inflight_and_pending_events(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            src = root / "street.mp4"
            src.touch()
            args = video.arguments(["--input", str(src), "--output", temp])
            children = []
            def launch(cmd, log):
                child = Finished(None)
                children.append(child)
                if cmd[0] == "bash":
                    folder = Path(cmd[cmd.index("--output") + 1]) / "run/device_0/step/step_01/stream_00/events"
                    folder.mkdir(parents=True)
                    create_index(folder, 1)
                    create_index(folder, 2)
                return child
            with patch.object(video, "start", side_effect=launch), patch.object(video, "stop") as stop, \
                    patch.object(video.time, "sleep", side_effect=KeyboardInterrupt):
                _, summary = video.run(args)
            self.assertEqual((summary["status"], summary["counts"]["cancelled"]), ("interrupted", 2))
            self.assertEqual([call.args[0] for call in stop.call_args_list], children)

    def test_reject_wrong_pair(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            a, b = [create_index(root, i) for i in (1, 2)]
            data = json.loads(a.read_text())
            data["roi"] = json.loads(b.read_text())["roi"]
            a.write_text(json.dumps(data))
            with self.assertRaisesRegex(ValueError, "invalid roi"):
                video.load_index(a, root, "bus")


if __name__ == "__main__":
    unittest.main()
