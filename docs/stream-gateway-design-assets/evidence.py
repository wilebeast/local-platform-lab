"""Render figures 08–11 from quote-stream/balance/evidence. PNG export uses sharp."""
import argparse
import json
from pathlib import Path
import statistics
import subprocess
from xml.etree.ElementTree import Element, SubElement, indent, tostring

ROOT = Path(__file__).resolve().parent
PAPER, INK, TEAL, BLUE, WARM = '#F7F7F2', '#112F3D', '#00766A', '#2655AE', '#AD431C'
WHITE, MUTED, LINE = '#FFFFFF', '#49616B', '#D6E1E0'
GREENBG, BLUEBG, WARM_BG = '#E1F1EA', '#E8EFFB', '#FCE9DE'
FONT = 'Helvetica Neue, PingFang SC, Hiragino Sans GB, Noto Sans CJK SC, sans-serif'


class Figure:
    def __init__(self, index, title, height):
        self.root = Element('svg', xmlns='http://www.w3.org/2000/svg', width='1080',
                            height=str(height), viewBox=f'0 0 1080 {height}')
        SubElement(self.root, 'title').text = title
        self.box(0, 0, 1080, height, PAPER)
        self.box(54, 41, 12, 34, TEAL)
        self.label(86, 70, '流式网关设计   /   实验数据', 36, TEAL, 650)
        self.label(1026, 70, f'{index:02} / 12', 36, MUTED, 650, 'end')
        self.label(54, 160, title, 54, INK, 700)

    def label(self, x, y, content, size=38, fill=INK, weight=500, anchor='start'):
        SubElement(self.root, 'text', x=str(x), y=str(y), fill=fill, **{
            'font-family': FONT, 'font-size': str(size), 'font-weight': str(weight),
            'text-anchor': anchor
        }).text = str(content)

    def box(self, x, y, width, height, fill, radius=0):
        SubElement(self.root, 'rect', x=str(x), y=str(y), width=str(width),
                   height=str(height), fill=fill, rx=str(radius))

    def save(self, name, png):
        indent(self.root)
        file = ROOT / (name + '.svg')
        file.write_bytes(tostring(self.root, encoding='utf-8', xml_declaration=True))
        if png:
            script = """require('sharp')(process.argv[1]).png().toFile(process.argv[2])
                .catch(e => { console.error(e); process.exitCode=1 })"""
            subprocess.run(['node', '-e', script, str(file), str(file.with_suffix('.png'))],
                           cwd=ROOT, check=True)


def scale(dns, replay, png):
    def distribution(stage):
        return [stage['apisix'][f'apisix-{i}'] for i in range(3)]

    before, after, clean = map(distribution, (dns[1], dns[2], replay[-1]))
    assert before == [500, 500, 0] and after == [500, 500, 200]
    assert clean == [400]*3 and sum(after) == sum(clean) == 1200
    assert all(s['old_sockets_kept'] == 1000 for s in dns)
    assert all(s['driver']['reconnects'] == 0 for s in dns)
    f = Figure(8, '扩容后，老连接会跟着搬家吗？', 1330)
    f.label(54, 233, 'Nginx 使用最少连接策略，横条表示连接数。', 38, MUTED)
    stages = [
        ('发现第三台 APISIX', '动态 DNS，不重载', before),
        ('再增加 200 条连接', '原有 1,000 条全部保留', after),
        ('另一次实验', '1,200 条全部从头建连', clean)
    ]
    for k, (title, condition, values) in enumerate(stages):
        y = 281 + 309*k
        f.box(54, y, 972, 290, WHITE, 24)
        f.label(84, y+58, title, 42, INK, 700)
        f.label(996, y+58, condition, 35, MUTED, 500, 'end')
        for i, n in enumerate(values):
            cy = y + 116 + 65*i
            color = TEAL if i == 2 else BLUE
            f.label(84, cy+12, f'APISIX-{i}', 38, color, 600)
            f.box(295, cy-16, 550, 32, '#E7EFEE', 7)
            f.box(295, cy-16, round(550*n/500), 32, color, 7)
            f.label(996, cy+15, n, 46, color, 700, 'end')
    f.label(54, 1243, '第三台接走全部新增连接，仍只有 200 条。', 41, TEAL, 700)
    f.label(54, 1300, '全量重连只供实验对照。线上要防止集中重连。', 37, MUTED)
    f.save('08-scale', png)


