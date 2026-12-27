"""python3 diagrams.py /path/to/load.json [--png]  (PNG export requires Node.js and sharp)."""
import argparse
import json
from pathlib import Path
import subprocess
from xml.etree.ElementTree import Element, SubElement, indent, tostring

ROOT = Path(__file__).resolve().parent
INK, SOFT, PAPER = '#102B3C', '#455E6C', '#FBFAF6'
TEAL, RED, BLUE = '#00776C', '#AC3C1B', '#3057A1'
LINE, MINT, PEACH = '#D0DCDB', '#E1F3EC', '#FDE8DB'


def rect(x, y, width, height, fill, radius=0):
    SubElement(svg, 'rect', x=str(x), y=str(y), width=str(width), height=str(height),
               fill=fill, rx=str(radius))


def text(x, y, content, size=40, color=INK, weight=500, anchor='start'):
    SubElement(svg, 'text', x=str(x), y=str(y), fill=color, **{
        'font-size': str(size), 'font-weight': str(weight), 'text-anchor': anchor,
        'font-family': 'Helvetica Neue, PingFang SC, Hiragino Sans GB, Noto Sans CJK SC, sans-serif',
    }).text = str(content)


def start(index, section, title):
    global svg
    svg = Element('svg', xmlns='http://www.w3.org/2000/svg', width='1080', height='1280',
                  viewBox='0 0 1080 1280')
    SubElement(svg, 'title').text = title
    rect(0, 0, 1080, 1280, PAPER)
    rect(54, 41, 12, 34, TEAL)
    text(86, 70, f'流式网关实验室   /   {section}', 36, TEAL, 650)
    text(1026, 70, f'0{index}   /   03', 34, SOFT, 600, 'end')
    text(54, 162, title, 60, INK, 700)


def save(name, png):
    indent(svg)
    path = ROOT / (name + '.svg')
    path.write_bytes(tostring(svg, encoding='utf-8', xml_declaration=True))
    if png:
        convert = "require('sharp')(process.argv[1]).png().toFile(process.argv[2])"
        subprocess.run(['node', '-e', convert, str(path), str(path.with_suffix('.png'))],
                       check=True, cwd=ROOT)


def compare(stages, png):
    start(1, '分配新连接', '连接数均分，推送量也均分吗？')
    base = stages['base']['nodes']
    assert [(n['node'], n['connections'], n['topics']) for n in base] == [('A',3,27),('B',3,3)]
    text(54, 239, '起点相同。两台各有 3 条连接，A 订 27 份，B 订 3 份。', 38, SOFT)
    text(54, 297, '每轮新增 6 条连接，每条订阅 4 个主题。', 38, SOFT)
    for y, key, title in [(350,'count','按连接数'), (748,'work','按负载')]:
        a, b = stages[key]['nodes']
        assert (a['node'],b['node']) == ('A','B')
        assert a['connections'] + b['connections'] == 12 and a['topics'] + b['topics'] == 54
        rect(54, y, 972, 3, LINE)
        text(54, y+69, title, 46, INK, 700)
        text(371, y+69, '节点 A', 38, BLUE, 650, 'middle')
        text(941, y+69, '节点 B', 38, TEAL, 650, 'middle')
        for j,(field, label, fmt) in enumerate([('connections','连接数','d'),
                                               ('topics','订阅份数','d'),
                                               ('received_fps','客户端收帧','.2f')]):
            cy = y+145+j*86
            left, right = a[field], b[field]
            text(54, cy+13, label, 40, INK, 550)
            text(371, cy+15, format(left,fmt), 45, BLUE, 700, 'middle')
            text(941, cy+15, format(right,fmt), 45, TEAL, 700, 'middle')
            share = round(360*left/(left+right))
            rect(472,cy-17,share,34,BLUE)
            rect(480+share,cy-17,360-share,34,TEAL)
    rect(54, 1146, 972, 3, LINE)
    text(54, 1203, '每行横条代表该行总量，左侧是 A，右侧是 B。', 38, SOFT)
    text(54, 1253, '客户端收帧按节点汇总，单位为帧/秒。', 38, SOFT)
    save('01-workload-split', png)


