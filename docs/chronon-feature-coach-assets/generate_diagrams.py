"""Generate original diagrams with stdlib only. Render SVGs to PNG for WeChat."""
from pathlib import Path
import xml.etree.ElementTree as ET

ROOT=Path(__file__).resolve().parent
BG='#f5f7fb'; INK='#17283f'; MUTED='#52657e'; BLUE='#2459ce'; GREEN='#087e68'

def element(parent, tag, **attrs):
    return ET.SubElement(parent,tag,{k.replace('_','-'):str(v) for k,v in attrs.items()})

def text(svg,x,y,value,size=32,color=INK,anchor='start',weight='400',mono=False):
    t=element(svg,'text',x=x,y=y,fill=color,font_size=size,text_anchor=anchor,font_weight=weight,
              font_family='Menlo,monospace' if mono else 'PingFang SC,Noto Sans CJK SC,Microsoft YaHei,sans-serif')
    t.text=value

def canvas(title,subtitle):
    height=1200
    svg=ET.Element('svg',{'xmlns':'http://www.w3.org/2000/svg','width':'1200','height':str(height),'viewBox':f'0 0 1200 {height}'})
    element(svg,'rect',width=1200,height=height,fill=BG)
    text(svg,60,72,title,44,weight='650')
    text(svg,60,120,subtitle,28,color=MUTED)
    return svg

def box(svg,x,y,w,h,title,lines,color=BLUE):
    element(svg,'rect',x=x,y=y,width=w,height=h,rx=22,fill='white',stroke='#d6dfed',stroke_width=2)
    element(svg,'rect',x=x,y=y+20,width=7,height=h-40,rx=3,fill=color)
    text(svg,x+28,y+49,title,36,color=color,weight='600')
    for i,(line,size,mono) in enumerate(lines):text(svg,x+28,y+93+i*39,line,size,mono=mono)

def arrow(svg,x1,y1,x2,y2):
    element(svg,'line',x1=x1,y1=y1,x2=x2,y2=y2,stroke=MUTED,stroke_width=3)
    if x1==x2:
        element(svg,'path',d=f'M{x2-8} {y2-12} L{x2} {y2} L{x2+8} {y2-12}',fill='none',stroke=MUTED,stroke_width=3)
    else:
        element(svg,'path',d=f'M{x2-12} {y2-8} L{x2} {y2} L{x2-12} {y2+8}',fill='none',stroke=MUTED,stroke_width=3)

def save(name,svg):
    ET.indent(svg)
    (ROOT/f'{name}.svg').write_bytes(ET.tostring(svg,encoding='utf-8',xml_declaration=True))

s=canvas('交易怎样变成规则可以使用的值','本地实验的真实链路 · 图中箭头表示数据交接')
box(s,60,155,1080,120,'交易事实：Spark SQL 表', [('CSV 加载为 data.coach_movements',30,False)])
arrow(s,600,275,600,310)
box(s,60,315,1080,145,'Chronon 定义，Spark 执行', [('Source 读数据；GroupBy 定义聚合；Join 指定主体与时点',30,False),('Python 描述计算方法，保存定义后还需要执行任务',28,False)])
element(s,'path',d='M600 460 V485 H300 V515 M600 485 H900 V515',fill='none',stroke=MUTED,stroke_width=3)
box(s,60,520,500,145,'历史回算结果', [('Spark SQL 结果表',30,False),('可按历史主体、时间核对数值',27,False)],GREEN)
box(s,640,520,500,145,'在线聚合状态', [('upload 生成，写入 MongoDB',28,False),('状态与 schema 以二进制保存',27,False)],'#7546ad')
text(s,85,728,'历史表用于核对回算结果',29,color=GREEN)
text(s,85,775,'本轮在线查询走右侧链路',27,color=MUTED)
arrow(s,890,665,890,705)
box(s,640,710,500,130,'Chronon Fetcher', [('结合状态与查询时间取值',30,False)],'#7546ad')
element(s,'path',d='M890 840 V877 H600 V910',fill='none',stroke=MUTED,stroke_width=3)
box(s,60,915,1080,130,'Feature Factor → 表达式因子 → CEL', [('取得金额 → 算出比例 → 产生 pass / block',32,False)],GREEN)
text(s,60,1090,'本轮完成批量物化与 SDK 读取；后续再接入流式更新。',28,color=MUTED)
save('01-feature-pipeline',s)