def counts(row):
    return [sum(col) for col in zip(*row['matrix'])]


def choices(shared, pairs, png):
    base, frozen, reserved = (counts(shared[i]) for i in (0,2,4))
    assert base == counts({'matrix': pairs['base']}) == [2,3,3,1]
    assert frozen == [2,3,3,31] and reserved == [10,10,10,9]
    assert shared[2]['coordinator']['frozen'] and not shared[4]['coordinator']['frozen']
    assert len(pairs['rounds']) == 10

    def gap(record):
        n = counts(record)
        assert sum(n) == 39
        return max(n)-min(n)

    means = [statistics.mean(gap(p[mode]) for p in pairs['rounds'])
             for mode in ('random','p2c')]
    assert means == [7.3,3.2]
    f = Figure(9, '同样增加 30 条，为什么会扎堆？', 1330)
    f.label(54,233,'四台 Stream 先有 9 条连接，再由三个入口各接 10 条。',36,MUTED)
    f.box(54,280,972,544,WHITE,24)
    f.label(83,346,'实验一  /  共用一台调度器',43,INK,700)
    for j in range(4):
        f.label(438+158*j,426,f'节点 {j}',37,MUTED,550,'middle')
    for i,(key,values) in enumerate([('起点',base),('冻结旧读数',frozen),('选中即预占',reserved)]):
        cy = 496+91*i
        color = (INK,WARM,TEAL)[i]
        f.label(83,cy+14,key,39,color,650)
        for j,n in enumerate(values):
            x = 438+158*j
            bg = ('#EFF2F0',WARM_BG,GREENBG)[i]
            f.box(x-72,cy-39,144,78,WARM if n==31 else bg,12)
            f.label(x,cy+16,n,49,WHITE if n==31 else color,700,'middle')
    f.label(83,786,'都看到节点 3 只有 1 条，就会把 30 条都给它。',37,MUTED)
    f.box(54,855,972,364,WHITE,24)
    f.label(83,924,'实验二  /  各入口自己选，配对跑 10 轮',42,INK,700)
    f.label(83,985,'每轮都算「最多 − 最少」，再取平均，单位为条。',36,MUTED)
    for i,(name,n) in enumerate(zip(['随机选一台','本地 P2C'],means)):
        y = 1063+i*93
        color = (BLUE,TEAL)[i]
        f.label(83,y+14,name,39,color,650)
        f.box(314,y-20,535,40,'#E7EFEE',8)
        f.box(314,y-20,round(535*n/max(means)),40,color,8)
        f.label(992,y+18,f'{n:.1f}',51,color,700,'end')
    f.label(54,1296,'P2C 抽两台再比较。平均差距缩小，单台仍可能超限。',36,TEAL,650)
    f.save('09-choices',png)


def workload(load,png):
    d = {s['key']:s['nodes'] for s in load['stages']}
    for key in ('base','count','work'):
        for node in d[key]:
            assert node['dropped']==0
        assert [n['node'] for n in d[key]]==['A','B']
    assert [n['connections'] for n in d['base']]==[3,3]
    assert [n['topics'] for n in d['base']]==[27,3]
    assert [n['topics'] for n in d['count']]==[39,15]
    assert [n['topics'] for n in d['work']]==[27,27]
    for stage in load['stages']:
        if stage['key'] not in ('count','work'):
            continue
        begin, end = stage['clients']
        seconds = (end['at_ms'] - begin['at_ms']) / 1000
        frames = {c['id']:c['frames'] for c in begin['clients']}
        for node in stage['nodes']:
            clients = [c for c in end['clients'] if c['node']==node['node']]
            received = sum(c['frames']-frames[c['id']] for c in clients)
            assert round(received/seconds, 2)==node['received_fps']
    assert [n['connections'] for n in d['count']]==[6,6]
    assert [n['connections'] for n in d['work']]==[3,9]
    f = Figure(10,'6 比 6 和 3 比 9，哪组推送更均匀？',1308)
    f.label(54,237,'起点相同。两台各有 3 条连接，A 订了 27 份，B 订了 3 份。',35,MUTED)
    f.label(54,295,'每次新增 6 条连接，每条订阅 4 个主题。',38,MUTED)
    for y,mode,title in [(345,'count','按连接数'), (751,'work','按负载')]:
        a,b = d[mode]
        f.box(54,y,972,382,WHITE,24)
        f.label(84,y+67,title,42,INK,700)
        f.label(390,y+67,'节点 A',37,BLUE,650,'middle')
        f.label(915,y+67,'节点 B',37,TEAL,650,'middle')
        f.box(84,y+98,912,2,LINE)
        for i,(key,label,fmt) in enumerate([('connections','连接数','d'),
                                              ('topics','订阅份数','d'),
                                              ('received_fps','实收帧/秒','.2f')]):
            cy = y+151+87*i
            left,right = a[key],b[key]
            f.label(84,cy+13,label,38,INK,550)
            f.label(390,cy+16,format(left,fmt),45,BLUE,700,'middle')
            f.label(915,cy+16,format(right,fmt),45,TEAL,700,'middle')
            w = round(312*left/(left+right))
            f.box(492,cy-17,w,34,BLUE,5)
            f.box(500+w,cy-17,312-w,34,TEAL,5)
    f.label(54,1196,'每行横条表示该行总量。实收按客户端合计。',37,MUTED)
    f.label(54,1262,'6 条新连接都去 B，刚好补齐 6 × 4 = 24 份。',42,TEAL,700)
    f.save('10-workload',png)


