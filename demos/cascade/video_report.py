"""Write the offline event report next to summary.json and the captured JPEGs."""
from html import escape
from pathlib import Path
from urllib.parse import quote

STATES = {
    "running": "运行中", "starting": "启动中", "completed": "已完成",
    "no_match": "未命中", "failed": "失败", "interrupted": "已中断",
    "queued": "等待复核", "reviewing": "复核中", "reviewed": "已复核",
    "dropped": "已丢弃", "cancelled": "已取消",
}


def html_text(value):
    return escape(str(value), quote=True)


def picture(relative, caption, box=None):
    if not relative:
        return ""
    parts = Path(relative).as_posix().split("/")
    if any(part in ("", ".", "..") or "\\" in part or ":" in part for part in parts):
        return ""
    url = html_text(quote("/".join(parts), safe="/"))
    overlay = ""
    if box and len(box) == 4:
        coordinates = ",".join(str(float(v)) for v in box)
        overlay = f'<i aria-hidden="true" class="box" data-box="{coordinates}"></i>'
    return (f'<figure><a href="{url}"><img src="{url}" alt="{caption}" loading="lazy">{overlay}</a>'
            f'<figcaption>{caption}</figcaption></figure>')


def seconds(value):
    return f"{value:.2f} 秒" if isinstance(value, (int, float)) else "—"


def event_card(event):
    status = event["status"]
    state = STATES.get(status, status)
    score = event["score"]
    answer = event.get("answer") or event.get("error")
    if not answer and event.get("reason") == "queue_full":
        answer = "复核队列已满，此事件已保留抓拍。"
    details = (("等待复核", "queue_wait_s"), ("模型首 token", "first_token_s"),
               ("从捕获到回答", "event_to_answer_s"))
    times = " · ".join(f"{label} {seconds(event[key])}" for label, key in details if event.get(key) is not None)
    return (f'<article><header><h2>帧 {html_text(event["frame"])} · {html_text(event["class"])}</h2>'
            f'<span>{html_text(state)} · 检测分数 {score:.3f}</span></header>'
            f'<div class="pictures">{picture(event.get("image"), "事件整帧与检测框", event.get("box_xyxy"))}'
            f'{picture(event.get("roi"), "检测框裁剪")}</div>'
            f'<p>{html_text(answer) if answer else ""}</p><small>{html_text(times)}</small></article>')


STYLE = """
*{box-sizing:border-box}body{margin:0;background:#f4f6f5;color:#16292a;font:16px/1.5 system-ui,sans-serif}
main{max-width:1040px;margin:36px auto;padding:0 20px}h1{font-size:clamp(24px,4vw,36px);margin-bottom:6px}
h2{font-size:20px;margin:0}p{margin:12px 0}small,figcaption,header span{color:#44595b}
article{background:white;border:1px solid #cdd8d4;border-radius:8px;padding:16px;margin:16px 0}
header{display:flex;align-items:baseline;justify-content:space-between;gap:12px;flex-wrap:wrap}
.pictures{margin-top:12px;display:grid;grid-template-columns:2.2fr 1fr;gap:12px}
figure{margin:0}figure a{display:inline-block;position:relative;max-width:100%}img{display:block;max-width:100%;max-height:340px}.box{position:absolute;border:2px solid #55ff81;pointer-events:none;display:none}figcaption{font-size:14px;margin-top:4px}
@media(max-width:580px){.pictures{grid-template-columns:1fr}.pictures figure:last-child img{max-height:180px}}
"""


BOX_SCRIPT = """
for (const box of document.querySelectorAll('[data-box]')) {
  const image = box.previousElementSibling;
  function place() {
    if (!image.naturalWidth || !image.naturalHeight) return;
    const [x, y, right, bottom] = box.dataset.box.split(',').map(Number);
    Object.assign(box.style, {display:'block', left:100*x/image.naturalWidth+'%',
      top:100*y/image.naturalHeight+'%', width:100*(right-x)/image.naturalWidth+'%',
      height:100*(bottom-y)/image.naturalHeight+'%'});
  }
  image.addEventListener('load', place);
  place();
}
"""


def write_report(directory, summary):
    """Replace the whole HTML file so readers see a complete report on refresh."""
    status = summary["status"]
    counts = summary["counts"]
    cards = "".join(event_card(event) for event in reversed(summary["events"]))
    empty = "本次视频没有命中目标。" if status == "no_match" else "尚无捕获事件。"
    model = "VLM 看图复核" if summary["reviewer"] == "vlm" else "LLM 转述检测结果"
    error = f'<p>{html_text(summary["error"])}</p>' if summary.get("error") else ""
    page = f"""<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>EP 视频事件复核</title>
<style>{STYLE}</style></head><body><main><h1>视频事件复核</h1>
<p>卡 {html_text(summary['detector_device'])} · YOLOv8s 检测 {html_text(summary['target'])}
 → 卡 {html_text(summary['review_device'])} · {model}</p>
<p>{html_text(STATES.get(status, status))} · 捕获 {counts['captured']} · 已复核 {counts['reviewed']}
 · 丢弃 {counts['dropped']} · 失败 {counts['failed']} · <a href="summary.json">原始记录</a></p>
{error}{cards or f'<p>{empty}</p>'}</main><script>{BOX_SCRIPT}</script></body></html>"""
    path = Path(directory) / "report.html"
    temporary = path.with_suffix(".html.tmp")
    temporary.write_text(page, encoding="utf-8")
    temporary.replace(path)
