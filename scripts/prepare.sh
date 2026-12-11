#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"
showcase=0
if [[ "${1:-}" == "--showcase" ]]; then showcase=1; shift; fi
if [[ $# -gt 1 || "${1:-}" == -* ]]; then
  echo "Usage: bash scripts/prepare.sh [--showcase] [existing-sophon-demo-directory]" >&2
  exit 2
fi
SOPHON_DEMO_DIR="${1:-${PROJECT_ROOT}/third_party/sophon-demo}"
SOPHON_DEMO_DIR="$(realpath -m "${SOPHON_DEMO_DIR}")"
SOPHON_DEMO_REPO="${SOPHON_DEMO_REPO:-https://github.com/sophgo/sophon-demo.git}"
SOPHON_DEMO_BRANCH="${SOPHON_DEMO_BRANCH:-release}"

echo "[1/4] Checking build and download tools"
if ! (command -v git && command -v cmake && command -v make && command -v g++ &&
      command -v pkg-config && command -v python3 && python3 -m pip --version) >/dev/null; then
  sudo apt update
  sudo apt install -y git cmake make g++ pkg-config python3 python3-pip
fi

echo "[2/4] Preparing official sophon-demo repository"
YOLO_DIR="${SOPHON_DEMO_DIR}/sample/YOLOv8_plus_det"
if [[ ! -f "${YOLO_DIR}/scripts/download.sh" ]]; then
  if [[ -e "${SOPHON_DEMO_DIR}" ]] && [[ ! -d "${SOPHON_DEMO_DIR}" || -n "$(ls -A -- "${SOPHON_DEMO_DIR}")" ]]; then
    echo "Missing YOLOv8_plus_det in ${SOPHON_DEMO_DIR}. Supply an intact sophon-demo checkout as the first argument." >&2
    exit 2
  fi
  parent="$(dirname "${SOPHON_DEMO_DIR}")"
  mkdir -p "${parent}"
  stage="$(mktemp -d "${parent}/.sophon-demo.XXXXXXXX")"
  trap 'rm -rf -- "${stage}"' EXIT
  for attempt in 1 2 3; do
    if git -c http.version=HTTP/1.1 -c core.autocrlf=false clone --single-branch --depth 1 \
        -b "${SOPHON_DEMO_BRANCH}" "${SOPHON_DEMO_REPO}" "${stage}/try-${attempt}"; then
      mv -T "${stage}/try-${attempt}" "${SOPHON_DEMO_DIR}"
      break
    fi
    echo "Clone attempt ${attempt}/3 failed." >&2
  done
  if [[ ! -f "${YOLO_DIR}/scripts/download.sh" ]]; then
    echo "Copy a complete official checkout to ${SOPHON_DEMO_DIR} and rerun, or pass its existing path to prepare.sh." >&2
    exit 2
  fi
fi

assets=("${YOLO_DIR}/datasets/test_car_person_1080P.mp4"
        "${YOLO_DIR}/datasets/coco.names"
        "${YOLO_DIR}/models/BM1684X/yolov8s_int8_1b.bmodel")
echo "[3/4] Checking official YOLOv8 resources"
if [[ "$showcase" == 0 ]] && [[ ! -s "${assets[0]}" || ! -s "${assets[1]}" || ! -s "${assets[2]}" ]]; then
  pushd "${YOLO_DIR}" >/dev/null
  # Transferred checkouts may use CRLF. Keep the script directory for upstream path discovery.
  if LC_ALL=C grep -q $'\r$' scripts/download.sh; then
    normalized="$(mktemp scripts/.download-XXXXXXXX.sh)"
    (trap 'rm -f -- "${normalized}"' EXIT
     sed 's/\r$//' scripts/download.sh >"${normalized}"
     bash "${normalized}" --BM1684X)
  else
    bash scripts/download.sh --BM1684X
  fi
  popd >/dev/null
fi

# The upstream script skips an entire resource directory if a previous download created it.
# Recover individual missing files in a private directory before publishing them.
repair_asset() (
  set -e
  dest="$1"
  url="$2"
  member="${3:-}"
  [[ -s "$dest" ]] && exit 0
  mkdir -p "$(dirname "$dest")"
  scratch="$(mktemp -d "$(dirname "$dest")/.ep-download.XXXXXXXX")"
  trap 'rm -rf -- "$scratch"' EXIT
  cd "$scratch"
  python3 -c "import dfss" 2>/dev/null || python3 -m pip install dfss
  python3 -m dfss --url="$url"
  file="${url##*/}"
  if [[ -n "$member" ]]; then
    tar -xOf "$file" "$member" > recovered
    file=recovered
  fi
  [[ -s "$file" ]] || { echo "Downloaded resource is empty: $url" >&2; exit 2; }
  mv -f -- "$file" "$dest"
)
if [[ "$showcase" == 0 ]]; then
  repair_asset "${assets[0]}" open@sophgo.com:sophon-demo/common/test_car_person_1080P.mp4
fi
repair_asset "${assets[1]}" open@sophgo.com:sophon-demo/common/coco.names
repair_asset "${assets[2]}" open@sophgo.com:sophon-demo/YOLOv8_plus_det/BM1684X.tar.gz \
  BM1684X/yolov8s_int8_1b.bmodel

if [[ "$showcase" == 1 ]]; then
  assets[0]="${PROJECT_ROOT}/data/showcase/mckinney-2026.mp4"
fi
echo "[4/4] Checking expected files"
for asset in "${assets[@]}"; do
  [[ -s "${asset}" ]] || { echo "Missing or empty: ${asset}" >&2; exit 2; }
done

echo
echo "YOLOv8 demo assets are ready:"
printf '  %s\n' "${assets[@]}"