s=canvas('同一个企业，为什么有两个特征值','窗口长度相同，观察时间不同；所有时间均为 UTC')
hours=[11.5,13,17,23,36.5]
def x(hour):return 80+hour/38*1040
for y,start,end,title,result in [
    (300,0,24,'站在 11 月 28 日 12:00，向前观察 24 小时','入金 300000，出金 95000'),
    (620,12,36,'站在 11 月 29 日 00:00，向前观察 24 小时','入金 100000，出金 95000')]:
    text(s,60,y-75,title,34,weight='600')
    element(s,'rect',x=x(start),y=y-28,width=x(end)-x(start),height=56,rx=12,fill='#dce9ff')
    element(s,'line',x1=80,y1=y,x2=1120,y2=y,stroke='#9badc7',stroke_width=3)
    for i,hour in enumerate(hours):
        included=start<hour<end
        element(s,'circle',cx=x(hour),cy=y,r=17,fill=BLUE if included else '#a5b1c2',stroke='white',stroke_width=3)
        text(s,x(hour),y-39,str(i+1),25,color=BLUE if included else MUTED,anchor='middle',weight='650')
    element(s,'line',x1=x(end),y1=y-43,x2=x(end),y2=y+45,stroke=GREEN,stroke_width=3)
    text(s,80,y+76,'11/27 12:00',26,color=MUTED)
    text(s,1120,y+76,'11/29 02:00',26,color=MUTED,anchor='end')
    text(s,80,y+136,result,39,color=GREEN,weight='600')
events=[('1','11/27 23:30','入金 200000'),('2','11/28 01:00','入金 100000'),('3','11/28 05:00','出金 60000'),('4','11/28 11:00','出金 35000'),('5','11/29 00:30','入金 900000')]
for i,(n,t,amount) in enumerate(events):
    col=i%2;row=i//2; xx=65+col*575;yy=855+row*78
    text(s,xx,yy,f'{n}   {t}',29,weight='600')
    text(s,xx+255,yy,amount,29)
text(s,60,1112,'第二个时点：1 已滑出窗口；5 尚未发生；2、3、4 仍被计入。',28,color=MUTED)
save('02-rolling-window',s)

s=canvas('特征、因子、规则，各自解决什么问题','沿着一次真实取值，观察职责如何逐层交接')
cards=[
    ('1  特征值：描述观察结果',[('inflow_minor = 100000',32,True),('outflow_minor = 95000',32,True)],BLUE),
    ('2  Feature Factor：把特征接进引擎',[('inflow_minor_24h 读取特征集 v1 的 inflow_minor',30,False),('不绑定 MongoDB 的字段或二进制编码',29,False)],'#7546ad'),
    ('3  表达式因子：组合已有因子',[('outflow_ratio_24h = 95000 / 100000 = 0.95',30,True),('复用两个金额因子，无须再次查询数据库',29,False)],BLUE),
    ('4  规则与决策：判断后怎样处理',[('入金 ≥ 50000 且比例 ≥ 0.90 → 命中',32,False),('本例命中返回 block；未命中返回 pass',30,False)],GREEN),
]
for i,(title,lines,color) in enumerate(cards):
    y=160+i*226
    box(s,60,y,1080,175,title,lines,color)
    if i<3:arrow(s,600,y+175,600,y+218)
text(s,60,1100,'特征平台负责供数；风控引擎通过因子取值，再执行规则。',30,color=MUTED)
save('03-feature-factor-rule',s)
print('Generated 3 SVG diagrams in',ROOT)
