"""Render the APISIX × Stream WebSocket snapshots as a self-contained HTML page."""

from html import escape
from string import Template


PAGE = Template("""<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>行情流实验台 · 谁的连接最少？</title>
<style>
*{box-sizing:border-box}
:root{--blue:#1852bc;--green:#00735d;--ink:#173451;--muted:#50677e;--line:#d5dfea}
body{margin:0;background:#eef3f8;color:var(--ink);font:15px/1.65 system-ui,"PingFang SC",sans-serif;font-variant-numeric:tabular-nums}
main{width:min(1010px,94%);margin:clamp(16px,4vw,42px) auto;overflow-wrap:anywhere}
h1,h2,h3,p{margin:0}
h1{font-size:clamp(22px,4vw,30px);line-height:1.4;margin:4px 0 6px}
h2{font-size:20px}h3{font-size:15px}
small,footer,caption{font-size:14px;color:var(--muted)}
header small{font-weight:600;color:var(--blue)}
nav{display:flex;flex-wrap:wrap;gap:8px;margin:20px 0 14px}
button,article{background:#fff;border:1px solid var(--line);border-radius:9px}
button{font:inherit;color:inherit;cursor:pointer;padding:8px 13px;max-width:100%;text-align:left}
button:hover{border-color:var(--blue)}
button[aria-pressed=true]{color:white;background:var(--blue);border-color:var(--blue)}
:focus-visible{outline:3px solid #e28720;outline-offset:3px}
article{padding:clamp(12px,3vw,30px);border-radius:16px;box-shadow:0 5px 16px #17345106}
.heading{display:flex;gap:8px 16px;align-items:baseline;flex-wrap:wrap;justify-content:space-between}
.heading strong{font-size:21px;margin-left:6px;color:var(--ink)}
.note{white-space:pre-wrap;color:#173e7d;margin-top:5px}
.scroll{overflow-x:auto;margin:20px 0 16px}
.matrix{width:100%;border-collapse:collapse;white-space:nowrap;text-align:center}
caption{text-align:left;padding-bottom:8px;white-space:normal}
th,td{padding:12px 8px;border-bottom:1px solid var(--line)}
th{font-weight:600;font-size:14px}tr>:first-child{text-align:left}
thead,tfoot,tr>:last-child{background:#f4f7fb}
thead{color:var(--muted)}
td{font-size:18px}
tfoot,tr>:last-child{font-weight:650}
tbody tr:first-child th,.local{color:var(--blue)}
tfoot th,.global{color:var(--green)}
.matrix .local,.matrix .global{font-weight:750;box-shadow:inset 0 -3px currentColor}
.local{background:#e9f1ff}.global{background:#def6ef}
.reading{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:12px}
section{padding:14px 16px;border-radius:10px}
section p{font-weight:650;margin:4px 0;color:var(--ink)}
.conclusion{margin-top:16px}
footer{padding:14px 2px}
@media(max-width:640px){
 .reading{grid-template-columns:1fr;gap:8px}
 button{font-size:14px;padding:8px 10px}
 th,td{padding:10px 3px}th{font-size:12px}td{font-size:15px}
 .matrix{white-space:normal}th,td{overflow-wrap:normal}
 .pod{display:block}section{padding:10px 12px}
}
@media(max-width:380px){
 main{width:96%}article{padding:10px 8px}
 th,td{padding:9px 2px}th{font-size:11px}td{font-size:14px}
}
</style>
</head>
<body>
<main>
<header>
<small>行情流实验台　/　WebSocket　/　least_conn</small>
<h1>谁的连接最少？先看你站在哪一层</h1>
<p>假设下一次握手到了 apisix-0。只看第一行，你会选哪台 Stream？再看最后一行，答案一样吗？</p>
</header>
<nav aria-label="选择实验阶段">$buttons</nav>
<div aria-live="polite">$panels</div>
<footer>颜色标出这批 WebSocket 连接的最小值，并列时全部标出。每台 APISIX 独立选点。表格还原了连接分布，无法直接读出负载均衡器的内部计数，也无法仅凭一个快照预测下一次握手。</footer>
</main>
<script>
const buttons = document.querySelectorAll('nav button');
const panels = document.querySelectorAll('article');
buttons.forEach((button, index) => {
  button.addEventListener('click', () => {
    buttons.forEach((b, i) => b.setAttribute('aria-pressed', i === index));
    panels.forEach((p, i) => p.hidden = i !== index);
  });
});
</script>
</body>
</html>""")


