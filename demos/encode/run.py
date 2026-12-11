"""Measure concurrent 1080p25 SOPHON encoding using a short device-resident frame pool."""

import argparse
import concurrent.futures
import csv
import json
import os
import subprocess
import tempfile
import threading
import time
from pathlib import Path


def run_encoders(args, pool, run):
    # All workers start from the same barrier. The shared clock includes opening,
    # uploading the pool, encoding, draining and finalizing every MP4.
    clock = {}
    gate = threading.Barrier(args.streams, action=lambda: clock.update(start=time.monotonic()))
    frame_count = 25 * args.seconds
    encoder = args.codec + "_bm"

    def worker(index):
        mp4 = run / f"stream_{index:02}.mp4"
        log = mp4.with_suffix(".log")
        command = [
            args.ffmpeg, "-nostdin", "-hide_banner", "-loglevel", "info", "-nostats",
            "-progress", str(mp4.with_suffix(".progress")),
            "-init_hw_device", f"bmcodec=enc:{args.device}", "-filter_hw_device", "enc",
            "-f", "rawvideo", "-pixel_format", "yuv420p", "-video_size", "1920x1080",
            "-framerate", "25", "-i", str(pool),
            "-vf", f"hwupload,loop=loop={args.seconds - 1}:size=25:start=0,setpts=N",
            "-vsync", "0", "-c:v", encoder, "-sophon_idx", str(args.device),
            "-gop_preset", "2", "-g", "25", "-b:v", "4M",
            "-enc-params", f"preset={args.preset}", "-n", str(mp4),
        ]
        gate.wait()
        with log.open("wb") as stderr:
            try:
                status = subprocess.run(command, stdout=stderr, stderr=stderr,
                                        timeout=max(args.seconds * 8, 60)).returncode
            except subprocess.TimeoutExpired:
                status = 124
        seconds = time.monotonic() - clock["start"]
        return {"stream": index, "file": mp4.name, "command": command,
                "encode_exit": status, "seconds_from_start": seconds}

    # Use common wall-clock snapshots of FFmpeg's per-process progress counters.
    # The first and last few seconds are excluded from the steady interval.
    progress = [run / f"stream_{i:02}.progress" for i in range(args.streams)]
    samples = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=args.streams) as executor:
        jobs = [executor.submit(worker, i) for i in range(args.streams)]
        while concurrent.futures.wait(jobs, timeout=0.25).not_done:
            if "start" not in clock:
                continue
            counts = []
            for path in progress:
                lines = path.read_text().splitlines() if path.exists() else []
                counts.append(next((int(line[6:]) for line in reversed(lines)
                                    if line.startswith("frame=") and line[6:].strip().isdigit()), 0))
            samples.append((time.monotonic() - clock["start"], counts))
        rows = [job.result() for job in jobs]
    with (run / "samples.csv").open("w", newline="") as raw:
        writer = csv.writer(raw)
        writer.writerow(["seconds"] + [f"stream_{i:02}" for i in range(args.streams)])
        writer.writerows([seconds, *frames] for seconds, frames in samples)
    active = [(t, counts) for t, counts in samples
              if min(counts) > 0 and max(counts) < frame_count]
    steady = None
    if active:
        window = [(t, counts) for t, counts in active if active[0][0] + 3 <= t <= active[-1][0] - 1]
        if len(window) > 1 and window[-1][0] - window[0][0] >= 5:
            t0, counts0 = window[0]
            t1, counts1 = window[-1]
            steady = {"start_seconds": t0, "end_seconds": t1,
                      "fps_total": (sum(counts1) - sum(counts0)) / (t1 - t0)}
    elapsed = max(row["seconds_from_start"] for row in rows)
    verify_outputs(args, run, rows, frame_count)
    total_fps = sum(row["verified_frames"] for row in rows) / elapsed
    valid = all(row["verified"] for row in rows)
    return {
        "device": args.device, "codec": args.codec, "streams": args.streams, "preset": args.preset,
        "input": str(args.input.resolve()), "input_pool_frames_per_stream": 25,
        "target_fps_per_stream": 25, "target_frames_per_stream": frame_count,
        "nominal_streams": 12, "nominal_fps_total": 300,
        "width": 1920, "height": 1080, "target_bitrate": 4000000, "gop": 25, "gop_preset": 2,
        "group_seconds": elapsed, "steady": steady,
        "verified_fps_total": total_fps, "outputs_valid": valid,
        "passed": valid and args.streams == 12 and total_fps > 300, "results": rows,
    }


