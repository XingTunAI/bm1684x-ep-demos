"""Single-question runners shared by the text, vision and cascade demos."""
import argparse
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parents[2]
SAMPLES = ROOT / "third_party/sophon-demo/sample"
VLM = SAMPLES / "Qwen2_5-VL"


def model_arguments(parser):
    parser.add_argument("--sample-dir", type=lambda p: Path(p).resolve(), help="Official Qwen or Qwen2_5-VL sample directory")
    parser.add_argument("--model", type=lambda p: Path(p).resolve(), help="Path to a matching single-device bmodel")


def generate(args, directory, event, image=None):
    if args.reviewer == "llm":
        qwen = args.sample_dir or SAMPLES / "Qwen"
        model = args.model or qwen / "models/BM1684X/qwen2.5-1.5b_int4_seq512_1dev.bmodel"
        command = [qwen / "cpp/qwen_bmlib/qwen_bmlib.pcie", "--bmodel_path", model,
                   "--tokenizer_path", qwen / "python/token_config/tokenizer.json",
                   "--dev_id", str(args.review_device)]
        cwd = directory
        stop = "exit"
        labels = ("first token latency", "speed")
        status = "reported"
    else:
        vlm = args.sample_dir or VLM
        model = args.model or vlm / "models/BM1684X/qwen2.5-vl-3b-instruct-awq_w4bf16_seq2048_bm1684x_1dev_20250428_143625.bmodel"
        vision = [{"type": "image_url", "image_url": {"url": str(image)}, "max_side": 420}]
        command = [sys.executable, "qwen2_5_vl.py", "--dev_id", str(args.review_device),
                   "--bmodel_path", model, "--vision_inputs", json.dumps(vision)]
        cwd = vlm / "python"
        stop = "q"
        labels = ("FTL", "TPS")
        status = "reviewed"
    if not model.is_file():
        raise ValueError(f"Missing {args.reviewer.upper()} weights: {model}")
    log_path = directory / "review.log"
    start = time.monotonic()
    with log_path.open("w", encoding="utf-8") as log:
        subprocess.run(command, cwd=cwd, input=event["question"] + "\n" + stop + "\n",
                       encoding="utf-8", stdout=log, stderr=subprocess.STDOUT,
                       check=True, timeout=args.timeout)
    elapsed = time.monotonic() - start
    transcript = log_path.read_text(encoding="utf-8", errors="replace")
    pattern = (rf"\bAnswer:\s*(.*?)\n+{labels[0]}:\s*([\d.]+) s\s*"
               rf"\n{labels[1]}:\s*([\d.]+) token/s")
    answer = re.search(pattern, transcript, re.DOTALL)
    if not answer or not answer[1].strip():
        raise ValueError("No complete model answer; see review.log")
    event.update(status=status, answer=answer[1].strip(), model=str(model),
                 process_elapsed_s=round(elapsed, 4), first_token_s=float(answer[2]), tokens_per_s=float(answer[3]))


def main(reviewer):
    parser = argparse.ArgumentParser(description="Run one question on a BM1684X and save the answer and timings")
    parser.set_defaults(reviewer=reviewer)
    parser.add_argument("--device", dest="review_device", type=int, default=0)
    parser.add_argument("--question", default=("用中文写四句话，介绍北京的春夏秋冬。" if reviewer == "llm"
                                              else "请用一句中文描述这张图中最显眼的景物。"))
    parser.add_argument("--output", type=Path, default=ROOT / "data/results" / reviewer)
    parser.add_argument("--timeout", type=int, default=300)
    if reviewer == "vlm":
        parser.add_argument("--image", type=Path, default=ROOT / "data/showcase/mckinney-frame72.jpg")
    model_arguments(parser)
    args = parser.parse_args()
    image = args.image.resolve() if reviewer == "vlm" else None
    if args.review_device < 0 or args.timeout < 1 or not args.question.strip() or len(args.question.splitlines()) != 1:
        parser.error("Supply one nonempty question, a nonnegative device and a positive timeout")
    if image and not image.is_file():
        parser.error(f"Image not found: {image}")
    args.output.mkdir(parents=True, exist_ok=True)
    directory = Path(tempfile.mkdtemp(prefix=reviewer + "-", dir=args.output.resolve()))
    print(f"Results: {directory}", flush=True)
    event = {"question": args.question, "device": args.review_device, "reviewer": reviewer}
    if image:
        event["image"] = str(image)
    try:
        generate(args, directory, event, image)
        print(event["answer"])
        print(f'First token: {event["first_token_s"]} s; generation: {event["tokens_per_s"]} token/s')
    except (ValueError, OSError, subprocess.SubprocessError) as exc:
        event.update(status="error", error=str(exc))
        print(exc, file=sys.stderr)
        return 1
    finally:
        (directory / "answer.json").write_text(json.dumps(event, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return 0
