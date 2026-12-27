"""Build a standalone HTML replay: python3 report.py evidence.json report.html"""
import json
import sys
from html import escape
from pathlib import Path
from string import Template

PAGE = Template("""<!doctype html>
<html lang="zh-CN"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>行情流实验台 · 双层负载均衡</title>
<style>
*{box-sizing:border-box}
body{margin:0;background:#eef3f8;color:#173451;font:15px/1.6 system-ui,"PingFang SC",sans-serif;font-variant-numeric:tabular-nums}
main{width:min(1080px,93%);margin:32px auto;overflow-wrap:anywhere}
h1,h2,h3,dd,p{margin:0}h1{font-size:24px}h2{font-size:20px}h3{font-size:17px}
small,dt,footer{color:#52677d;font-size:13px}
nav{display:flex;flex-wrap:wrap;gap:8px;margin:24px 0 14px}
button,article{background:white;border:1px solid #d5dfea;border-radius:8px}
button{padding:7px 14px;font:inherit;color:inherit;cursor:pointer}
button:hover{border-color:#1852bc}button[aria-pressed=true]{color:white;background:#1852bc}
:focus-visible{outline:3px solid #e28720;outline-offset:3px}
article{padding:clamp(15px,3vw,30px);border-radius:15px;margin-bottom:12px}
p{margin-top:6px;color:#173e7d;white-space:pre-wrap}
dl{display:grid;grid-template-columns:repeat(auto-fit,minmax(114px,1fr));gap:12px;margin:20px 0 0}
aside{margin:20px 0}svg{display:block;background:#f6f9fc;width:100%;height:100px;margin:10px 0;border-block:1px dashed #bdd0e0}
dd{font-size:21px;font-weight:600}
.charts{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:28px;border-block:1px solid #d5dfea;padding:22px 0;margin:20px 0}
section{color:#1852bc}section+section{color:#00735d}
.bar{display:grid;grid-template-columns:1fr auto;gap:4px 8px;margin-top:14px;align-items:baseline}
code{font-size:13px;color:#173451}
.track{grid-column:1/-1;background:#e5edf4;border-radius:4px;overflow:hidden}
.fill{height:15px;background:currentColor}
@media(max-width:720px){.charts{grid-template-columns:1fr}}
@media print{nav{display:none}article[hidden]{display:block}article{break-inside:avoid}.track{print-color-adjust:exact}}
</style>
<main>
<h1>行情流实验台 · 双层负载均衡</h1>
<small>$intro</small>
<nav aria-label="选择实验阶段">$buttons</nav>
<div aria-live="polite">$panels</div>
<footer>所有柱形共用 0 至 $limit 条连接的刻度。百分比按各层连接总数计算。两层分别统计，无法从汇总数据还原单条连接经过的 Pod 组合。</footer>
</main>
<script>
const buttons = document.querySelectorAll('button');
const panels = document.querySelectorAll('article');
function select(index) {
  buttons.forEach((button, i) => button.setAttribute('aria-pressed', i === index));
  panels.forEach((panel, i) => panel.hidden = i !== index);
}
buttons.forEach((button, i) => button.onclick = () => select(i));
select(0);
</script></html>""")

CURRENT = {"target": "目标连接", "connected": "已连接", "subscribed": "已订阅",
           "fresh": "近 4 秒收到实时报价", "upstreams": "上游 gRPC 流"}
COUNTERS = {"disconnects": "断连", "reconnects": "重连", "errors": "异常", "acks": "订阅回执", "dial_errors": "建连失败",
            "close_1001": "关闭码 1001", "close_1006": "关闭码 1006", "frames": "有效报价帧"}


def metrics(values, labels):
    cells = (f"<div><dt>{name}</dt><dd>{values[key]:,}</dd></div>" for key, name in labels.items())
    return "<dl>" + "".join(cells) + "</dl>"


