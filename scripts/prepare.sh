#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"
showcase=0
if [[ "${1:-}" == "--showcase" ]]; then showcase=1; shift; fi
if [[ $# -gt 1 || "${1:-}" == -* ]]; then
  cat >&2 <<'USAGE'
Usage: bash scripts/prepare.sh [--showcase] [existing-sophon-demo-directory]
Fresh checkouts use the tested commit. Set SOPHON_DEMO_REF to select a different
commit, tag or branch; SOPHON_DEMO_BRANCH is also accepted. An existing checkout
or exported source directory is reused in place.
USAGE
  exit 2
fi
SOPHON_DEMO_DIR="${1:-${PROJECT_ROOT}/third_party/sophon-demo}"
SOPHON_DEMO_DIR="$(realpath -m "${SOPHON_DEMO_DIR}")"
SOPHON_DEMO_REPO="${SOPHON_DEMO_REPO:-https://github.com/sophgo/sophon-demo.git}"
ref="${SOPHON_DEMO_REF:-${SOPHON_DEMO_BRANCH:-4ecbee3753df19ba93211934eff1f13e47553d44}}"

echo "[1/4] Checking build and download tools"
if ! (command -v git && command -v cmake && command -v make && command -v g++ &&
      command -v pkg-config && command -v python3 && python3 -m pip --version) >/dev/null; then
  sudo apt update
  sudo apt install -y git cmake make g++ pkg-config python3 python3-pip
fi

echo "[2/4] Preparing official sophon-demo repository"
sample=sample/YOLOv8_plus_det
if [[ ! -f "${SOPHON_DEMO_DIR}/${sample}/scripts/download.sh" ]]; then
  if [[ -e "${SOPHON_DEMO_DIR}" ]] && [[ ! -d "${SOPHON_DEMO_DIR}" || -n "$(ls -A -- "${SOPHON_DEMO_DIR}")" ]]; then
    echo "Missing YOLOv8_plus_det in ${SOPHON_DEMO_DIR}. Supply an intact sophon-demo checkout as the first argument." >&2
    exit 2
  fi
  parent="$(dirname "${SOPHON_DEMO_DIR}")"
  mkdir -p "${parent}"
  stage="$(mktemp -d "${parent}/.sophon-demo.XXXXXXXX")"
  trap 'rm -rf -- "${stage}"' EXIT
  git init -q "${stage}/checkout"
  git -C "${stage}/checkout" remote add origin "${SOPHON_DEMO_REPO}"
  for attempt in 1 2 3; do
    if git -C "${stage}/checkout" -c http.version=HTTP/1.1 fetch --depth=1 --no-tags origin "${ref}"; then
      git -C "${stage}/checkout" -c core.autocrlf=false checkout -q --detach FETCH_HEAD
      if [[ ! -f "${stage}/checkout/${sample}/scripts/download.sh" ]]; then
        echo "Requested ref ${ref} does not contain ${sample}." >&2
        exit 2
      fi
      # Another preparation can finish while fetch is in flight.
      mv -T "${stage}/checkout" "${SOPHON_DEMO_DIR}" || [[ -f "${SOPHON_DEMO_DIR}/${sample}/scripts/download.sh" ]]
      break
    fi
    echo "Fetch attempt ${attempt}/3 failed for ${ref}." >&2
  done
  if [[ ! -f "${SOPHON_DEMO_DIR}/${sample}/scripts/download.sh" ]]; then
    echo "Copy a complete official checkout to ${SOPHON_DEMO_DIR} and rerun, or pass its existing path to prepare.sh." >&2
    exit 2
  fi
fi
if [[ -e "${SOPHON_DEMO_DIR}/.git" ]]; then
  echo "Using sophon-demo commit: $(git -C "${SOPHON_DEMO_DIR}" rev-parse HEAD)"
else
  echo "Using exported sophon-demo source: ${SOPHON_DEMO_DIR}"
fi

echo "[3/4] Verifying YOLOv8 resources and acquiring missing or corrupt files"
args=("${SOPHON_DEMO_DIR}/${sample}")
if [[ "$showcase" == 1 ]]; then
  (cd "${PROJECT_ROOT}" && sha256sum -c data/showcase/SHA256SUMS)
  args+=(--showcase)
fi
python3 "${SCRIPT_DIR}/prepare_assets.py" "${args[@]}"

echo "[4/4] YOLOv8 demo assets are ready"
