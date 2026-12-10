#!/usr/bin/env bash
# 在 RK3588 板端构建。每条命令也可以单独复制使用。
set -eu
cd "$(dirname "$0")"
sdk=${SOPHON_SDK:-/opt/sophon/libsophon-current}
flags=(-std=c++11 -O2 -Wall -Wextra "-I$sdk/include" "-L$sdk/lib" "-Wl,-rpath,$sdk/lib")
mkdir -p build
g++ "${flags[@]}" device_info/main.cpp -lbmlib -o build/device_info
g++ "${flags[@]}" memory/main.cpp -lbmlib -o build/memory
g++ "${flags[@]}" bmcv/main.cpp -lbmcv -lbmlib -o build/bmcv
g++ "${flags[@]}" inference/main.cpp -lbmrt -lbmlib -o build/inference
g++ "${flags[@]}" jpeg/main.cpp -lbmcv -lbmlib -o build/jpeg
opencv=${SOPHON_OPENCV:-/opt/sophon/sophon-opencv-latest}
media=${SOPHON_MEDIA:-/opt/sophon/sophon-ffmpeg-latest}
g++ "${flags[@]}" "-I$opencv/include/opencv4" "-I$media/include" "-L$opencv/lib" \
  "-Wl,-rpath,$opencv/lib" video/main.cpp -lopencv_videoio -lopencv_core -o build/video
