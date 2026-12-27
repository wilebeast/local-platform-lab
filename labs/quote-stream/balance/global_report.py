"""Standalone replay of the six WebSocket dispatch snapshots."""

from html import escape
from string import Template


PAGE = Template("""<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>行情流实验台 · WebSocket 全局选点</title>
<style>
*{box-sizing:border-box}
:root{--blue:#1852bc;--green:#00735d;--ink:#173451;--muted:#50677e;--line:#d5dfea;--paper:#f4f7fb}
body{margin:0;background:#eef3f8;color:var(--ink);font:15px/1.65 system-ui,"PingFang SC",sans-serif;font-variant-numeric:tabular-nums}
main{width:min(1040px,94%);margin:clamp(16px,3vw,38px) auto;overflow-wrap:anywhere}
h1,h2,h3,p,figure{margin:0}
h1{font-size:clamp(23px,4vw,30px);line-height:1.4;margin:4px 0 6px}
h2{font-size:20px}h3{font-size:16px}
small,footer,caption{color:var(--muted);font-size:14px}
header small{color:var(--blue);font-weight:600}
nav{display:grid;grid-template-columns:repeat(6,minmax(0,1fr));gap:8px;margin:20px 0 12px}
button,article,.compare{background:white;border:1px solid var(--line)}
button{font:inherit;font-size:14px;color:inherit;cursor:pointer;border-radius:9px;padding:10px 2px;min-height:44px}
button b{margin-right:.5em}
button:hover{border-color:var(--blue)}
button[aria-pressed=true]{color:white;background:var(--blue);border-color:var(--blue)}
:focus-visible{outline:3px solid #e28720;outline-offset:3px}
article,.compare{padding:clamp(14px,2.5vw,26px);border-radius:16px;margin-bottom:14px}
.heading,figcaption{display:flex;align-items:baseline;justify-content:space-between;gap:3px 12px;flex-wrap:wrap}
.heading strong{font-size:22px;color:var(--ink);margin:0 4px}
.note{color:#173e7d;white-space:pre-wrap;margin:4px 0 16px}
.lesson{display:grid;grid-template-columns:1.82fr 1fr;gap:clamp(16px,2.4vw,28px);align-items:center}
table{width:100%;border-collapse:collapse;text-align:center;white-space:nowrap}
caption{text-align:left;white-space:normal;padding-bottom:6px}
th,td{border-bottom:1px solid var(--line);padding:8px 4px}
th{font-weight:600;font-size:14px}td{font-size:18px}
tr>:first-child{text-align:left;padding-left:10px}
thead,tfoot,tr>:last-child{background:var(--paper)}
thead{color:var(--muted)}
tfoot,tr>:last-child{font-weight:700}
.local{color:var(--blue)}.global{color:var(--green)}
td.local,td.global{font-weight:750;box-shadow:inset 0 -3px currentColor}
td.local{background:#e9f1ff}td.global{background:#def6ef}
aside{border-left:3px solid var(--line);padding-left:18px}
aside p{margin-top:8px}
.compare small{display:block;margin:3px 0}
.charts{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:4%;margin:16px 0 12px}
figure{--accent:#ab4b14}
figure+figure{--accent:var(--green)}
figcaption{font-weight:650;color:var(--accent);margin-bottom:6px}
figcaption span{font-size:14px}
.bar{display:grid;grid-template-columns:4.5em minmax(0,1fr) 7em;gap:8px;align-items:center;font-size:14px;padding:4px 0}
.track{background:#e6edf5;height:17px;display:flex;position:relative}
.track:after{content:"";position:absolute;inset:0;background:linear-gradient(to left,white 1.5px,transparent 1.5px) 0 0 / calc(100% / $scale) 100%}
.track i{background:#69829e}
.track i+i{background:var(--accent)}
.formula{white-space:nowrap;text-align:right}
.formula b{color:var(--accent)}
.takeaway{padding-top:12px;border-top:1px solid var(--line)}
footer{padding:0 2px}
@media(max-width:920px){
 nav{grid-template-columns:repeat(3,minmax(0,1fr))}
 .lesson{grid-template-columns:1fr}
 aside{padding-left:12px}
 .charts{gap:20px}
}
@media(max-width:760px){
 .charts{grid-template-columns:1fr}
}
@media(max-width:600px){
 main{width:95%}
 h2{font-size:17px}
 article,.compare{padding:14px 10px}
 nav{grid-template-columns:repeat(2,minmax(0,1fr));margin-top:14px;gap:6px}
 caption,small,footer{font-size:13px}
 .heading strong{font-size:18px}
 .pod{display:block}
 th,td{padding:8px 2px}th{font-size:12px}td{font-size:16px}
 tr>:first-child{padding-left:3px}
}
@media(max-width:365px){
 th{font-size:11px}.bar{font-size:13px;gap:4px}
 .track:after{background-image:linear-gradient(to left,white 1px,transparent 1px)}
}
@media print{
 nav{display:none}
 article[hidden]{display:block}
 article,.compare{break-inside:avoid}
 *{print-color-adjust:exact}
}
</style>
<noscript><style>nav{display:none}article[hidden]{display:block}</style></noscript>
</head>
<body>
<main>
<header>
<small>行情流实验台　/　WebSocket 全局选点　/　离线回放</small>
<h1>都知道哪台连接最少，为什么还会挤到同一台？</h1>
<p>三个 APISIX 3.13 实例在握手时都问同一个 Go 调度器。先跟着第十条连接走一遍，再看 30 条连接同时进来会怎样。</p>
</header>
<nav aria-label="选择实验阶段">$buttons</nav>
<div aria-live="polite">$panels</div>
<section class="compare">
<h2>两次都从 $base 条开始，新增的 $extra 条去了哪里？</h2>
<small>对照第 03 步和第 05 步，两轮各有 39 个客户端收到下一帧实时报价。每格代表一条连接，蓝灰色表示原有连接，右侧按「原有 + 新增 = 合计」列出。</small>
<div class="charts">$charts</div>
<p class="takeaway">$takeaway</p>
</section>
<footer>回放展示采样时这批 WebSocket 的连接数。每个入口的分配会随握手顺序变化。连接数接近，也可能因订阅内容不同而产生不同的带宽和 CPU 开销。</footer>
</main>
<script>
const buttons = document.querySelectorAll('nav button');
const panels = document.querySelectorAll('article');
buttons.forEach((button, index) => {
  button.addEventListener('click', () => {
    buttons.forEach((b, i) => b.setAttribute('aria-pressed', i === index));
    panels.forEach((panel, i) => panel.hidden = i !== index);
  });
});
</script>
</body>
</html>""")


