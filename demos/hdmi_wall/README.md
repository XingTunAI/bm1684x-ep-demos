# HDMI 视频墙

RK3588 为每路视频启动解码和 YOLOv8 检测，再把画面与检测框拼成视频墙。可以在板子的 HDMI 显示器上看，也可以在同网段电脑的浏览器上看。

## 首次运行

**接了 HDMI 显示器**，按[单卡首次运行](docs/single-device.md#首次运行)准备模型和随仓街景并启动卡 0。看到视频播放且框随目标更新，就跑通了一路。若从串口、ADB 或 SSH 操作，先按[显示配置](docs/display.md)给播放器指定板端桌面。

**没有显示器**，用下面的网页方式。两种方式都从板端仓库根目录运行。

## 无显示器运行

1. 按[环境准备](../../docs/setup.md)确认卡号和 SDK。首次使用时执行 `bash scripts/prepare.sh --showcase` 准备 YOLOv8s 和类别，视频使用随仓街景，再执行 `bash demos/hdmi_wall/build.sh` 构建视频墙。
2. 在板端运行 `python3 -c "from PIL import Image"`。若导入失败，系统 Python 可用 `sudo apt install python3-pil` 安装。若固件已将 Pillow 放在项目的 `demos/hdmi_wall/build/web-python` 下，可先执行 `export PYTHONPATH="$PWD/demos/hdmi_wall/build/web-python${PYTHONPATH:+:$PYTHONPATH}"` 并重试。
3. 用 `hostname -I` 查出电脑可达的板端 IPv4，将下例的 IP 换成实际地址。先跑卡 0、一路、60 秒。

```bash
bash demos/hdmi_wall/multi_run.sh --devices 0 --streams 1 --duration 60 --policy all --infer-fps 0 \
  --preview-mode async --preview-fps -1 --display-fps 24 --wall-fps 24 --output-buffer reuse \
  --input data/showcase/mckinney-2026.mp4 --web 192.168.5.190:8080
```

在电脑浏览器打开 `http://192.168.5.190:8080/`（使用同一个 IP）。卡 0 的画面会持续更新。若有两张卡，可将命令改为 `--devices 0,1`，点击卡号切页。关闭浏览器后板端仍继续运行。提前结束时，在板端同一仓库的另一个终端执行 `bash demos/hdmi_wall/multi_run.sh --stop`。

<details>
<summary>网页端口、日志与预览帧率</summary>

- `--web IP:端口` 同样适用于 `showcase.sh` 和 `observe.sh`，沿用各入口的模型与素材准备要求。普通 showcase 使用 Web 时默认每路预览、合成和浏览器取图上限均为 8 FPS，可分别用 `--preview-fps`、`--wall-fps`、`--display-fps` 调整。省略 `--web` 时使用原 HDMI 播放器。
- 无需桌面会话。服务仅提供只读 HTTP，未设置登录或 TLS，适用于可信局域网。绑定 `0.0.0.0` 时所有 IPv4 网卡均可访问。要限制为本机可访问，可绑定 `127.0.0.1:8080`，电脑执行 `adb forward tcp:8080 tcp:8080` 后打开 `http://127.0.0.1:8080/`。
- 所有卡持续消费预览帧，只有近期被请求的卡做 JPEG 压缩，多客户端复用最新图片。无人查看时仍有原视频墙合成和回传开销。网络较慢时先减小 `--display-fps`。实际浏览器帧率还受并发卡数、JPEG 压缩速度、网络与客户端影响。
- 网页使用连续 MJPEG 流，页面顶部显示所选卡的实际 PCIe 链路和最近约 2 秒的网页收帧率。仅计算完整收到的 JPEG；推理 FPS 看画面里的 INF。可直接打开 `/device/0.mjpg` 观看指定卡的连续画面。
- `/status.json` 提供预览状态。`/device/0.jpg` 按设备编号请求最新图，首次可能返回 204，可稍后重试。启动异常查看运行目录的 `viewer.log`。端口占用时可换成 8081，浏览器使用相同端口。

</details>

## 多卡展示与压测

| 目的 | 使用入口 | 先确认什么 |
| --- | --- | --- |
| 指定卡号与路数 | [多卡运行](docs/multi-device.md) | 每张卡有自己的页面，先确认每页都在更新 |
| 选择画面布局 | [4 至 32 路实拍对照](docs/layouts.md) | 比较各路预览流畅度 |
| 演示或固定负载压测 | [showcase 与 stress](docs/showcase.md) | 另需兼容的 score gate 辅助模型与足够长的素材 |
| 复现已记录的吞吐结果 | [线性解码与低回传配置](docs/linear-materials.md) | 使用报告指定的素材、缓冲数和预览限频 |
| 比较启用推理前后的解码情况 | [解码观测](docs/decoder-observation.md) | 对照同一输入的逐路解码数、停顿和推理数 |

已有三卡各 32 路、每卡五分钟的[板测记录](docs/three-card.md)。各路在该次测试中独立读取同一本地文件。四卡配置仍待上板验证。

![双卡各 32 路的历史画面，当前显示卡 0](images/hdmi-wall-decode-metrics.png)

## 文档导航

| 想查什么 | 看这里 |
| --- | --- |
| 当前卡没有画面、桌面认证失败 | [显示配置与排错](docs/display.md) |
| 屏幕上的 DEC、INF、LAG、AGE 是什么 | [屏幕指标](docs/wall-indicators.md) · [JSON 和 CSV 字段](../../docs/metrics.md) |
| 切换回传或复核配置 | [回传开关](docs/readback-toggle.md) · [命令参数](docs/parameters.md) |
| 找一轮测试的条件、数据或截图来源 | [数据总览](docs/current-data.md) · [实测与截图索引](docs/results.md) |
| 复现早期单卡 30 路基准 | [历史配置与 benchmark 入口](docs/archive/performance-30.md#每次使用统一基准入口) |

## 抽帧与实时处理

`latest` 策略在解码后选择最近一帧做检测。同一路的解码、检测、预览帧率因此可能不同。若要追查延迟，先看[调度实现](docs/realtime.md)，再看[逐帧与抽帧的历史画面对照](docs/archive/realtime-usage.md)。


## 选择画面输出

网页和 HDMI 用于现场预览。要交付视频文件，先验证[硬件编码与成品回读](../../examples/video/README.md)；需要带框录像时使用[YOLOv8 单卡编码](../yolov8/README.md#带框录像与事件抓拍)。

## 单卡与双卡高清实时预览

网页每卡一路时，程序读取板端实际协商的 PCIe 链路。Gen2 ×1 使用 1280×720 BGR 预览，Gen3 ×2 使用 1920×1080；未识别链路使用 1920×1080。可用 `--single-preview-height 720` 或 `1080` 显式指定。每卡多路沿用 256×144 缩略图。异步预览只保留最新待显示的帧和该帧的检测框，推理仍由 `--policy`、`--infer-fps` 控制。

2026-12-11 在 RK3588 上按上面的网页命令改为 `--devices 0,1`，YOLOv8s INT8 B1、每卡一路 McKinney 1080p24、逐帧检测、复用输出缓冲，得到下面的运行中采样。两张卡并发推理，电脑依次读取各卡 MJPEG 约 7 秒；板端按状态计数器增量统计约 8 秒。预览列、模型输出列是卡到主机的应用字节；JPEG 经以太网传给电脑。

| 卡和实际链路 | 预览像素 | 板端检测 FPS | 模型输出 MB/s | 预览回传 MB/s | 电脑收到帧/s |
| --- | --- | ---: | ---: | ---: | ---: |
| 卡 0 · PCIe 2.0 ×1 | 1280×720 | 23.88 | 67.4 | 64.3 | 16.32 |
| 卡 1 · PCIe 3.0 ×2 | 1920×1080 | 24.03 | 67.8 | 142.6 | 15.32 |

网页此前用 10 FPS 定时轮询 JPEG，同机短测分别收到 7.9 和 6.6 帧/s。两次测试同时改变了预览生成、回传和网页取流配置。若要隔离单一因素，参见[已有的预览消融实验](../../docs/archive/pcie-findings-summary.md)和[PCIe 测试索引](../../docs/pcie-reading-guide.md)。

## 双卡实拍街景

```bash
bash demos/hdmi_wall/multi_run.sh --devices 0,1 --streams 1 --duration 25 --policy all --infer-fps 0 --single-preview-height 144 \
  --input data/showcase/mckinney-2026.mp4 --web 127.0.0.1:18086
```

通过 ADB 在电脑执行 `adb forward tcp:18086 tcp:18086`，打开 `http://127.0.0.1:18086/`。2026-12-11 用 YOLOv8s INT8 B1、卡 0 和 1 各一路，循环同一份 1080p24 本地视频。这组早期基线使用每卡 256×144 回传，每次预热 3 秒、正式 25 秒、预览上限 10 FPS，分别从两页读取至少三张不同内容的 JPEG。三次正式窗口两卡均解码 600 帧，结果如下。

| 策略及送检上限 | 卡 0 检测 FPS | 卡 1 检测 FPS | 解释 |
| --- | ---: | ---: | --- |
| latest，5 FPS | 4.92 | 4.96 | 每路约 200 ms 选一帧；检测 123 / 124 帧 |
| latest，0（不限） | 23.28 | 23.56 | 总是取最新可用帧，繁忙时允许覆盖；检测 582 / 589 帧 |
| all，0（不限） | 23.96 | 23.96 | 每卡在窗口内完成 599 帧；含预热和收尾，全程各解码、检测 672 帧，策略丢帧为 0 |

首次演示命令选逐帧处理。需要优先画面新鲜度时改为 `--policy latest --infer-fps 0`。如果业务只需每秒抽检 5 帧，可显式设 `--infer-fps 5`；普通 multi_run 的 latest 兼容默认值为 5。多路时按本机实测确定路数。运行 ID 末尾依次为 `c7a36808`、`efd131ed`、`4e2a1ce4`。现场物理 HDMI 显示需接屏另验。

![卡 0 网页实测画面](../../data/showcase/mckinney-web.jpg)