def chart(title, pods, limit):
    if not pods:
        return f"<section><h3>{title}</h3><small>未采集到 Pod 数据</small></section>"
    total = sum(pods.values())
    rows = [f"<section><h3>{title}</h3><small>{len(pods)} 个 Pod · 合计 {total:,} 条连接</small>"]
    for pod, count in sorted(pods.items()):
        share = f"{count / total:.1%}" if total else "—"
        rows.append(f'<div class="bar"><code>{escape(pod)}</code><b>{count:,}　<small>{share}</small></b>'
                    f'<div class="track"><div class="fill" style="width:{count / limit:.4%}"></div></div></div>')
    return "".join(rows) + "</section>"


def recovery(stage):
    if not stage.get("samples"):
        return ""
    duration = stage["observed_recovery_s"]
    low = stage["sample_min_fresh"]
    total = stage["driver"]["target"]
    rows = stage["samples"]
    points = " ".join(f"{t/duration*1000:.2f},{1+(1-n/total)*98:.2f}" for t,n,_ in rows)
    return f"""<aside>
<h3>恢复过程 · 本阶段断连 {rows[-1][2]} 条</h3>
<small>从发起操作到首次采到全部恢复共 {duration:.2f} 秒。最近 4 秒内收到实时报价的在线客户端最少为 {low:,} 个。</small>
<svg role="img" aria-label="有新报价的客户端，采样最低 {low}，最终 {total}" viewBox="0 0 1000 100" preserveAspectRatio="none">
<polyline points="{points}" stroke="#1852bc" stroke-width="3" fill="none" vector-effect="non-scaling-stroke"/></svg>
<small>横轴从 0 到 {duration:.2f} 秒，纵轴从 0 到 {total:,} 个客户端。连线只连接采样点，未采样区间可能有更低值。</small>
</aside>"""


def render(stages, intro="WebSocket 实测回放 · 建议先比较 03 和 06，观察同样的 1,200 条连接怎样落在不同实例上。"):
    if not isinstance(stages, list) or not stages:
        raise ValueError("请输入非空的实验阶段数组")
    counts = [n for s in stages for layer in ("apisix", "stream") for n in s[layer].values()]
    if any(type(n) is not int or n < 0 for n in counts):
        raise ValueError("Pod 连接数必须是非负整数")
    limit = max([1] + counts)
    buttons, panels = [], []
    for i, s in enumerate(stages, 1):
        title = f'{i:02}　{escape(s["stage"])}'
        buttons.append(f"<button>{title}</button>")
        driver = s["driver"]
        panels.append(f"""<article>
<h2>{title}</h2><p>{escape(s["note"])}</p>
{metrics(dict(driver, upstreams=s["upstreams"]), CURRENT)}
<div class="charts">
{chart("入口 Nginx → APISIX", s["apisix"], limit)}
{chart("APISIX → Stream", s["stream"], limit)}
</div>
{recovery(s)}
<h3>客户端累计计数</h3>
<small>按进程累计。1006 计入异常，1001 表示主动排空，本实验不计错。采样于 {escape(s["utc"])}。</small>
{metrics(driver, COUNTERS)}
</article>""")
    return PAGE.substitute(intro=escape(intro), buttons="".join(buttons), panels="".join(panels), limit=f"{limit:,}")


def dns_report(stages):
    _, adopted, added = stages
    notes = [
        "两台 APISIX 各有 500 条连接。先猜一猜，如果不重载 Nginx，接下来 200 条会分到哪里？",
        f"从发起扩容到首次探测命中新节点约 {adopted['probe_observed_s']:.2f} 秒。短请求已关闭，旧连接保持原位。",
        f"新实例拿到 {added['apisix']['apisix-2']} 条。两台旧实例各保持 500 条。新连接优先补给当前连接数最少的实例。",
    ]
    panels = [dict(s, note=note+f"  Worker PID {s['worker_pid']}，保留 {s['old_sockets_kept']:,} 条原连接。")
              for s, note in zip(stages, notes)]
    return render(panels, "动态 DNS 实测 · Nginx 不中途重载，只将 APISIX 从 2 台扩至 3 台，Stream 保持 3 台。")


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit("用法：python3 report.py evidence.json report.html")
    data = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    build = dns_report if data and "worker_start_ticks" in data[0] else render
    Path(sys.argv[2]).write_text(build(data), encoding="utf-8")
