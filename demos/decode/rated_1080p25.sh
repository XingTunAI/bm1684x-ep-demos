#!/usr/bin/env bash
# Build two matching inputs before measuring the decoder on a single card.
set -euo pipefail

repo=$(cd -- "$(dirname -- "$0")/../.." && pwd)
device=${1:-0}
output_root=${2:-"$repo/data/results/decode-rated"}
if [[ ! $device =~ ^[0-9]+$ || $# -gt 2 ]]; then
  echo "Usage: bash demos/decode/rated_1080p25.sh [device] [output-directory]" >&2
  exit 2
fi
mkdir -p -- "$output_root"
output_root=$(cd -- "$output_root" && pwd)
work=$(mktemp -d "$output_root/run-XXXXXXXX")
echo "Inputs and reports: $work"
for codec in h264 hevc; do
  encoder=h264_bm
  if [[ $codec == hevc ]]; then encoder=h265_bm; fi
  ffmpeg -nostdin -hide_banner -loglevel error -c:v h264 -threads 3 \
    -i "$repo/data/showcase/mckinney-2026.mp4" -an -vf fps=25 -pix_fmt yuv420p \
    -c:v "$encoder" -sophon_idx "$device" -is_dma_buffer 0 -b:v 4M -g 48 \
    "$work/$codec-short.mp4"
  # Repeat packets before the test so the workers can read without seeking.
  ffmpeg -nostdin -hide_banner -loglevel error -stream_loop 19 \
    -i "$work/$codec-short.mp4" -map 0:v:0 -c:v copy -an "$work/$codec.mp4"
done
status=0
for codec in h264 hevc; do
  if bash "$repo/demos/decode/run.sh" --device "$device" --steps 32 --codec "$codec" \
    --input "$work/$codec.mp4" --target-fps 25 --throughput \
    --warmup 6 --duration 30 --window 30 --measure-only --output "$work/$codec"; then
    python3 "$repo/demos/decode/rated_result.py" "$work/$codec"/* || status=1
  else
    status=1
  fi
done
exit "$status"
