import json
import runpy
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch


runner = runpy.run_path(str(Path(__file__).resolve().parents[1] / "run.py"))
generate = runner["generate"]


class CascadeTests(unittest.TestCase):
    def test_detector_output_gates_review_and_records_failures(self):
        bus = {"category_id": 1, "score": 0.5, "bbox": [0, 0, 24, 20]}
        cases = [
            ("input.jpg", [bus], "review_pending"),
            ("input.jpg", [], "no_match"),
            ("input.jpg", [{**bus, "score": 0.49}], "no_match"),
            ("other.jpg", [bus], "error"),
            ("input.jpg", [{**bus, "score": None}], "error"),
            ("input.jpg", [{**bus, "bbox": [0, 0, 24, 0]}], "error"),
        ]
        for name, boxes, expected in cases:
            with self.subTest(name=name, boxes=boxes), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                names = root / "datasets/coco.names"
                names.parent.mkdir()
                names.write_text("person\nbus\n")
                image = root / "street.jpg"
                image.write_bytes(b"demo fixture")
                args = SimpleNamespace(image=image, detector_device=0, review_device=1, reviewer="llm",
                                       target="bus", min_score=0.5, detect_only=True, timeout=5, output=root)

                def detect(command, **options):
                    command[-2].write_text(json.dumps([{"image_name": name, "bboxes": boxes}]))

                run = runner["run"]
                with patch.dict(run.__globals__, YOLO=root), patch("subprocess.run", detect):
                    if expected == "error":
                        with self.assertRaises(ValueError):
                            run(args)
                    else:
                        run(args)
                result, = root.glob("event-*/event.json")
                event = json.loads(result.read_text(encoding="utf-8"))
                self.assertEqual(event["status"], expected)
                self.assertGreaterEqual(event["detector_process_elapsed_s"], 0)
                if expected == "error":
                    self.assertEqual(event["failed_stage"], "detecting")
                else:
                    self.assertEqual(event["matches"], [bus] if expected == "review_pending" else [])


class ReviewTests(unittest.TestCase):
    def test_vlm_receives_the_preserved_image_and_selected_device(self):
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp)
            model = directory / "models/BM1684X/qwen2.5-vl-3b-instruct-awq_w4bf16_seq2048_bm1684x_1dev_20250428_143625.bmodel"
            model.parent.mkdir(parents=True)
            model.touch()
            image = directory / "two people.jpg"
            event = {"question": "画面中有人吗？"}
            args = SimpleNamespace(sample_dir=None, model=None, reviewer="vlm", review_device=1, timeout=60)

            def fake_run(command, **options):
                self.assertEqual(command[command.index("--dev_id") + 1], "1")
                media = json.loads(command[command.index("--vision_inputs") + 1])
                self.assertEqual(media[0]["image_url"]["url"], str(image))
                self.assertEqual(options["input"], "画面中有人吗？\nq\n")
                options["stdout"].write("Answer: 图中有人。\nFTL: 0.31 s\nTPS: 7.89 token/s\n")

            with patch.dict(generate.__globals__, VLM=directory), patch("subprocess.run", fake_run):
                generate(args, directory, event, image)
            self.assertEqual(event["status"], "reviewed")
            self.assertEqual(event["answer"], "图中有人。")
            self.assertEqual(event["first_token_s"], 0.31)

    def test_empty_vlm_answer_is_an_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp)
            args = SimpleNamespace(sample_dir=None, model=None, reviewer="vlm", review_device=0, timeout=3)
            with patch.object(Path, "is_file", return_value=True), patch("subprocess.run"):
                with self.assertRaisesRegex(ValueError, "No complete model answer"):
                    generate(args, directory, {"question": "test"}, directory / "input.jpg")