def verify_outputs(args, run, rows, frame_count):
    for row in rows:
        path = run / row["file"]
        row.pop("verify_error", None)
        row["verified_frames"] = 0
        row["verified"] = False
        if row["encode_exit"] or not path.is_file():
            continue
        try:
            metadata = subprocess.check_output([
                args.ffprobe, "-v", "error", "-select_streams", "v:0",
                "-show_entries", "stream=codec_name,width,height,avg_frame_rate",
                "-of", "default=noprint_wrappers=1", str(path)], timeout=30, text=True)
            fields = {"codec_name", "width", "height", "avg_frame_rate"}
            stream = dict(line.split("=", 1) for line in metadata.splitlines()
                          if line.partition("=")[0] in fields)
            row["metadata"] = stream
            # Select the host software decoder explicitly. This is outside the encode clock.
            check = subprocess.run([
                args.ffmpeg, "-nostdin", "-v", "error", "-xerror",
                "-progress", "pipe:1", "-c:v", args.codec, "-threads", "2", "-i", str(path),
                "-map", "0:v:0", "-vsync", "0", "-f", "null", "-"],
                stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                timeout=max(args.seconds * 4, 60))
            frames = [int(x.split("=", 1)[1]) for x in check.stdout.splitlines()
                      if x.startswith("frame=")]
            row["verified_frames"] = frames[-1] if frames else 0
            if check.returncode:
                row["verify_error"] = check.stderr[-1200:]
            row["verified"] = (check.returncode == 0 and row["verified_frames"] == frame_count
                               and stream["width"] == "1920" and stream["height"] == "1080"
                               and stream["codec_name"] == args.codec
                               and stream["avg_frame_rate"] == "25/1")
            row["fps"] = row["verified_frames"] / row["seconds_from_start"]
        except (subprocess.SubprocessError, ValueError, IndexError, KeyError) as error:
            row["verify_error"] = str(error)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--device", type=int, default=0)
    parser.add_argument("--streams", type=int, default=12)
    parser.add_argument("--seconds", type=int, default=30, help="encoded video length per stream")
    parser.add_argument("--input", type=Path, default=Path("data/showcase/mckinney-2026.mp4"),
                        help="H.264 clip used to prepare one second of 1080p25 YUV")
    parser.add_argument("--codec", choices=("h264", "hevc"), required=True)
    parser.add_argument("--preset", choices=("fast", "medium", "slow"), default="fast")
    parser.add_argument("--output", type=Path, default=Path("data/results/encode"))
    parser.add_argument("--ffmpeg", default=os.environ.get("SOPHON_FFMPEG", "ffmpeg"))
    parser.add_argument("--ffprobe", default=os.environ.get("SOPHON_FFPROBE", "ffprobe"))
    args = parser.parse_args()
    if args.device < 0 or not 1 <= args.streams <= 32 or args.seconds < 1:
        parser.error("expected a nonnegative device, 1..32 streams and at least 1 second")
    args.output.mkdir(exist_ok=True, parents=True)
    run = Path(tempfile.mkdtemp(prefix=f"{args.codec}-card{args.device}-", dir=args.output))
    print(f"Results: {run}", flush=True)
    with tempfile.TemporaryDirectory(dir=run) as inputs:
        pool = Path(inputs) / "frames.yuv"
        subprocess.run([args.ffmpeg, "-nostdin", "-v", "error", "-c:v", "h264", "-threads", "2",
                        "-i", str(args.input), "-vf", "fps=25,scale=1920:1080", "-frames:v", "25",
                        "-pix_fmt", "yuv420p", "-c:v", "rawvideo", "-threads", "1",
                        "-f", "rawvideo", str(pool)], check=True, timeout=60)
        if pool.stat().st_size != 1920 * 1080 * 3 // 2 * 25:
            raise RuntimeError("Input did not produce 25 complete YUV420P frames")
        summary = run_encoders(args, pool, run)
    (run / "summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    checked = sum(row["verified"] for row in summary["results"])
    print(f"verified_outputs={checked}/{args.streams} "
          f"total={summary['verified_fps_total']:.2f} FPS (nominal test requires >300 FPS) "
          f"passed={summary['passed']}")
    return 0 if summary["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
