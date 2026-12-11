# 2　验证基础 SDK 调用

[返回指南目录](../bm1684x-pcie-ep-guide.md) · [板端环境准备](01-setup.md)　命令在 RK3588 的仓库根目录执行。

## 枚举、PCIe 读写、VPP 和 JPU

在板端仓库根目录编译样例。先运行 `device_info` 查看设备编号，再把对应编号传给后续命令。下例使用卡 0，测试图像由样例生成。

```bash
bash examples/build.sh
examples/build/device_info
examples/build/memory 0
examples/build/bmcv 0
examples/build/jpeg 0
```

| 示例 | 怎样判断通过，以及数字的含义 |
| --- | --- |
| `device_info` | 输出的 devices 数量应与实际装卡数一致，每张 BM1684X 卡应能打开并报告 `chip_id=0x1686`。 |
| memory | 主机向卡写入 4 KiB 并读回，输出 `verified_bytes=4096` 表示校验通过。 |
| bmcv | 图像处理单元（VPP）裁出中央 128×128 区域，缩至 64×64。按四条灰带的预期位置和亮度核对全部 4096 个像素。 |
| jpeg | JPEG 编解码单元（JPU）以质量参数 85 编码 256×256 图，本次生成 1680 字节。解码后核对尺寸及左右亮度 48、192，亮度允许相差 4。 |

## 验证 YOLOv8s 模型推理

准备脚本校验随仓街景，复用或获取官方源码，并补齐 YOLOv8s INT8 单张输入模型和类别表。后续检测和视频墙复用这两项。

```bash
bash scripts/prepare.sh --showcase
Y8=third_party/sophon-demo/sample/YOLOv8_plus_det
MODEL="$Y8/models/BM1684X/yolov8s_int8_1b.bmodel"
examples/build/inference 0 "$MODEL"
```

本示例使用全零输入，验证卡 0 能否加载 YOLOv8s 并完成一次推理。程序正常退出，且终端输出包含 `network=yolov8s` 和 `shape=1x8400x84`，即表示验证通过。

`1×8400×84` 表示每张输入图像对应 8400 个候选框。每个候选框包含 4 个描述位置和大小的数值，以及 80 个类别得分。使用实际视频查看检测结果，见[第 4 节](04-detection.md)。

使用卡 1 时，将命令中 `inference` 后的设备编号改为 `1`。编译时缺少头文件，请检查 SDK 开发包及其安装目录。模型加载失败时，请核对模型文件路径。自定义模型的要求见[示例支持的模型格式](../../examples/README.md)。
