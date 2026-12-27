"""Self-contained replay of paired WebSocket trials on three APISIX gateways."""

from itertools import permutations
from statistics import mean
from string import Template


PAGE = Template("""<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>行情流实验台 · WebSocket 本地 P2C</title>
<style>
*{box-sizing:border-box}
:root{--blue:#1852bc;--green:#00735d;--rust:#a84a13;--ink:#173451;--muted:#50677e;--line:#d5dfea;--paper:#f4f7fb}
body{margin:0;background:#eef3f8;color:var(--ink);font:15px/1.65 system-ui,"PingFang SC",sans-serif;font-variant-numeric:tabular-nums}
main{width:min(1040px,94%);margin:clamp(16px,3vw,38px) auto}
h1,h2,h3,p,figure{margin:0}
h1{font-size:clamp(23px,4vw,30px);line-height:1.4;margin:4px 0 6px}
h2{font-size:20px}h3{font-size:17px}
small,footer{font-size:14px;color:var(--muted)}
header small{color:var(--blue);font-weight:650}
section{margin:16px 0;background:white;border:1px solid var(--line);border-radius:16px;padding:clamp(14px,2.5vw,26px)}
section>p,aside p{margin-top:6px}
nav{display:grid;grid-template-columns:repeat(6,minmax(0,1fr));gap:6px;margin:12px 0 16px}
#rounds{grid-template-columns:repeat(10,minmax(0,1fr))}
button{font:inherit;font-weight:600;background:var(--paper);border:1px solid var(--line);border-radius:8px;color:inherit;cursor:pointer;min-height:44px;padding:5px 0}
button:hover{border-color:var(--blue)}
button:focus-visible{outline:3px solid #d97715;outline-offset:2px}
button[aria-pressed=true]{color:white;background:var(--blue);border-color:var(--blue)}
button span{display:block;font-size:13px;font-weight:450}
button[aria-pressed=true] b{color:inherit}
.grid{display:grid;grid-template-columns:1fr 1fr;align-items:center;gap:clamp(15px,2.4vw,28px)}
.stats{grid-template-columns:1.55fr 1fr}
@media(min-width:921px){#probes+div .grid{grid-template-columns:1.55fr 1fr}}
aside{border-left:3px solid var(--line);padding-left:16px}
table{width:100%;border-collapse:collapse;text-align:center;white-space:nowrap}
th,td{border-bottom:1px solid var(--line);padding:6px 3px}
th{font-size:14px;font-weight:600}td{font-size:17px}
thead,tfoot,tr>:last-child{background:var(--paper)}
thead{color:var(--muted)}
tfoot,tr>:last-child{font-weight:700}
tr>:first-child{text-align:left;padding-left:8px}
.candidate{color:var(--blue);background:#e9f1ff;font-weight:700;box-shadow:inset 0 -3px currentColor}
.pick,.p2c{color:var(--green)}.random{color:var(--rust)}
.pick{background:#def6ef;font-weight:750;box-shadow:inset 0 -3px currentColor}
.stats{margin:14px 0}
.stats strong{font-size:20px}
.strip{border-top:1px solid var(--line);padding-top:12px;margin-top:14px}
figcaption{display:flex;justify-content:space-between;flex-wrap:wrap;align-items:baseline;margin-bottom:6px;font-weight:650}
figure table{color:var(--ink)}
.random{--bar:#a84a13}.p2c{--bar:#00735d}
.meter{background:linear-gradient(var(--bar),var(--bar)) left bottom / var(--width) 4px no-repeat,var(--paper)}
@media(max-width:920px){.grid{grid-template-columns:1fr}aside{padding-left:12px}#rounds{grid-template-columns:repeat(5,minmax(0,1fr))}}
@media(max-width:620px){
 main{width:95%}section{padding:14px 10px}h2{font-size:18px}
 nav{grid-template-columns:repeat(3,minmax(0,1fr))}button{font-size:14px}
 th,td{padding:7px 2px}th{font-size:12px}td{font-size:15px}tr>:first-child{padding-left:2px}
 .pod{display:block}small,footer{font-size:13px}
}
@media(max-width:370px){th{font-size:11px}td{font-size:14px}nav{gap:4px}button span{font-size:12px}}
@media print{nav{display:none}article[hidden]{display:block}article{break-inside:avoid;margin:16px 0}*{print-color-adjust:exact}}
</style>
<noscript><style>nav{display:none}article[hidden]{display:block}article{margin:20px 0}</style></noscript>
</head>
<body><main>
<header>
<small>行情流实验台　/　WebSocket 本地 P2C　/　离线回放</small>
<h1>每次只比较两台，连接能分得更均匀吗？</h1>
<p>三台 APISIX 各自选点，不用全局调度器。每次握手，从四台 Stream 中抽两台不同的候选，选本入口计数较小的那台。已建立的连接和握手中的预占都算在内，计数相同就选第一台。</p>
</header>
<section>
<h2>第十条连接抽到了 Stream-3，为什么它还会落选？</h2>
<p>从 APISIX-0 进入，每次都从原有的 9 条连接开始。这里逐一试遍 4 × 3 种有序组合。先看 (3, 0)，再点 (3, 1)，看看换掉第二个候选有什么影响。</p>
<nav id="probes" aria-label="选择两个候选的编号，左边为第一候选">$probe_buttons</nav>
<div aria-live="polite">$probes</div>
<p class="strip">12 次试选中，Stream-0 到 3 分别被选了 <b>$counts</b> 次。Stream-0 在第一行的计数为 0，出现在任一位置都能胜出。</p>
</section>
<section id="summary">
<h2>再同时接入 30 条，比较 $n 轮随机分配和本地 P2C</h2>
<p>每轮两组都从同样的 9 条开始，三个入口各加 10 条，合计 39 条。两组使用相同的随机候选对。<b class="random">随机组</b>直接选第一台，<b class="p2c">本地 P2C</b> 多比较一次。</p>
<div class="grid stats">
<table aria-label="各轮连接数统计，单位为条">
<thead><tr><th>方法</th><th>平均极差</th><th>平均峰值</th><th>最大峰值</th></tr></thead>
<tbody>$summary</tbody>
</table>
<aside><h3>按极差比较，本地 P2C</h3><strong id="score">$score</strong>
<p>每轮 39 条连接到齐后，取四台 Stream 列合计的最大值为峰值。最大值减去最小值就是极差，越小越均匀。</p></aside>
</div>
<small>点一轮看分配明细。按钮下方按「随机组 / 本地 P2C」列出极差，表底的横条用同一刻度表示各台连接数。</small>
<nav id="rounds" aria-label="按轮次查看两组极差">$round_buttons</nav>
<div aria-live="polite">$rounds</div>
<p class="strip">这里只比较这 $n 轮的连接分布。各入口看到的计数不同，局部选了较空的一台，全局极差仍可能比随机组大。连接数也无法直接反映带宽和 CPU 开销。</p>
</section>
<footer>上关存档　全局调度器在选点时立即预占，四台分别有 $archive 条连接，极差 $gap 条。该次结果单独列出，不计入本次配对统计。回放只读取页面内的数据，不会建立连接或发起请求。</footer>
</main>
<script>
document.querySelectorAll('nav').forEach(nav => {
  const buttons = nav.querySelectorAll('button');
  buttons.forEach(button => button.addEventListener('click', () => {
    buttons.forEach(b => {
      b.setAttribute('aria-pressed', b === button);
      document.getElementById(b.getAttribute('aria-controls')).hidden = b !== button;
    });
  }));
});
</script>
</body></html>""")


