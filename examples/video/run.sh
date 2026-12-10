#!/usr/bin/env bash
# 生成 25 帧测试图，通过指定卡编码，再用同卡的硬解码器逐帧解码并校验数量。
set -eu
if [[ $# != 3 || ! $1 =~ ^[0-9]+$ || ! $2 =~ ^(h264|hevc)$ ]]; then
  echo "Usage: bash run.sh DEVICE h264|hevc NEW_OUTPUT.mp4" >&2
  exit 2
fi
ffmpeg=${SOPHON_FFMPEG:-/opt/sophon/sophon-ffmpeg-latest/bin/ffmpeg}
device=$1
codec=${2}_bm
out=$3
[[ ! -e "$out" ]] || { echo "Output exists: $out" >&2; exit 1; }
"$ffmpeg" -nostdin -n -v error -f lavfi -i testsrc2=size=640x480:rate=25 \
  -frames:v 25 -pix_fmt yuv420p -c:v "$codec" -sophon_idx "$device" -is_dma_buffer 0 -f mp4 "$out"
# 解码器的参数要放在 -i 之前。以 framecrc 每个输出帧的一条记录做验证。
set -o pipefail
count=$("$ffmpeg" -nostdin -v error -c:v "$codec" -sophon_idx "$device" -zero_copy 0 -i "$out" \
  -map 0:v:0 -vsync 0 -c:v rawvideo -f framecrc - | awk '/^0,/ {n++} END {print n+0}')
[[ $count == 25 ]] || { echo "Expected 25 frames, got $count" >&2; exit 1; }
echo "device=$device codec=$codec decoded_frames=$count output=$out"
