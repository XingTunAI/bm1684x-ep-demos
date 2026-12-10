# RK3588 + BM1684X EP Demo

本仓库演示如何在 RK3588 Linux 主机上通过 PCIe 调用 BM1684X。可从单个 SDK 接口开始，也可以运行目标检测和多卡视频墙，通过 HDMI 或局域网浏览器查看结果。

[BM1684X PCIe EP 使用指南](docs/bm1684x-pcie-ep-guide.md) · [使用指南 PDF](docs/bm1684x-pcie-ep-guide.pdf) · [算能平台入门](docs/sophon-basics.md)

[环境准备](docs/setup.md) · [模型与素材](data/README.md) · [文档导航](docs/README.md) · [性能说明](docs/performance-overview.md)

## 第一次拿到设备

RK3588 负责运行业务程序，BM1684X 负责视频解码、图像处理和推理。先在板端运行 `bm-smi --noloop` 确认卡数和卡号，再在本仓库选一个演示入口。

| 开发任务 | 从这里开始 | 如何确认结果 |
| --- | --- | --- |
| 第一次调用设备 | [基础 SDK 示例](examples/README.md) | 枚举卡号，把 4096 字节上传再读回，逐字节核对 |
| 把 SDK 接入自己的 C++ 工程 | [选取源码与链接依赖](examples/README.md#移植到自己的程序) | 分别核对图像像素、编码帧数或模型输出形状 |
| HDMI 上的一路车辆检测 | [单卡首次运行](demos/hdmi_wall/docs/single-device.md#首次运行) | 视频持续播放，车辆经过时检测框随画面更新 |
| 电脑或手机上的双卡视频墙 | [网页启动命令和板端依赖](demos/hdmi_wall/README.md#无显示器运行) | 在浏览器切换卡页，两张卡各自的画面持续更新 |
| 增加路数后每卡能跑多快 | [多设备运行](demos/hdmi_wall/docs/multi-device.md) · [指标说明](docs/performance-overview.md) | 在同一模型和输入下，对照每卡总吞吐和每路检测速度 |

已有 BM1684X SoC 算法、准备修改自己的工程时，再使用独立的 [bm1684x-soc-to-pcie 迁移指南](https://github.com/XingTunAI/bm1684x-soc-to-pcie)。其中的 100 帧对照样例用于检查迁移前后的检测结果。

## 运行 Demo

| 用途 | 入口 |
|---|---|
| 多卡 HDMI 视频墙、展示与压测 | [HDMI 视频墙](demos/hdmi_wall/README.md) |
| YOLOv8 单卡 / 多卡视频检测 | [YOLOv8](demos/yolov8/README.md) |
| YOLO26 单卡 / 多卡视频检测 | [YOLO26](demos/yolo26/README.md) |
| 单独检查硬件解码 | [解码 Demo](demos/decode/README.md) |
| 排查计算、回传与解码性能 | [诊断工具：按问题选择](tools/diagnostics/README.md) |

先按设备厂商为本机固件提供的版本清单准备 SDK，再按环境说明获取模型和素材。以下命令在板端仓库根目录运行，设备编号以实际查询为准：

```bash
# 自动识别当前连接的 1–4 张卡，正式运行五分钟。
# 需要先配置 HDMI 显示环境，并确认所选设备空闲。
bash demos/hdmi_wall/showcase.sh --devices auto --streams 8 --duration 300 \
  --preview-fps -1 --display-fps 30

# 提前结束由该入口启动的任务。
bash demos/hdmi_wall/showcase.sh --stop
```

也可手动选择设备：`--devices 0`（单卡）、`--devices 0,1`（双卡）、`--devices 0,1,2`（三卡）、`--devices 0,1,2,3`（四卡）。这些编号仅作示例，可使用实际存在的不连续编号；一次只运行其中一种配置。`--streams 16` 可将每卡路数改为 16。

上面的命令使用每卡 8 路，取消单路预览限频，并将播放器刷新率设为 30 FPS；本轮每路预览提交约 24 FPS。16 / 24 路分别约 17–18 / 11–12 FPS；32 路约 7.5–8.7 FPS，保留多路展示用途，但达不到源视频 24 FPS 的流畅度。[4 / 8 / 16 / 24 / 32 路效果](demos/hdmi_wall/docs/layouts.md)。

showcase 默认采用线性解码输出、8 块额外缓冲、官方 1080p24 素材、每卡 8 路、预览不限频、播放器 30 FPS。复现旧吞吐配置须显式使用 `--streams 32 --preview-fps 3 --display-fps 10`；32 路用于容量展示，不代表每路达到源帧率。完整配置与素材限制见[运行说明](demos/hdmi_wall/docs/linear-materials.md)。

展示使用 `--mode showcase`（默认每卡 8 路、预览不限频）；固定负载压测使用 `--mode stress`（默认每卡 32 路、预览 3 FPS、提前 EOF 报错）。两者目的和验收指标不同，见[两种用途](demos/hdmi_wall/docs/showcase.md#两种用途)。

## 已记录的测试结果

2026-09-29，三卡各 32 路、每卡正式 300 秒：两张 PCIe2 ×1 卡分别为 **278.10 / 280.91 FPS**，一张 PCIe3 ×1 卡为 **281.09 FPS**。96 路都有检测结果，卡 0 有年龄超限丢帧。详见[三卡测试记录](demos/hdmi_wall/docs/three-card.md)。

这些是每卡全部通道合计的检测速度，平均每路约 8.7–8.8 FPS；各通道独立读取同一本地视频。三卡结果只代表本次配置；四卡尚未上板验证，不能按单卡结果直接相乘。五分钟测试不代表四小时稳定性或独立网络摄像头验收。[指标解释](docs/performance-overview.md) · [完整数据与历史对照](demos/hdmi_wall/docs/current-data.md) · [线性输出优化机制](docs/vpp-root-cause.md)

## HDMI 画面

![历史双卡视频墙截图](demos/hdmi_wall/images/hdmi-wall-decode-metrics.png)

上图为历史双卡界面，不是本次三卡测试截图。各卡分页显示，切页时其他卡继续处理。截图来源见[素材与历史记录](demos/hdmi_wall/docs/results.md#截图素材)。

## 目录

```text
bm1684x-ep-demos/
├── README.md                         项目入口与运行示例
├── examples/                         六个独立 C++ 调用示例、编译入口与移植说明
├── demos/                            Demo 入口与源码
│   ├── common/                       共用解码与设备处理
│   ├── decode/                       硬件解码 Demo
│   ├── hdmi_wall/                    多路视频墙与压力测试
│   │   ├── detector/                 检测实现
│   │   ├── docs/                     配置、测试结果与历史记录
│   │   ├── images/                   展示截图
│   │   └── tests/                    功能测试
│   ├── yolov8/                       YOLOv8 检测入口
│   └── yolo26/                       YOLO26 检测入口
├── data/
│   ├── README.md                     资源准备说明
│   ├── sdk/sophon-debs-0.5.1_LTS/     7 个 SDK deb 包，Git 跟踪
│   ├── inputs/                       视频与图像，仅本地
│   ├── models/                       模型与辅助模型，仅本地
│   └── results/                      运行日志与完整证据，仅本地
├── patches/bmsophon/                 温控空指针补丁与应用说明
├── scripts/                          SDK 安装、模型及素材准备
├── tools/diagnostics/                性能诊断与复算工具
├── docs/                             环境、指标、性能与根因说明
│   └── archive/                      历史调查报告
├── third_party/sophon-demo/          官方参考依赖，仅本地
├── local/                            本地实验与工作记录，Git 忽略
├── .tools/                           本地辅助工具，Git 忽略
├── .gitignore                        跟踪与忽略规则
└── .gitattributes                    文本与补丁换行规则
```

SDK 包清单和温控修复状态见[驱动补丁说明](patches/bmsophon/README.md)。当前跟踪的驱动包为 `rk3588fix3`，包含温控空指针修复；板端安装与高温复测待完成。历史实验和复算工具通过[文档导航](docs/README.md)查阅。

官方参考：[SOPHON 示例](https://github.com/sophgo/sophon-demo) · [开发资料](https://developer.sophgo.com/site/index/material/all/all.html)