def _totals(matrix):
    if len(matrix) != 3 or any(len(row) != 4 for row in matrix) or any(
            type(n) is not int or n < 0 for row in matrix for n in row):
        raise ValueError("需要三行四列非负整数连接数")
    return [sum(column) for column in zip(*matrix)]


def _matrix(matrix, base=None, pair=(), scale=None):
    head = "".join(f'<th scope="col"><span class="pod">Stream-</span>{i}</th>' for i in range(4))
    before = [*base, _totals(base)] if base else None
    rows = []
    for i, row in enumerate([*matrix, _totals(matrix)]):
        cells = []
        for j, n in enumerate(row):
            if before and n != before[i][j]:
                cells.append(f'<td class="pick">{before[i][j]}→{n}</td>')
            elif i == 0 and j in pair:
                cells.append(f'<td class="candidate">{n}</td>')
            elif scale and i == 3:
                cells.append(f'<td class="meter" style="--width:{n / scale:.4%}">{n}</td>')
            else:
                cells.append(f'<td>{n}</td>')
        name = f"APISIX-{i}" if i < 3 else "列合计"
        rows.append(f'<tr><th scope="row">{name}</th>{"".join(cells)}<td>{sum(row)}</td></tr>')
    return (f'<table><thead><tr><th>入口</th>{head}<th>合计</th></tr></thead>'
            f'<tbody>{"".join(rows[:3])}</tbody><tfoot>{rows[3]}</tfoot></table>')