def _totals(matrix):
    if (not isinstance(matrix, list) or len(matrix) != 3
            or any(not isinstance(row, list) or len(row) != 4 for row in matrix)
            or any(type(n) is not int or n < 0 for row in matrix for n in row)):
        raise ValueError("连接矩阵需要 3 行 4 列，连接数必须是非负整数")
    return [sum(column) for column in zip(*matrix)]


def _row(name, counts, highlight=""):
    cells = []
    for n in counts:
        mark = f' class="{highlight}"' if highlight and n == min(counts) else ""
        cells.append(f"<td{mark}>{n}</td>")
    return (f'<tr><th scope="row" class="{highlight}">{name}</th>'
            f'{"".join(cells)}<td>{sum(counts)}</td></tr>')


def _chart(title, before, after, scale):
    rows = []
    for i, (old, total) in enumerate(zip(before, after)):
        delta = total - old
        rows.append(f"""<div class="bar">
<span>stream-{i}</span>
<div class="track" aria-hidden="true"><i style="width:{old/scale:.6%}"></i><i style="width:{delta/scale:.6%}"></i></div>
<span class="formula">{old} + <b>{delta}</b> = <strong>{total}</strong></span>
</div>""")
    return (f'<figure><figcaption><h3>{title}</h3><span>最多与最少相差 {max(after)-min(after)} 条</span>'
            f'</figcaption>{"".join(rows)}</figure>')


