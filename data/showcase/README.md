# 随仓展示素材

在仓库根目录运行。视频、两张问答图和效果图均随源码提供。YOLOv8 首次演示可执行 `bash scripts/prepare.sh --showcase`，只准备官方依赖源码、模型与类别，视频使用本目录的短片。

| 文件 | 来源与用途 |
| --- | --- |
| [mckinney-2026.mp4](mckinney-2026.mp4) | 2026-07-03，美国得州麦金尼街口。Ranch9613 拍摄，CC0 1.0。从原作的 1080p 版本转为 H.264、YUV420P、24 FPS、无音轨，保留完整画幅。190 帧，约 7.92 秒。用于解码、录像、实时检测和视频墙 |
| [mckinney-frame72.jpg](mckinney-frame72.jpg) | 上述 MP4 的第 72 帧（从 0 起算），缩至 960×540。用于大小模型协作与视觉问答 |
| [datong-2025.jpg](datong-2025.jpg) | 2025-08-30，大同平城向南望永泰街。Liuxingy 拍摄。截取视频约 2.2 秒处，缩至 960×540。此衍生图使用 CC BY-SA 4.0。用于与近景车辆对照 |
| [mckinney-yolov8.jpg](mckinney-yolov8.jpg) | 板端卡 0 输出 MP4 的第 72 帧，缩至 960×540。标签为类别和置信度。左侧同一辆车有 bus 和较低分的 train 候选，可与原图核对 |
| [mckinney-bus-roi.jpg](mckinney-bus-roi.jpg) | 卡 0 在视频第 0 帧命中 bus，用 VPP 裁剪并用 JPU 写出的 292×234 JPEG |
| [mckinney-web.jpg](mckinney-web.jpg) | 双卡浏览器 Demo 中卡 0 的真实预览，缩小保存 |

街景原作及许可见 [Downtown McKinney, TX Trolley N Kentucky St going in July 2026](https://commons.wikimedia.org/wiki/File:Downtown_McKinney,_TX_Trolley_N_Kentucky_St_going_in_July_2026.webm)、[CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/)。大同原作及许可见 [平城 向南望永泰街](https://commons.wikimedia.org/wiki/File:%E5%B9%B3%E5%9F%8E_%E5%90%91%E5%8D%97%E6%9C%9B%E6%B0%B8%E6%B3%B0%E8%A1%97.webm)、[CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/)。

## 核对输入

在仓库根目录执行 `sha256sum -c data/showcase/SHA256SUMS`。视频时钟、输入尺寸和图像内容会影响检测数量和运行速度。算能官方样片仍用于与历史基准对照。

[板端参数、模型 SHA-256、逐卡帧数及模型回答](board-results.json) · [YOLO26 三帧及官方实现的坐标对照](yolo26-comparison.json)