def _panel(key, label, body, active):
    pressed, hidden = ("true", "") if active else ("false", " hidden")
    return (f'<button type="button" aria-controls="{key}" aria-pressed="{pressed}">{label}</button>',
            f'<article id="{key}"{hidden}><div class="grid">{body}</div></article>')


def render(data) -> str:
    """Render the twelve tenth-connection probes and the paired burst results."""
    base, probes, rounds, archive = (data[k] for k in ("base", "probes", "rounds", "global"))
    if (base != [[0, 1, 1, 1], [1, 1, 1, 0], [1, 1, 1, 0]] or archive != [10, 10, 10, 9]
            or sorted((p["a"], p["b"]) for p in probes) != list(permutations(range(4), 2)) or not rounds):
        raise ValueError("请核对起点、上一关结果、12 种候选对和配对轮次")
    local, counts, probe_panels = base[0], [0] * 4, []
    for p in probes:
        a, b, pick = p["a"], p["b"], p["pick"]
        destination = a if local[a] <= local[b] else b
        expected = [row.copy() for row in base]
        expected[0][destination] += 1
        if p["matrix"] != expected or pick != destination:
            raise ValueError("第十条连接的去向与本地计数不符")
        counts[pick] += 1
        reason = "两台一样多，选排在前面的" if local[a] == local[b] else "选本入口连接较少的"
        body = f"""{_matrix(p["matrix"], base, (a, b))}
<aside><h3>({a}, {b}) 选中 <span class="p2c">Stream-{pick}</span></h3>
<p>只读第一行的两个候选。选点前，Stream-{a} 有 {local[a]} 条，Stream-{b} 有 {local[b]} 条。{reason} Stream-{pick}。</p>
<p>绿色箭头显示接入前后的变化。原先列合计为 2、3、3、1，Stream-3 全局最少。入口看不到这一行。</p></aside>"""
        probe_panels.append(_panel(f"probe-{a}-{b}", f"({a}, {b})", body, (a, b) == (3, 0)))
    methods = {"random": "随机组", "p2c": "本地 P2C"}
    stats = {k: [] for k in methods}
    for trial in rounds:
        for key in methods:
            matrix = trial[key]["matrix"]
            totals = _totals(matrix)
            if any(sum(row) != 13 or min(n - o for n, o in zip(row, old)) < 0 for row, old in zip(matrix, base)):
                raise ValueError("每个入口必须保留原有连接并新增十条")
            stats[key].append((max(totals) - min(totals), max(totals)))
    summary, panels, score = [], [], [0, 0, 0]
    scale = max(peak for results in stats.values() for _, peak in results)
    for key, name in methods.items():
        gaps, peaks = zip(*stats[key])
        summary.append(f'<tr class="{key}"><th scope="row">{name}</th><td>{mean(gaps):.1f}</td>'
                       f'<td>{mean(peaks):.1f}</td><td>{max(peaks)}</td></tr>')
    for i, trial in enumerate(rounds):
        left, right = (stats[key][i][0] for key in methods)
        score[0 if left > right else 1 if left == right else 2] += 1
        figures = []
        for key, name in methods.items():
            gap, peak = stats[key][i]
            figures.append(f'<figure class="{key}"><figcaption>第 {i+1} 轮 · {name}'
                           f'<span>峰值 {peak}　极差 {peak} − {peak-gap} = {gap}</span></figcaption>'
                           f'{_matrix(trial[key]["matrix"], scale=scale)}</figure>')
        label = f'<span>第 {i+1} 轮</span><b class="random">{left}</b> / <b class="p2c">{right}</b>'
        panels.append(_panel(f"round-{i+1}", label, "".join(figures), i == 0))
    probe_buttons, probes = zip(*probe_panels)
    round_buttons, results = zip(*panels)
    return PAGE.substitute(probe_buttons="".join(probe_buttons), probes="".join(probes),
                           counts="、".join(map(str, counts)), n=len(rounds), summary="".join(summary),
                           score="{} 胜　{} 平　{} 负".format(*score), round_buttons="".join(round_buttons),
                           rounds="".join(results), archive="、".join(map(str, archive)), gap=max(archive)-min(archive))
