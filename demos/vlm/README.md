# 用一张图片向 BM1684X 提问

这个练习用 Qwen2.5-VL-3B 回答关于画面的问题。主控读取图片并按模型处理器的规则缩放，视觉编码结果与问题一起送入语言模型，终端输出文字。先用一张内容已知的图片核对答案，视频抽帧留到单图跑通之后。

**验证状态**　官方提供 BM1684X 单芯 AWQ W4BF16、2048 token 的模型。RK3588 已用原生构建的 SAIL 3.10.2 加载此模型，两张对照图片和 YOLO 触发的单卡、双卡复核均已生成回答。[官方模型与测试素材](https://github.com/sophgo/sophon-demo/blob/4ecbee3753df19ba93211934eff1f13e47553d44/sample/Qwen2_5-VL/README.md)

## 在 RK3588 原生构建 Python SAIL

本机使用 ARM64 主控、Python 3.10、libsophon 0.5.1、媒体库 0.14.0。先准备[官方 sophon-demo 源码](../../docs/setup.md#公共工具与依赖源码)，确认仓库里有 `third_party/sophon-demo/sample/Qwen2_5-VL/python/`。dfss 的 SAIL 自动安装脚本对 PCIe 仅接受 x86_64。RK3588 可在虚拟环境内原生构建 SAIL 3.10.2。已有可导入 `sail.EngineLLM` 和 `sail.Bmcv` 的环境时，复用该环境，从设置 `VLM` 的命令继续安装上游 Python 依赖和处理器。

```bash
# 从 EP 仓库根目录执行；未安装基础工具时，先装匹配的系统包
sudo apt install python3-venv python3-dev cmake g++ git
python3 -m venv --system-site-packages .venv
. .venv/bin/activate
git -c http.version=HTTP/1.1 clone --depth 1 -b v3.10.2 \
  https://github.com/sophgo/sophon-sail.git third_party/sophon-sail
bash demos/vlm/build_sail.sh third_party/sophon-sail
VLM="$PWD/third_party/sophon-demo/sample/Qwen2_5-VL"
# 上游 requirements 同时列有由 dfss 分发的 logger，分开安装
grep -vi '^SILK2.Tools.logger' "$VLM/python/requirements.txt" | python -m pip install -r /dev/stdin
python -m pip install dfss logbook
(cd "$VLM/python" && python -m dfss --url=open@sophgo.com:tools/silk2/silk2.tools.logger-1.0.2-py3-none-any.whl && \
  python -m pip install ./silk2.tools.logger-1.0.2-py3-none-any.whl && \
  python -m dfss --url=open@sophgo.com:sophon-demo/Qwen2_5_VL/configs.zip && python -m zipfile -e configs.zip .)
```

[SAIL 源码](https://github.com/sophgo/sophon-sail/tree/v3.10.2) · [运行依赖与处理器来源](https://github.com/sophgo/sophon-demo/tree/4ecbee3753df19ba93211934eff1f13e47553d44/sample/Qwen2_5-VL/python)

## 下载单卡权重并核对输入

在已激活虚拟环境的同一个终端，从仓库根目录执行。直接按文件下载，目录里有其他权重也可使用。

```bash
VLM="$PWD/third_party/sophon-demo/sample/Qwen2_5-VL"
model=qwen2.5-vl-3b-instruct-awq_w4bf16_seq2048_bm1684x_1dev_20250428_143625.bmodel
mkdir -p "$VLM/models/BM1684X"
(cd "$VLM/models/BM1684X" && python -m dfss --url="open@sophgo.com:sophon-demo/Qwen2_5_VL/$model")
test -s "$VLM/models/BM1684X/$model" && test -s "$VLM/python/configs/preprocessor_config.json"
python -c "from sophon import sail; print(sail.EngineLLM, sail.Bmcv)"
sha256sum -c data/showcase/SHA256SUMS
```

与[本机核验的模型 SHA-256](../../data/showcase/board-results.json)对照。若后续希望交互式追问，可在官方 `python/` 目录使用 `qwen2_5_vl.py` 的 `--vision_inputs` 传入图片，输入 `q` 结束。

## 两张实拍图与板端回答

已准备好模型与 configs 后，回到 EP 仓库根目录，用同一问题运行两次。每次独立加载模型并在 `data/results/vlm/` 写出 `answer.json`、`review.log`。若模型和源码放在另一个位置，用 `--sample-dir` 指向含 `python/` 的官方样例目录，`--model` 指向实际权重文件。

```bash
python3 demos/vlm/run.py --device 0 --image data/showcase/mckinney-frame72.jpg
python3 demos/vlm/run.py --device 0 --image data/showcase/datong-2025.jpg
```

2026-12-11，BM1684X 卡 0，Qwen2.5-VL-3B AWQ W4BF16、2048 token、单芯，输入 960×540、视觉输入 max_side=420。固定问题为“请用一句中文描述这张图中最显眼的景物。”

| 输入 | 原始回答 | 首 token | 后续生成 | 含加载的进程时间 |
| --- | --- | ---: | ---: | ---: |
| 2026 麦金尼街口 | 图中最显眼的景物是一辆红色的有轨电车。 | 3.382 s | 11.441 token/s | 28.55 s |
| 2025 大同俯瞰 | 图中最显眼的景物是远处的山脉。 | 3.269 s | 12.262 token/s | 28.06 s |

原图中确有红色车辆和远山；模型对车辆的“有轨”判断不能从这张图确认。首 token 从程序处理问题开始，含视觉处理与首轮推理。另一次同卡先检测后看图的实测中，每次读完 bm-smi 再等 0.5 s，卡 0 使用量从 78 MB 到采样最高 4104 MB，退出后为 78 MB。[核对两张原图](../../data/showcase/README.md) · [原始回答和运行参数](../../data/showcase/board-results.json)

## 从图片走到视频

先固定一段有明确事件的视频和两个已知时间点。按上游视频示例固定采样帧数，用同一问题比较不同帧的回答。记录采样位置、图像尺寸、视觉编码时间、首 token 延迟、生成速度和单卡峰值内存。把文字回答与原帧人工核对后，再接入检测触发的抓拍流程。[官方视频参数](https://github.com/sophgo/sophon-demo/blob/4ecbee3753df19ba93211934eff1f13e47553d44/sample/Qwen2_5-VL/python/README.md) · [纯文本问答](../llm/README.md)


要按检测结果触发大模型，可继续运行[大小模型协作示例](../cascade/README.md)。