def slow(stage, png):
    start(2, '拆开看节点 B', '哪条连接跟不上推送速度？')
    before, after = stage['clients']
    prior = {c['id']: c['frames'] for c in before['clients']}
    seconds = (after['at_ms'] - before['at_ms'])/1000
    clients = [c for c in after['clients'] if c['node']=='B']
    assert sorted(c['topics'] for c in clients) == [1,1,1,9]
    node = next(n for n in stage['nodes'] if n['node']=='B')
    samples = [next(n for n in sample if n['node']=='B') for sample in stage['samples']]
    assert node['queued']==max(s['queued'] for s in samples)
    first, last = samples[0]['dropped'], samples[-1]['dropped']
    assert node['dropped']==last-first
    text(54, 240, '每份订阅每秒产生 10 帧。只放慢一条连接的写入。', 38, SOFT)
    text(54, 313, f'客户端采样 {seconds:.3f} 秒', 39, INK, 650)
    text(1026, 313, '速率单位为帧/秒', 37, SOFT, 500, 'end')
    for y, topics, title, color in [(355,1,'3 条正常连接合计',TEAL), (638,9,'1 条慢写连接',RED)]:
        group = [c for c in clients if c['topics']==topics]
        produced = sum(c['topics'] for c in group)*10
        received = sum(c['frames']-prior[c['id']] for c in group)
        rect(54,y,972,3,LINE)
        text(54,y+65,title,45,color,700)
        text(1026,y+65,f'每条订阅 {topics} 个主题',38,SOFT,500,'end')
        for j,(label, value, fill, fmt) in enumerate([('按配置生成',produced,'#8099A8','d'),
                                                      ('客户端收到',received/seconds,color,'.2f')]):
            cy = y+136+j*78
            text(54,cy+12,label,40)
            rect(307,cy-18,539,36,'#E5EBEB')
            rect(307,cy-18,round(539*value/90),36,fill)
            text(1026,cy+14,format(value,fmt),48,INK if j==0 else color,700,'end')
    rect(54,921,972,3,LINE)
    text(54,986,f'B 节点合计，服务端采样 {node["seconds"]:.3f} 秒',42,INK,700)
    rect(54,1028,451,156,MINT,16)
    rect(525,1028,501,156,PEACH,16)
    text(279,1080,'排队峰值',38,TEAL,600,'middle')
    text(279,1152,f'{node["queued"]} 帧',54,TEAL,700,'middle')
    text(776,1080,'采样期间新增丢帧',38,RED,600,'middle')
    text(776,1152,f'{last} − {first} = {last-first} 帧',47,RED,700,'middle')
    text(54,1250,'每条连接各有一个队列，最多容纳 64 帧。',38,SOFT)
    save('02-slow-writer', png)


def matrix(rows, png):
    start(3, '同一组连接，两种视角', '第十条连接会去哪台？')
    before,after = (r['matrix'] for r in rows[-2:])
    totals = [sum(c) for c in zip(*before)]
    assert before==[[0,1,1,1],[1,1,1,0],[1,1,1,0]]
    assert after==[[1,1,1,1],*before[1:]]
    text(54,239,'行是入口，列是推送节点，数字是已建立的连接数。',38,SOFT)
    for j in range(4):
        text(367+j*185,343,f'节点 {j}',40,SOFT,600,'middle')
    for i,row in enumerate([*before,totals]):
        y = 374+i*119
        rect(54,y,972,108, ['#E5EDFF','#EEF1EE','#EEF1EE',MINT][i],13)
        color = [BLUE,INK,INK,TEAL][i]
        text(77,y+69,'入口 '+str(i) if i<3 else '全局合计',42,color,650)
        for j,n in enumerate(row):
            x=367+j*185
            hit = (i,j) in [(0,0),(3,3)]
            if hit:
                rect(x-66,y+11,132,86,color,12)
            text(x,y+73,n,53,'white' if hit else color,700,'middle')
    text(54,943,'从入口 0 进来，只看第一行',45,BLUE,700)
    text(54,1008,'节点 0 是唯一的 0，实际接到第十条连接。',40,INK)
    text(54,1116,'按列相加，看四台节点的总数',45,TEAL,700)
    text(54,1181,'节点 3 只有 1 条。若看全局，就会选它。',40,INK)
    save('03-local-vs-global',png)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('data',type=Path)
    parser.add_argument('--png',action='store_true')
    args = parser.parse_args()
    stages = {s['key']: s for s in json.loads(args.data.read_text())['stages']}
    compare(stages,args.png)
    slow(stages['slow'],args.png)
    matrix(json.loads(args.data.with_name('routes.json').read_text()),args.png)
