# 8　Qwen2.5-VL 单图问答

[返回指南目录](../bm1684x-pcie-ep-guide.md) · [板端环境准备](01-setup.md)　命令在 RK3588 的仓库根目录执行。

本例用同一个问题分别询问两张 960×540 的 JPEG。模型为 BM1684X 单芯 Qwen2.5-VL-3B AWQ W4BF16，上下文为 2048 token。准备[第 2 节](02-sdk-checks.md)的 `sample/Qwen2_5-VL` 源码、Python 依赖、`python/configs/` 和 ARM64 PCIe 版 SAIL。板测使用 Python 3.10 与 SAIL 3.10.2。先在运行模型的 Python 环境中执行导入检查。

```bash
python3 -c "from sophon import sail; print(sail.EngineLLM, sail.Bmcv)"
```

若已具备上述依赖并通过导入检查，可直接运行下方的权重下载和问答命令。需要在 RK3588 构建 SAIL 时，先准备 Python 开发头文件、venv、CMake 与 SDK 开发包，再在仓库根目录执行以下命令。已有指定版本源码时可跳过克隆。

```bash
python3 -m venv --system-site-packages .venv
. .venv/bin/activate
git -c http.version=HTTP/1.1 clone --depth 1 -b v3.10.2 \
  https://github.com/sophgo/sophon-sail.git third_party/sophon-sail
bash demos/vlm/build_sail.sh third_party/sophon-sail
VLM="$PWD/third_party/sophon-demo/sample/Qwen2_5-VL"
grep -vi '^SILK2.Tools.logger' "$VLM/python/requirements.txt" \
  | python -m pip install -r /dev/stdin
python -m pip install dfss logbook
(
  set -e
  cd "$VLM/python"
  logger=silk2.tools.logger-1.0.2-py3-none-any.whl
  python -m dfss --url="open@sophgo.com:tools/silk2/$logger"
  python -m pip install "./$logger"
  python -m dfss --url=open@sophgo.com:sophon-demo/Qwen2_5_VL/configs.zip
  python -m zipfile -e configs.zip .
)
```

在同一 Python 环境中下载权重，然后依次输入街景图和大同俯瞰图。两次均使用默认问题“请用一句中文描述这张图中最显眼的景物。”视觉输入的最长边设置为 420 像素。

```bash
VLM="$PWD/third_party/sophon-demo/sample/Qwen2_5-VL"
m=qwen2.5-vl-3b-instruct-awq_w4bf16_seq2048_bm1684x_1dev_20250428_143625.bmodel
mkdir -p "$VLM/models/BM1684X"
(cd "$VLM/models/BM1684X" && python -m dfss --url="open@sophgo.com:sophon-demo/Qwen2_5_VL/$m")
python3 demos/vlm/run.py --device 0 \
  --image data/showcase/mckinney-frame72.jpg
python3 demos/vlm/run.py --device 0 \
  --image data/showcase/datong-2025.jpg
```

命令打印 `Results:`。检查 `answer.json` 为 `reviewed` 并保留 `review.log`。报错时先查当前 Python 的 SAIL 导入、`configs/` 和模型实际文件；上游脚本可能跳过已存在的目录。自定义位置可用 `--sample-dir`、`--model`。[VLM 依赖与配置来源](../../demos/vlm/README.md)

## 两图同问的板端回答

两轮都在卡 0 独立加载同一权重。首 token 从模型程序处理问题开始，含视觉处理；进程全程还包含加载和退出。

![麦金尼街口原图](../../data/showcase/mckinney-frame72.jpg)

**麦金尼街口**　“图中最显眼的景物是一辆红色的有轨电车。”首 token 3.382 秒，11.441 token/s，进程全程 28.55 秒。原图可核对红色车辆；“有轨”需结合其他证据。画面取自 Ranch9613 的 2026 年街景第 72 帧，CC0 1.0。

![大同俯瞰原图](../../data/showcase/datong-2025.jpg)

**大同俯瞰**　“图中最显眼的景物是远处的山脉。”首 token 3.269 秒，12.262 token/s，进程全程 28.06 秒。截自 Liuxingy 的《平城 向南望永泰街》约 2.2 秒处并缩至 960×540。[大同原视频](https://commons.wikimedia.org/wiki/File:%E5%B9%B3%E5%9F%8E_%E5%90%91%E5%8D%97%E6%9C%9B%E6%B0%B8%E6%B3%B0%E8%A1%97.webm) · [衍生图许可 CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/)

另一次同卡先检测后看图时，`bm-smi` 记录到卡 0 用量由 78 MB 升至采样最高 4104 MB，退出后回到 78 MB。[原始回答及计时记录](../../data/showcase/board-results.json) · [原图与素材出处](../../data/showcase/README.md)
