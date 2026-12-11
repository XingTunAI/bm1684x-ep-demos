# BM1684X PCIe EP 使用指南

## 修订记录

| 日期 | 作者 | 版本 | 修改说明 |
| --- | --- | --- | --- |
| 2026-12-11 | PQ Qiu | V1.0.0 | 首版发布。 |

在 RK3588 Linux 主控上运行程序，通过 PCIe 调用 BM1684X 算力卡。EP 是 Endpoint（端点）的缩写，这里指算力卡。首次使用先确认设备可访问。[examples/](../examples/README.md) 提供单项功能验证，[demos/](../demos/README.md) 提供可直接运行的业务场景和整卡性能测试。

## 首次运行 · 确认单卡可用

通过串口、ADB 或 SSH 登录 RK3588，执行 `bm-smi --noloop` 查看卡号。首次连接或尚未准备好仓库、SDK 时，按[第 1 节](ep-guide/01-setup.md)完成准备。随后在板端仓库根目录运行以下命令，最后一行的 `0` 换成实际卡号。

```bash
bash examples/build.sh
examples/build/device_info
examples/build/memory 0
```

能打开所选卡且输出 `verified_bytes=4096`，表示主控已能通过 PCIe 读写这张卡。要用随仓街景跑一次检测，继续[第 2 节](ep-guide/02-sdk-checks.md)准备模型，再按[第 4 节](ep-guide/04-detection.md)运行 YOLOv8。需要查看实时画面，可按[第 6 节](ep-guide/06-live-preview.md)打开浏览器预览。

指南中的实测数据来自 2026-12-11 的开发板记录。测试环境为 RK3588 ARM64、两张 BM1684X（每卡 16 GiB DDR）、libsophon 0.5.1 和 SOPHON 媒体库 0.14.0。比较性能时应使用相同的输入和测试参数。

[下载完整 PDF](bm1684x-pcie-ep-guide.pdf)

## 按任务阅读

<a id="section-1"></a>

- [1　检查硬件、SDK 和样片](ep-guide/01-setup.md)

<a id="section-2"></a>

- [2　验证基础 SDK 调用](ep-guide/02-sdk-checks.md)

<a id="section-3"></a>

- [3　单卡多路视频编解码能力验证](ep-guide/03-codec-capacity.md)

<a id="section-4"></a>

- [4　YOLOv8 与 YOLO26 逐帧检测](ep-guide/04-detection.md)

<a id="section-5"></a>

- [5　YOLOv8 带框录像和事件抓拍](ep-guide/05-recording-and-snapshots.md)

<a id="section-6"></a>

- [6　双卡视频墙与三种策略对照](ep-guide/06-live-preview.md)

<a id="section-7"></a>

- [7　Qwen2.5 文本问答](ep-guide/07-text-generation.md)

<a id="section-8"></a>

- [8　Qwen2.5-VL 单图问答](ep-guide/08-visual-qa.md)

<a id="section-9"></a>

- [9　YOLO 触发大模型与同卡并发](ep-guide/09-model-collaboration.md)

<a id="section-10"></a>

- [10　从日志定位问题，接入自己的算法](ep-guide/10-troubleshooting.md)

<a id="examples-index"></a>

- [附录　Demo 与 SDK 样例索引](ep-guide/appendix.md)