def _lessons(stages, totals):
    original, probe, frozen, reset, reserved, _ = totals
    addition = " + ".join(str(row[3]) for row in stages[0]["matrix"])
    rejected = stages[-1]["rejection"]
    count = sum(reserved)
    q, r = divmod(count, len(reserved))
    return [
        f"""<h3>两个最小值，两个答案</h3>
<p><b class="local">横着看第一行</b>，apisix-0 到 stream-0 只有 {stages[0]['matrix'][0][0]} 条，局部最少。</p>
<p><b class="global">竖着加 stream-3 这一列</b>，总共 {addition} = {original[3]} 条，全局最少。</p>
<p>点第 02 步，核对哪一格多了 1。</p>""",
        f"""<h3>同一个入口，两种选择</h3>
<p>上次实验中，APISIX 自己运行 <code>least_conn</code>，第十条去了 <b>stream-0</b>。</p>
<p>这次调度器看三台入口的合计，选了 <b>stream-3</b>。它从 {original[3]} 条变成 {probe[3]} 条，和 stream-0 并列最少。</p>""",
        f"""<h3>第一条选完，第二条看见了吗？</h3>
<p>先断开第十条，从 {" / ".join(map(str, original))} 开始。第一个请求让 stream-3 的预占计数升到 {probe[3]}，第二次选择时读到的却还是 {original[3]}。</p>
<p>并发请求一拥而上，stream-3 最终有 {original[3]} + {frozen[3]-original[3]} = <b>{frozen[3]} 条</b>。所有入口同时追着同一个最小值，造成了新热点。</p>""",
        f"""<h3>为什么要先退回起点？</h3>
<p>如果沿用第 03 步的分布，最空的是 stream-0，只有 {frozen[0]} 条。退回起点后，最空的又是 stream-3，只有 {reset[3]} 条。</p>
<p>对照第 01 步，逐格核对这 {sum(reset)} 条连接的分布，再预测每台会分到多少条新连接。</p>""",
        f"""<h3>为什么还有一台少一条？</h3>
<p>按规则手算，第一条预占 stream-3 后，下一次选点看到 {" / ".join(map(str, probe))}。并列取编号小的，轮到 stream-0。</p>
<p>{count} ÷ {len(reserved)} = {q} 余 {r}。看最后一行，{r} 台各 {q + 1} 条，剩下一台 {q} 条，已经尽可能均匀。</p>""",
        f"""<h3>有 TCP 连接，就有用户在订阅吗？</h3>
<p>子协议不匹配，握手返回 HTTP {rejected['status']}。此时 APISIX-0 到上游还有 {rejected['upstream_tcp']} 条 TCP 连接，Stream 订阅和调度器预占都已归零。</p>
<p>HTTP 连接可以留在池中。下一次合法握手复用了其中 {rejected['reused_on_upgrade']} 条，收到报价后断开。表格记录最后一次断开后的结果。</p>""",
    ]


def render(stages) -> str:
    """Render the controlled nine-connection experiment from its six snapshots."""
    if not isinstance(stages, list) or len(stages) != 6:
        raise ValueError("全局选点回放需要六个阶段")
    totals = [_totals(stage["matrix"]) for stage in stages]
    original, _, frozen, reset, reserved, _ = totals
    if (stages[0]["matrix"] != stages[3]["matrix"] or sum(frozen) != sum(reserved)
            or any(n < old for result in (frozen, reserved) for old, n in zip(original, result))):
        raise ValueError("两次并发实验需要相同的起点和新增连接数")
    scale = max(1, *frozen, *reserved)
    charts = (_chart("03　共享旧快照", original, frozen, scale)
              + _chart("05　选点时立即预占", reset, reserved, scale))
    buttons, panels = [], []
    columns = "".join(f'<th scope="col"><span class="pod">stream-</span>{j}</th>' for j in range(4))
    for index, (stage, counts, lesson) in enumerate(zip(stages, totals, _lessons(stages, totals))):
        title = escape(stage["stage"])
        number = f"{index+1:02}"
        pressed = "true" if index == 0 else "false"
        buttons.append(f'<button type="button" aria-controls="stage-{index}" aria-pressed="{pressed}">'
                       f'<b>{number}</b>{title}</button>')
        rows = "".join(_row(f"apisix-{i}", row, "local" if i == 0 and sum(counts) else "")
                       for i, row in enumerate(stage["matrix"]))
        summary = _row("列合计", counts, "global" if sum(counts) else "")
        legend = ("蓝色标第一行最少，绿色标列合计最少。并列都标出。"
                  if sum(counts) else "连接已清空，所有单元格均为零。")
        hidden = "" if index == 0 else " hidden"
        panels.append(f"""<article id="stage-{index}"{hidden}>
<div class="heading"><h2>{number}　{title}</h2><small>共<strong>{sum(counts)}</strong>条连接</small></div>
<p class="note">{escape(stage["note"])}</p>
<div class="lesson">
<table>
<caption>每格为入口到 Stream 的连接数。{legend}</caption>
<thead><tr><th scope="col">入口</th>{columns}<th scope="col">合计</th></tr></thead>
<tbody>{rows}</tbody><tfoot>{summary}</tfoot>
</table>
<aside>{lesson}</aside>
</div>
</article>""")
    takeaway = (f'看 <b>stream-3</b> 这一行。它在两轮都从 {original[3]} 条起步，'
                f'用旧快照时接了 {frozen[3]-original[3]} 条新连接，立即预占时接了 {reserved[3]-reset[3]} 条。'
                '关键在于下一次选择能否看见前一次已经占用的名额。')
    return PAGE.substitute(buttons="".join(buttons), panels="".join(panels), charts=charts,
                           base=sum(original), extra=sum(frozen)-sum(original),
                           scale=scale, takeaway=takeaway)
