import json
import runpy
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch


generate = runpy.run_path(str(Path(__file__).resolve().parents[1] / "run.py"))["generate"]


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