def recovery(replay,png):
    f = Figure(11,'看到重连成功，就能宣布恢复吗？',1380)
    f.label(54,234,'折线为近 4 秒收到过实时报价的客户端数，共 1,200 个。',35,MUTED)
    for i,(before,after,layer,pod,title,color,code) in enumerate([
            (replay[2],replay[3],'apisix','apisix-0','删除一台 APISIX',WARM,1006),
            (replay[3],replay[4],'stream','stream-0','分批排空一台 Stream',TEAL,1001)]):
        y = 281+463*i
        affected = before[layer][pod]
        times = [t for t,n,_ in after['samples']]
        fresh = [n for t,n,_ in after['samples']]
        assert min(fresh) == after['sample_min_fresh'] and fresh[-1] == 1200
        first_dip = next(j for j, n in enumerate(fresh) if n < 1200)
        assert fresh.index(1200, first_dip) == len(fresh)-1
        assert times[-1] == after['observed_recovery_s']
        for field in ('acks','reconnects',f'close_{code}'):
            assert after['driver'][field]-before['driver'][field] == affected
        assert (affected,min(fresh)) == ((567,633),(341,1164))[i]
        f.box(54,y,972,437,WHITE,24)
        f.label(84,y+65,title,41,INK,700)
        f.label(993,y+65,f'{affected} 个客户端重订成功',36,color,650,'end')
        f.label(84,y+131,f'最低 {min(fresh):,} 个',39,color,700)
        f.label(993,y+131,f'{times[-1]:.2f} 秒 · 回升至 1,200 人',38,INK,600,'end')
        for label,h in [('1,200',186),('900',272),('600',358)]:
            f.box(226,y+h,750,2,LINE)
            f.label(192,y+h+12,label,35,MUTED,500,'end')
        points = [(round(226+750*t/6,2),round(y+186+(1200-n)*172/600,2))
                  for t,n in zip(times,fresh)]
        SubElement(f.root,'polyline',points=' '.join(f'{x},{v}' for x,v in points),
                   fill='none',stroke=color,**{'stroke-width':'7','stroke-linejoin':'round'})
        for j,(x,v) in enumerate(points):
            SubElement(f.root,'circle',cx=str(x),cy=str(v),fill=color,
                       r='11' if j in (fresh.index(min(fresh)),len(points)-1) else '5')
        for z in range(0,7,2):
            f.label(226+125*z,y+411,f'{z} 秒',35,MUTED,500,'middle')
    f.label(54,1258,'验收要从重连、重订，一直追到收到新报价。',41,TEAL,700)
    f.label(54,1322,'两次故障层级与影响人数不同，不能比较恢复快慢。',36,MUTED)
    f.save('11-recovery',png)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('evidence',type=Path)
    parser.add_argument('--png',action='store_true')
    args = parser.parse_args()

    def read(name):
        return json.loads((args.evidence / (name+'.json')).read_text(encoding='utf-8'))

    replay = read('evidence')
    scale(read('dns'),replay,args.png)
    choices(read('global'),read('p2c'),args.png)
    workload(read('load'),args.png)
    recovery(replay,args.png)
