"""Offline comparison of connection counts and measured WebSocket workloads."""

from html import escape
from math import isfinite
from string import Template


PAGE = Template("""<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>行情流实验台 · WebSocket 业务负载调度</title>
<style>
*{box-sizing:border-box}
:root{--a:#1852bc;--b:#00735d;--muted:#50677e;--line:#d5dfea;--paper:#f4f7fb;--rust:#9d400b}
body{margin:0;background:#eef3f8;color:#173451;font:15px/1.65 system-ui,"PingFang SC",sans-serif;font-variant-numeric:tabular-nums}
main{width:min(1040px,94%);margin:clamp(16px,3vw,38px) auto;overflow-wrap:anywhere}
h1,h2,h3,figure,p{margin:0}
h1{font-size:clamp(23px,4vw,30px);line-height:1.4;margin:4px 0 6px}
h2{font-size:20px}h3,figcaption{font-size:17px;font-weight:700}
small,footer{font-size:14px;color:var(--muted)}
header small,.a{color:var(--a);font-weight:650}.b{color:var(--b);font-weight:650}
section{margin:16px 0;background:white;border:1px solid var(--line);border-radius:16px;padding:clamp(14px,2.5vw,26px)}
section>p,aside p{margin-top:6px}
.grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:18px;margin:14px 0 8px}
figure{background:var(--paper);border-radius:12px;padding:14px 18px}
.labels{display:flex;justify-content:space-between;align-items:baseline;margin:10px 0 3px}
.bar{display:flex;gap:2px;height:10px;border-radius:5px;overflow:hidden}
.bar i{background:var(--a)}.bar i+i{background:var(--b)}
nav{display:grid;grid-template-columns:repeat(6,minmax(0,1fr));gap:7px;margin:12px 0 16px}
button{font:inherit;font-weight:650;color:inherit;background:var(--paper);border:1px solid var(--line);border-radius:8px;min-height:44px;cursor:pointer}
button:hover{border-color:var(--a)}button:focus-visible{outline:3px solid #d97715;outline-offset:2px}
button[aria-pressed=true]{color:white;background:var(--a);border-color:var(--a)}
article .grid{grid-template-columns:1.25fr 1fr;align-items:start;gap:clamp(16px,3vw,32px)}
table{width:100%;border-collapse:collapse;text-align:right}
th,td{padding:5px 9px;border-bottom:1px solid var(--line)}
th{font-size:14px;font-weight:600}tr>:first-child{text-align:left}
thead{background:var(--paper)}thead th{width:26%}thead th:first-child{width:48%}
.alert{color:var(--rust);background:#fff2e7;font-weight:700}
aside{border-left:3px solid var(--line);padding-left:16px}
aside h3:not(:first-child){margin-top:16px}
.strip{display:block;margin-top:16px;padding-top:12px;border-top:1px solid var(--line)}
@media(max-width:800px){
 .grid,article .grid{grid-template-columns:1fr;gap:12px}
 nav{grid-template-columns:repeat(3,minmax(0,1fr))}
}
@media(max-width:510px){
 main{width:95%}section,figure{padding:14px 10px}h2{font-size:18px}
 button{font-size:14px;padding:2px}nav{gap:4px}
 th,td{padding:6px 3px;font-size:13px}small,footer{font-size:13px}
}
@media print{nav{display:none}article[hidden]{display:block}article{break-inside:avoid;margin:20px 0}*{print-color-adjust:exact}}
</style>
<noscript><style>nav{display:none}article[hidden]{display:block}article{margin:20px 0}</style></noscript>
</head>
<body><main>
<header>
<small>行情流实验台　/　WebSocket 业务负载调度　/　离线回放</small>
<h1>连接数各占一半，推送量也各占一半吗？</h1>
<p>3 台 APISIX 把连接分给 A、B 两台 Stream。起初 A、B 各有 3 条连接。A 每条订阅 9 个主题，B 每条只订阅 1 个。每份订阅每秒产生 10 帧，每帧 512 字节。</p>
</header>
<section id="comparison">
<h2>从同一起点出发，各加 6 条连接</h2>
<p>每条新连接订阅 4 个主题，两组最终都有 3 × 9 + 3 × 1 + 6 × 4 = 54 份订阅。看第一行的连接分布，再看客户端实际收到多少帧。</p>
<div class="grid">$charts</div>
<small>每条横带表示该行总量的 100%，左边是 A，右边是 B。同一主题被两条连接订阅，计作两份。</small>
<p>按连接数分配时，A 的订阅量是 B 的 <b>39 ÷ 15 = 2.6 倍</b>。按业务负载分配时，6 条新连接都去了 B，B 的订阅量增至 <b>3 + 6 × 4 = 27 份</b>，正好与 A 持平。</p>
<p>握手完成后客户端才发送订阅。按负载选点时，网关先比较两台的实测负载，在本入口给每条新连接暂计 4 份订阅的工作量。已有连接留在原节点。</p>
</section>
<section>
<h2>如果 B 订阅更少，下一条还该给它吗？</h2>
<p>选第 04 步看 B 的发送队列和丢帧，再选第 05 步，看看哪台多接了 1 条连接。</p>
<nav id="stages" aria-label="选择实测阶段">$buttons</nav>
<div aria-live="polite">$panels</div>
<small class="strip">队列峰值取节点上所有连接排队帧数之和的采样最大值，丢帧数取期间新增量。客户端与服务端分别计时，两行速率之差不能直接当作丢帧数。</small>
<small>应用载荷只算推送内容，网卡发送量还包括协议开销和其他出站流量。CPU 为采样期间的平均用量，1,000 毫核等于 1 核。</small>
</section>
<footer>本次实验使用两台临时 Go 服务模拟推送，在服务端放慢一条连接的写入速度。无真实行情，数据仅反映本次实验。回放不会发起网络请求。</footer>
</main>
<script>
const buttons = document.querySelectorAll('#stages button');
buttons.forEach(button => button.addEventListener('click', () => {
  buttons.forEach(b => {
    b.setAttribute('aria-pressed', b === button);
    document.getElementById(b.getAttribute('aria-controls')).hidden = b !== button;
  });
}));
</script>
</body></html>""")

