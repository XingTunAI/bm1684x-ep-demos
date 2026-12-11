# 6　双卡视频墙与三种策略对照

[返回指南目录](../bm1684x-pcie-ep-guide.md) · [板端环境准备](01-setup.md)　除标明电脑端的步骤外，命令在 RK3588 的仓库根目录执行。

单卡即可预览，将下例的 `--devices 0,1` 改为 `--devices 0`。复跑双卡对照时选两张卡。准备[第 2 节](02-sdk-checks.md)的 YOLOv8s 模型和类别表，以及随仓街景。在板端执行第一条命令检查 Pillow。使用 apt 的系统可通过 python3-pil 软件包安装 Pillow。

```bash
python3 -c "from PIL import Image; print('Pillow OK')"
bash demos/hdmi_wall/build.sh
bash demos/hdmi_wall/multi_run.sh --devices 0,1 --streams 1 \
  --duration 25 --model s --policy all --infer-fps 0 \
  --input data/showcase/mckinney-2026.mp4 --web 127.0.0.1:18086
```

运行期间，在连接了 ADB 的电脑上另开终端，执行 `adb forward tcp:18086 tcp:18086`。用这台电脑的浏览器打开 http://127.0.0.1:18086/，查看检测画面。使用两张卡时，可按卡号切换。通过可信局域网直连时，在板端用 `hostname -I` 查可达地址，用它替换 `--web` 的回环地址，并在电脑浏览器访问对应地址和端口。

![卡 0 的网页实测画面](../../data/showcase/mckinney-web.jpg)

图为卡 0 在 `latest`、5 FPS 限频组的网页预览。同一输入循环，YOLOv8s INT8 B1，双卡各一路；预热 3 秒、正式 25 秒、预览上限 10 FPS。三轮正式窗口内，两张卡均解码 600 帧（各 24.00 FPS），网页两页均读到至少三张不同的 JPEG。

| 策略及送检上限 | 卡 0 检测 FPS | 卡 1 检测 FPS | 正式窗口内完成帧数 |
| --- | ---: | ---: | --- |
| latest，5 FPS | 4.92 | 4.96 | 123 / 124 |
| latest，0（不限） | 23.28 | 23.56 | 582 / 589 |
| all，0（不限） | 23.96 | 23.96 | 各 599；全程各解码 672 帧、检测 672 帧 |

`all` 按顺序处理，实测策略丢帧为 0。`latest` 只保留最新待检帧，`--infer-fps 0` 取消送检限频；设为 `5` 可复跑限频组。预览帧率单独配置。运行 ID 末尾依次为 `c7a36808`、`efd131ed`、`4e2a1ce4`。

## 查看统计、使用 HDMI 和增加路数

5 FPS 是抽帧检测的对照参数。每路每秒最多送检 5 帧，能减少推理工作量，也可能漏过短暂出现的目标。要逐帧处理，可用 `--policy all --infer-fps 0`。画面上的 DEC 表示每秒解码帧数，INF 表示每秒完成检测的帧数。网页有独立的预览帧率。比较策略时保持其他参数一致，在 data/results/hdmi-wall-multi/ 的卡级 `summary.json` 中查看正式窗口和全程计数。

网页服务启动后终端打印预览地址。打不开页面时先查绑定地址、ADB 转发或端口冲突，再读 `viewer.log`；卡页无画面时再读 `device_0/worker.log` 或相应卡的日志。可用浏览器访问 `http://127.0.0.1:18086/status.json` 查看预览状态。需要提前停止时，在板端另一个终端进同一仓库执行下面的命令。

```bash
bash demos/hdmi_wall/multi_run.sh --stop
```

接了物理 HDMI 时，在板端图形桌面终端执行下例。它依赖可执行的 `/usr/bin/ffplay`、正确的显示会话和访问权限。通过 SSH、ADB 或串口启动时，按固件的桌面会话配置 `DISPLAY` 与认证文件。此次三策略数据来自网页路径，物理 HDMI 按现场屏幕单独验收。

```bash
test -x /usr/bin/ffplay && echo 'ffplay OK'
printf 'DISPLAY=%s\n' "$DISPLAY"
bash demos/hdmi_wall/run.sh --device 0 --streams 1 --model s \
  --duration 25 --policy all --infer-fps 0 \
  --input data/showcase/mckinney-2026.mp4
```

单卡版可用 `bash demos/hdmi_wall/run.sh --stop` 停止。两卡各一路先验通后，可以尝试 `--streams 2`。每张卡会各自打开两路，切换网页只选择显示哪张卡。逐路观察 `DEC`、`INF` 和帧龄，特别是加路数后处理速度跟不上源时的积压。

[网页、调度和启动参数](../../demos/hdmi_wall/README.md) · [HDMI 显示权限](../../demos/hdmi_wall/docs/display.md) · [屏幕指标](../../demos/hdmi_wall/docs/wall-indicators.md)
