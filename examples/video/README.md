# C++ 单路视频转码与回读

在板端仓库根目录执行。以下命令使用随仓麦金尼街景短片。卡号以 `bm-smi --noloop` 为准。

```bash
bash examples/build.sh
video=data/showcase/mckinney-2026.mp4
out=$(mktemp -d)
examples/build/video 0 "$video" h264 "$out/h264"
examples/build/video 0 "$video" hevc "$out/hevc"
echo "$out"
```

每条命令各生成一个 `clip.mp4`。对于这份样片，两次终端输出都应包含 `verified_frames=25`。用下面的命令查看实际编码格式，分别应显示 `h264` 和 `hevc`。

```bash
for codec in h264 hevc; do
  ffprobe -v error -select_streams v:0 -show_entries stream=codec_name,width,height "$out/$codec/clip.mp4"
done
```

## 读源码时看哪三步

1. `reader.open` 或构造函数中的设备编号决定使用哪张卡解码。第一帧提供尺寸，输入的 FPS 用于创建输出视频。
2. `writer.open` 设置编码格式、尺寸、帧率与卡号。循环里的 `writer.write` 提交每一帧。
3. `writer.release` 排空编码器并完成 MP4 封装。重新打开成品后，程序比较实际可解码帧数与提交数。想得到带检测框的录像，可接着读[YOLOv8 单卡编码](../../demos/yolov8/README.md#带框录像与事件抓拍)。[完整 C++ 源码](main.cpp)

2026-12-11 另用 `data/showcase/mckinney-2026.mp4` 在卡 0 测得 H.264 和 H.265 分别用时 5.421 秒和 5.364 秒，计入打开、转码和回读。两次 ffprobe 均实际解码出 25 帧、1920×1080；码流分别为 h264 和 hevc。

## 单卡 12 路独立编码

测量多路总吞吐请进入[多路编码 Demo](../../demos/encode/README.md)。