def _validate(matrix):
    if (not isinstance(matrix, list) or len(matrix) != 3
            or any(not isinstance(row, list) for row in matrix)
            or len(matrix[0]) not in (3, 4)
            or any(len(row) != len(matrix[0]) for row in matrix)):
        raise ValueError("连接矩阵需要 3 行，每行同为 3 列或 4 列")
    if any(type(n) is not int or n < 0 for row in matrix for n in row):
        raise ValueError("连接数必须是非负整数")


def _row(name, counts, minimums=(), color=""):
    cells = [f'<td class="{color}">{n:,}</td>' if j in minimums else f'<td>{n:,}</td>'
             for j, n in enumerate(counts)]
    return f'<tr><th scope="row">{name}</th>{"".join(cells)}<td>{sum(counts):,}</td></tr>'


def _minimums(counts):
    lowest = min(counts)
    return [j for j, value in enumerate(counts) if value == lowest]


def _summary(indices, count):
    names = "、".join(f"stream-{j}" for j in indices)
    return f'{names}　{"各" if len(indices) > 1 else ""}{count:,} 条'


def _panel(index, title, note, matrix):
    _validate(matrix)
    totals = [sum(column) for column in zip(*matrix)]
    local = _minimums(matrix[0])
    overall = _minimums(totals)
    columns = "".join(f'<th scope="col"><span class="pod">stream-</span>{j}</th>'
                      for j in range(len(totals)))
    rows = _row("apisix-0", matrix[0], local, "local")
    rows += "".join(_row(f"apisix-{i}", matrix[i]) for i in (1, 2))
    example = overall[0]
    addition = " + ".join(f"{row[example]:,}" for row in matrix)
    if local == overall:
        lesson = "两种看法得到的最少连接节点相同。仅凭这次重合，能证明三台 APISIX 共享计数吗？"
    elif set(local).isdisjoint(overall):
        lesson = "两个答案没有交集。只看 apisix-0 这行，连接最少的节点在全局并非最少。"
    else:
        lesson = "两个答案部分重合。遇到并列，先把所有最小值都圈出来，再比较两组节点。"
    hidden = "" if index == 0 else " hidden"
    return f"""<article id="stage-{index}"{hidden}>
<div class="heading"><h2>{title}</h2><small>连接总数<strong>{sum(totals):,}</strong> 条</small></div>
<p class="note">{note}</p>
<div class="scroll">
<table class="matrix">
<caption>每格表示从这一行的 APISIX 连到这一列的 Stream 的连接数，单位为条。</caption>
<thead><tr><th scope="col">入口</th>{columns}<th scope="col">行合计</th></tr></thead>
<tbody>{rows}</tbody>
<tfoot>{_row("列合计", totals, overall, "global")}</tfoot>
</table>
</div>
<div class="reading">
<section class="local"><h3>蓝色 · apisix-0 这一行最少</h3>
<p>{_summary(local, min(matrix[0]))}</p>
<small>横着读第一行，只数经过 apisix-0 的连接。</small></section>
<section class="global"><h3>绿色 · 三台入口合起来最少</h3>
<p>{_summary(overall, min(totals))}</p>
<small>竖着加 stream-{example} 这一列，{addition} = {totals[example]:,}。</small></section>
</div>
<p class="conclusion">{lesson}</p>
</article>"""


def render(stages):
    """Return an offline replay of three APISIX rows and three or four Stream columns."""
    if not isinstance(stages, list) or not stages:
        raise ValueError("请输入非空的实验阶段数组")
    buttons, panels = [], []
    for index, stage in enumerate(stages):
        title = f'{index + 1:02}　{escape(stage["stage"])}'
        pressed = "true" if index == 0 else "false"
        buttons.append(f'<button type="button" aria-controls="stage-{index}" '
                       f'aria-pressed="{pressed}">{title}</button>')
        panels.append(_panel(index, title, escape(stage["note"]), stage["matrix"]))
    return PAGE.substitute(buttons="".join(buttons), panels="".join(panels))
