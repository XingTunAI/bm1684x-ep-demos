#!/usr/bin/env bash
# Build the official Python extension natively on RK3588 using the board's PCIe SDK.
set -euo pipefail
if [[ $# != 1 || ! -f "$1/build_unix.cmake" ]]; then
  echo "Usage: bash demos/vlm/build_sail.sh /path/to/sophon-sail" >&2
  exit 2
fi
python_bin="$(python3 -c 'import sys; assert sys.prefix != sys.base_prefix, "Activate a Python virtual environment"; print(sys.executable)')"
src="$(realpath "$1")"
build="${BUILD_DIR:-$src/build-rk3588-pcie}"
cmake -S "$src" -B "$build" -DBUILD_TYPE=pcie -DCMAKE_BUILD_TYPE=Release \
  -DPYTHON_EXECUTABLE="$python_bin" -DINSTALL_PREFIX="$build/install"
cmake --build "$build" --target pysail --parallel "${BUILD_JOBS:-2}"
suffix="$("$python_bin" -c 'import sysconfig; print(sysconfig.get_config_var("EXT_SUFFIX"))')"
package="$("$python_bin" -c 'import sysconfig;print(sysconfig.get_path("platlib"))')/sophon"
mkdir -p "$package"
install -m 755 "$build/lib/sail$suffix" "$package/sail$suffix"
"$python_bin" -c 'from sophon import sail; print(sail.EngineLLM, sail.Bmcv)'
