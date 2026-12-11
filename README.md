# RK3588 + BM1684X EP Demo

程序运行在 RK3588 上，通过 PCIe 选择一张 BM1684X 卡，调用视频编解码、图像处理和模型推理。首次使用可以先确认主控能读写算力卡，也可以直接运行一路视频检测。

![2026 年街景实拍，卡 0 的 YOLOv8 带框录像截图](data/showcase/mckinney-yolov8.jpg)

[下载 7.92 秒的街景样片与对照图](data/showcase/README.md) · [自己录制同一段带框视频或抓拍公交车](demos/yolov8/README.md#带框录像与事件抓拍)

## 第一次拿到设备

通过串口、ADB 或 SSH 登录 **RK3588 主控**，在板端运行 `bm-smi --noloop`，记下卡号。下面的示例使用卡 0。首次连接、取得源码和检查 SDK 的步骤见[环境准备](docs/setup.md#从电脑进入设备)。

| 我想先做什么 | 从哪里开始 | 成功时能看到什么 |
| --- | --- | --- |
| 接着 HDMI，看一路车辆和行人检测 | [单卡首次运行](demos/hdmi_wall/docs/single-device.md#首次运行) | 随仓街景持续播放，检测框跟随目标，终端给出结果目录 |
| 没接显示器，用电脑看同一路检测 | [浏览器预览](demos/hdmi_wall/README.md#无显示器运行) | 打开板端地址即可看卡 0 的画面。添加第二张卡后可切页 |
| 把 SDK 接进自己的 C++ 工程 | [查卡号并验证主机与卡之间的数据读写](examples/README.md#从源码到第一次调用) | 显示卡号和芯片 ID，内存示例打印 `verified_bytes=4096` |

完整步骤可按任务查阅 [EP 使用指南分章目录](docs/bm1684x-pcie-ep-guide.md)，或下载 [EP 使用指南 PDF](docs/bm1684x-pcie-ep-guide.pdf)。首次接触算能平台，可先读[主控、加速卡与 SDK 的分工](docs/sophon-basics.md)。

## 选择示例

- [应用与性能 Demo](demos/README.md)，运行编解码、检测、视频墙、LLM、VLM 和大小模型协作。
- [C++ SDK 样例](examples/README.md)，检查设备读写、图像处理、模型推理和视频转码等单项功能。
- [SoC 到 PCIe 迁移指南](https://github.com/depthgo/bm1684x-soc-to-pcie)，将已有算法接入 PCIe 算力卡。

性能数据、故障排查和历次板测可按问题查阅[文档导航](docs/README.md)。
