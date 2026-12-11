# 在指定卡上编码 H.264 或 H.265

给程序一段已有视频。RK3588 选择一张 BM1684X，程序读取最多 25 帧，把它们编码成 MP4，再重新解码成品并核对帧数。这是用 C++ 学习 `VideoCapture` 和 `VideoWriter` 的最小示例。

## 从官方样片开始

在板端仓库根目录执行。先按[资源说明](../../data/README.md#官方资源)准备官方样片。卡号以 `bm-smi --noloop` 为准。

```bash
bash examples/build.sh
video=third_party/sophon-demo/sample/YOLOv8_plus_det/datasets/test_car_person_1080P.mp4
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

2026-12-11 另用 `data/showcase/mckinney-2026.mp4` 在卡 0 测得 H.264 和 H.265 分别用时 5.421 秒和 5.364 秒，计入打开、转码和回读。两次 ffprobe 均实际解码出 25 帧、1920×1080；码流分别为 h264 和 hevc。可将本页命令的输入替换为这段[随仓街景](../../data/showcase/README.md)。