STEPS = {"base": "起点", "count": "按连接", "work": "按负载", "slow": "放慢写入", "guard": "避开积压", "recover": "恢复"}
METRICS = (
    ("connections", "连接数", "d"),
    ("topics", "订阅份数", "d"),
    ("fps", "服务端发送（帧/秒）", ".2f"),
    ("received_fps", "客户端接收（帧/秒）", ".2f"),
    ("queued", "队列峰值（帧）", "d"),
    ("dropped", "期间丢帧（帧）", "d"),
    ("cpu_m", "CPU（毫核）", ".2f"),
    ("payload_kib", "应用载荷（KiB/s）", ".2f"),
    ("tx_kib", "网卡发送（KiB/s）", ".2f"),
    ("seconds", "服务端采样（秒）", ".2f"),
)


def _chart(key, title, nodes):
    rows = []
    for metric, label, fmt in (METRICS[0], METRICS[1], METRICS[3]):
        a, b = (n[metric] for n in nodes)
        rows.append(f"""<div class="labels"><span class="a">A　{a:{fmt}}</span>
<small>{label}</small><span class="b">B　{b:{fmt}}</span></div>
<div class="bar" aria-hidden="true"><i style="flex:{a}"></i><i style="flex:{b}"></i></div>""")
    return f'<figure id="compare-{key}"><figcaption>{title}</figcaption>{"".join(rows)}</figure>'


def _table(nodes):
    rows = []
    for metric, label, fmt in METRICS:
        cells = []
        for node in nodes:
            value = node[metric]
            alert = (metric == "queued" and value >= 32) or (metric == "dropped" and value > 0)
            cls = ' class="alert"' if alert else ""
            cells.append(f'<td data-node="{node["node"]}"{cls}>{value:{fmt}}</td>')
        rows.append(f'<tr data-metric="{metric}"><th scope="row">{label}</th>{"".join(cells)}</tr>')
    return f"""<table aria-label="两台 Stream 的实测指标"><thead><tr><th scope="col">指标</th>
<th class="a" scope="col">A</th><th class="b" scope="col">B</th></tr></thead>
<tbody>{"".join(rows)}</tbody></table>"""


def render(data) -> str:
    """Build a static report from the six verified load trial stages."""
    stages = data["stages"]
    if [s["key"] for s in stages] != list(STEPS):
        raise ValueError("请按顺序提供六个实测阶段")
    buttons, panels = [], []
    for i, stage in enumerate(stages, 1):
        key, nodes = stage["key"], stage["nodes"]
        if [n["node"] for n in nodes] != ["A", "B"] or any(
                type(n[k]) not in (int, float) or not isfinite(n[k]) or n[k] < 0
                for n in nodes for k, _, _ in METRICS):
            raise ValueError(f"{key} 需要 A、B 两台节点的非负实测数据")
        pressed, hidden = ("true", "") if i == 1 else ("false", " hidden")
        buttons.append(f'<button type="button" data-key="{key}" aria-controls="stage-{key}" '
                       f'aria-pressed="{pressed}">{i:02} {STEPS[key]}</button>')
        expected = "".join(f'<p>{n["node"]}　{n["topics"]} × 10 = <b>{n["topics"]*10} 帧/秒</b></p>' for n in nodes)
        decision = ""
        if key in ("work", "guard"):
            a,b = stage["gates"][0]["snapshot"]["loads"]
            decision = f"""<h3>握手前，入口 0 看到了什么？</h3>
<p>当时 A 有 {a['topics']} 份订阅，B 有 {b['topics']} 份。按各项占参考值的最大比例打分，A 为 {a['score']:.1%}，B 为 {b['score']:.1%}。</p>"""
            if key=="work":
                decision += "<p>两台均可接入。第一条给 B，本入口给 B 暂加 4 ÷ 60 ≈ 6.7 个百分点，B 仍更轻，第二条也给 B。</p>"
            else:
                decision += f"<p>B 在调度采样时有 {b['queued']} 帧排队，采样内新增 {b['dropped']} 帧丢弃。即使分低，仍被排除，下一条给了 A。表内数据测于分配之后。</p>"
        panels.append(f"""<article id="stage-{key}"{hidden}><div class="grid">{_table(nodes)}
<aside><h3>{escape(stage["title"])}</h3><p>{escape(stage["note"])}</p>{decision}
<h3>按订阅份数推算每秒产生的帧数</h3>{expected}
<p>对照发送和接收两行，观察实际速率。发送队列积压时，即便发出的帧少，节点也可能正在丢帧。</p>
<h3>本次实验的队列保护规则</h3>
<p>每条连接最多排队 64 帧。网关刷新负载时，若节点合计排队达到 32 帧或发现新增丢帧，就暂停给这台节点分配新连接。</p>
</aside></div></article>""")
    charts = (_chart("count", "按连接数分配", stages[1]["nodes"]) +
              _chart("work", "按业务负载分配", stages[2]["nodes"]))
    return PAGE.substitute(charts=charts, buttons="".join(buttons), panels="".join(panels))
