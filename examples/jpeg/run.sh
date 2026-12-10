#!/usr/bin/env bash
# 生成一张已知尺寸的测试图，使用 JPU 编码和解码；回读灰度图校验字节数。
set -eu -o pipefail
if [[ $# != 2 || ! $1 =~ ^[0-9]+$ ]]; then
  echo "Usage: bash run.sh DEVICE NEW_OUTPUT.jpg" >&2
  exit 2
fi
ffmpeg=${SOPHON_FFMPEG:-/opt/sophon/sophon-ffmpeg-latest/bin/ffmpeg}
[[ ! -e "$2" ]] || { echo "Output exists: $2" >&2; exit 1; }
"$ffmpeg" -nostdin -n -v error -f lavfi -i testsrc2=size=640x480:rate=1 \
  -frames:v 1 -c:v jpeg_bm -sophon_idx "$1" -is_dma_buffer 0 -qf 85 -f mjpeg "$2"
raw=$(mktemp)
trap 'rm -f -- "$raw"' EXIT
"$ffmpeg" -nostdin -y -v error -c:v jpeg_bm -sophon_idx "$1" -zero_copy 0 -i "$2" \
  -frames:v 1 -pix_fmt gray -f rawvideo "$raw"
bytes=$(wc -c < "$raw")
(( bytes == 640 * 480 )) || { echo "Unexpected grayscale byte count: $bytes" >&2; exit 1; }
echo "device=$1 decoded_gray_bytes=$bytes output=$2"
