"""Draw the architecture and lifecycle diagrams. Pass --png for sharp export."""
from pathlib import Path
from xml.etree import ElementTree as ET
import argparse
import subprocess

OUT = Path(__file__).resolve().parent
PAPER, INK, GREEN, BLUE, FIRE = '#F7F7F2', '#112F3D', '#00766A', '#2655AE', '#AD431C'
MUTE, RULE, PALE, MINT, WARM = '#45616A', '#C6D7D7', '#E6EDFC', '#DFF1EB', '#FCE9DD'
WHITE = '#FFFFFF'
FONT = 'Helvetica Neue, PingFang SC, Hiragino Sans GB, Noto Sans CJK SC, sans-serif'


def obj(kind, **attrs):
    return ET.SubElement(svg, kind, {k.replace('_', '-'): str(v) for k,v in attrs.items()})


def label(x,y,s,size=39,ink=INK,weight=500,anchor='start'):
    obj('text',x=x,y=y,font_family=FONT,font_size=size,font_weight=weight,
        text_anchor=anchor, fill=ink).text = str(s)


def mid(x,y,s,size=39,ink=INK,weight=500):
    label(x,y,s,size,ink,weight,'middle')


def box(x,y,w,h,c=WHITE,r=18,stroke='none',sw=2):
    obj('rect',x=x,y=y,width=w,height=h,rx=r,fill=c,stroke=stroke,stroke_width=sw)


def line(x,y,u,v,c=RULE,sw=3,dash='none'):
    obj('line',x1=x,y1=y,x2=u,y2=v,stroke=c,stroke_width=sw,stroke_dasharray=dash)


def arrow(x,y,u,v,c=GREEN):
    assert x==u or y==v
    dx,dy = (u>x)-(u<x), (v>y)-(v<y)
    line(x,y,u-dx*10,v-dy*10,c,5)
    points=[(u,v),(u-dx*19-dy*12,v-dy*19+dx*12),(u-dx*19+dy*12,v-dy*19-dx*12)]
    obj('polygon',points=' '.join(f'{a},{b}' for a,b in points),fill=c)


def begin(n,section,title,sub,height=1240):
    global svg
    svg=ET.Element('svg',xmlns='http://www.w3.org/2000/svg',width='1080',
                   height=str(height),viewBox=f'0 0 1080 {height}')
    obj('title').text=title
    obj('desc').text=sub
    box(0,0,1080,height,PAPER,0)
    box(54,42,12,34,GREEN,1)
    label(87,71,'流式网关设计   /   '+section,36,GREEN,650)
    code = f'{n:02} / 12' if isinstance(n, int) else f'图 {n}'
    label(1026,71,code,35,MUTE,600,'end')
    label(54,159,title,55,INK,700)
    label(54,230,sub,38,MUTE)


def save(name):
    ET.indent(svg)
    file=OUT / (name+'.svg')
    file.write_bytes(ET.tostring(svg,encoding='utf-8',xml_declaration=True))
    if png:
        cmd="require('sharp')(process.argv[1]).png().toFile(process.argv[2]).catch(e=>{console.error(e);process.exit(1)})"
        subprocess.run(['node','-e',cmd,str(file),str(file.with_suffix('.png'))],check=True,cwd=OUT)


def tile(x,y,w,h,title,sub,color,fill):
    box(x,y,w,h,fill)
    mid(x+w/2,y+h/2-8,title,44,color,700)
    mid(x+w/2,y+h/2+47,sub,36,INK)


def promises():
    begin(1,'业务责任','同一个数字，背后有几种承诺？','同一笔公开报价，分别由三个团队负责什么？',1210)
    for i,(who,q,answer,rule,c,tint) in enumerate([
        ('行情团队','市场给了新价格吗？','判定来源、报价与截止时间','没有新观测，保留原截止时间',BLUE,PALE),
        ('交付团队','这台设备能把它当实时价吗？','网关传递状态，页面检查有效期','没有后续消息，页面也要按时撤价',GREEN,MINT),
        ('交易团队','用户点击确认，可以按它成交吗？','交易服务重新核验执行条件','展示价本身不授予成交许可',FIRE,WARM)]):
        y=284+i*255
        box(54,y,972,227,WHITE)
        box(54,y+1,222,225,tint,17)
        mid(165,y+80,f'0{i+1}',48,c,700)
        mid(165,y+150,who,40,c,700)
        label(310,y+62,q,40,INK,700)
        label(310,y+125,answer,37,c,600)
        label(310,y+178,rule,36,MUTE)
    line(54,1074,1026,1074)
    label(54,1146,'本文聚焦前两项。成交仍由交易系统裁决。',40,INK,650)
    save('01-promises')


def architecture():
    begin(2,'应用架构 · 目标设计','查询和推送，为什么分两条路？','箭头表示价格数据流向。命令与回执另见图 03。',1280)
    tile(54,291,972,151,'行情服务  Quote','用同一份已发布的完整快照回答查询、供给推送',BLUE,PALE)
    for x,c,k,a,t,b in [(54,BLUE,'GetPrices','BFF','处理一次 HTTP 查询','打开页面取首屏'),
                        (559,GREEN,'SubscribePrices','Stream','管理连接和订阅','停留页面看更新')]:
        m=x+233
        arrow(m,445,m,590,c)
        box(x+27,486,413,58,PAPER,0)
        mid(m,529,k,39,c,650)
        tile(x,594,466,166,a,t,c,WHITE)
        arrow(m,761,m,860,c)
        box(x+76,782,318,57,PAPER,0)
        mid(m,824,'HTTP 响应' if x==54 else 'WebSocket 推送',36,c,600)
        box(x,866,466,96,PALE if x==54 else MINT)
        mid(m,928,b,40,c,700)
    box(54,982,971,133,INK)
    mid(540,1038,'同一张行情页',43,WHITE,700)
    mid(540,1088,'流接管展示后，迟到的首屏响应不能覆盖新值',36,WHITE)
    label(54,1204,'两个接口复用定价规则，各自处理交付失败。',39,INK,650)
    save('02-applications')


def reply_route():
    begin('02A','查询回包 · 目标设计','小周的查询先完成，结果怎么送回？',
          '向下跟着绿色箭头读。虚线一侧的请求仍在等待。',1470)
    box(54,282,972,264,WHITE)
    mid(540,343,'Quote   ·   两次查询共用一条 HTTP/2 连接',41,INK,700)
    box(78,382,924,132,INK)
    line(540,404,540,492,'#70939B')
    mid(309,463,'流 1   ·   等待中',44,'#D0DFE3',600)
    mid(771,463,'流 3   ·   先返回',44,'#7AF6D2',700)
    for y,name,left,right in [
        (612,'BFF   ·   两个请求各自写回响应','小林的查询','小周的查询'),
        (957,'APISIX   ·   按请求上下文找到来路','U1 对应 D1','U2 对应 D2')
    ]:
        box(54,y,972,212,WHITE)
        mid(540,y+61,name,41,INK,700)
        for x,caption,tint,c in [(309,left,PALE,BLUE),(771,right,MINT,GREEN)]:
            box(x-212,y+92,424,94,tint)
            mid(x,y+154,caption,43,c,650)
    for start,end,txt in [(514,612,''),(824,957,'U'),(1169,1300,'D')]:
        line(309,start,309,end,'#879CA5',5,'10 11')
        arrow(771,start,771,end,GREEN)
        if txt:
            mid(232,(start+end)/2+13,txt+'1',42,MUTE,650)
            mid(844,(start+end)/2+13,txt+'2',42,GREEN,700)
    for x,t,c in [(309,'小林   ·   还在等',BLUE),(771,'小周   ·   先看到价格',GREEN)]:
        box(x-212,1300,424,107,c)
        mid(x,1369,t,39,WHITE,700)
    save('02a-reply')


def push_route():
    begin('02B','主动推送 · 单个网关','两部手机都在线，行情发给谁？',
          '小周刚退订。箭头表示消息去向，两条通道仍然连通。',1510)
    box(54,282,972,107,INK)
    mid(540,351,'Quote   ·   发布新报价 26.81 元',45,WHITE,700)
    arrow(540,389,540,496)
    label(579,457,'一条 gRPC 订阅流',37,GREEN,650)
    box(54,497,972,316,WHITE)
    mid(540,560,'Stream   ·   哪些连接还订着最新价？',42,INK,700)
    for x,name,msg,fg,tint in [(309,'c7   ·   小林','仍订阅最新价',GREEN,MINT),
                               (771,'c8   ·   小周','已退订最新价',FIRE,WARM)]:
        box(x-212,604,424,173,tint)
        mid(x,673,name,43,fg,700)
        mid(x,738,msg,39,INK,600)
    for start,end in [(777,936),(1042,1176)]:
        arrow(309,start,309,end)
        line(771,start,771,end,'#879CA5',5,'10 11')
    mid(204,886,'推送',38,GREEN,650)
    mid(904,886,'不推送',38,MUTE,650)
    box(54,936,972,106,WHITE)
    mid(540,1004,'APISIX   ·   各自沿已建立的通道转发',41,INK,650)
    mid(181,1121,'WebSocket',35,GREEN,650)
    mid(899,1121,'WebSocket',35,MUTE,650)
    for x,title,msg,fg,bg in [(309,'小林的手机','收到 26.81 元',GREEN,MINT),
                              (771,'小周的手机','没有新行情推送',MUTE,WHITE)]:
        tile(x-212,1176,424,162,title,msg,fg,bg)
    line(54,1384,1026,1384)
    mid(540,1452,'退订回执发给小周，新行情只发给小林。',40,INK,650)
    save('02b-push')


def exchange():
    begin(3,'协作时序 · 公开行情','订阅成功时，页面能画价格了吗？','从上往下读。省略 HTTP 升级和心跳。',1380)
    for x,t,c in [(162,'页面',BLUE),(918,'Stream',GREEN)]:
        box(x-108,285,216,87,c)
        mid(x,343,t,42,WHITE,650)
        line(x,372,x,1220,c,3,'10 10')
    for i,(msg,to_server) in enumerate([
           ('connected   连接已就绪',False),('s1   订阅 price',True),
           ('s1   受理成功',False),('push   首份完整快照',False),
           ('u1   退订 price',True),('u1   退订成功',False)]):
        y=478+113*i+(95 if i>=3 else 0)+(64 if i>=4 else 0)
        c=BLUE if to_server else GREEN
        mid(540,y-24,msg,40,c,650)
        left,right=(162,918) if to_server else (918,162)
        arrow(left,y,right,y,c)
    box(200,737,680,77,WARM)
    mid(540,789,'到这里，仍可能没有可显示的价格',37,FIRE,650)
    line(54,1250,1026,1250)
    mid(540,1322,'收到退订回执后，这次订阅不再产生新推送。',38,INK,600)
    save('03-session')


def routes():
    begin(4,'数据结构 · 多主题推演','两张索引，分别回答哪两个问题？','同一台网关，甲订阅两个主题，乙只订其中一个。',1210)
    for x,label_text,c in [(225,'连接',BLUE),(855,'主题',GREEN)]:
        mid(x,332,label_text,42,c,700)
    line(396,452,683,452,GREEN,6)
    line(396,452,683,650,BLUE,6)
    line(396,650,683,650,GREEN,6)
    for y,client,topic in [(452,'甲 · c7','最新价'),(650,'乙 · c8','涨幅榜')]:
        box(54,y-66,342,132,PALE)
        mid(225,y+15,client,44,BLUE,650)
        box(684,y-66,342,132,MINT)
        mid(855,y+15,topic,44,GREEN,650)
    for i,(heading,body,c) in enumerate([
       ('涨幅榜更新，发给谁？','按主题找连接，得到 c7、c8。',GREEN),
       ('甲断开，清理哪些关系？','按连接找主题，移除两条边。乙仍在。',BLUE)]):
        y=788+176*i
        box(54,y,972,151,WHITE)
        label(89,y+59,heading,41,c,700)
        label(89,y+116,body,38)
    label(54,1173,'一条线代表一份订阅。单主题实验只需一个开关。',36,MUTE)
    save('04-subscriptions')


def fanout():
    begin(5,'组件架构 · 单实例实验','两个页面订阅，上游开几条流？','绿色箭头是快照流向。蓝框内是一个网关进程。',1315)
    box(181,274,718,100,INK)
    mid(540,339,'Quote   每秒发布一份完整快照',40,WHITE,650)
    box(54,455,972,630,PALE,26)
    label(86,519,'Stream',39,BLUE,700)
    arrow(540,375,540,544)
    label(578,436,'一条 gRPC 流',36,GREEN,600)
    box(109,548,862,100,WHITE)
    mid(540,611,'pump 接收   →   project 校验并编码',40,INK,650)
    arrow(540,648,540,716)
    box(109,717,862,110,GREEN)
    mid(540,785,'watch   只保留最新一份公开快照',40,WHITE,700)
    for x,t in [(302,'甲'),(778,'乙')]:
        arrow(x,827,x,907)
        box(x-197,908,394,126,WHITE)
        mid(x,962,'连接任务 '+t,40,BLUE,700)
        mid(x,1010,'独立控制写入',36,MUTE)
        arrow(x,1035,x,1146)
        box(x-198,1147,396,93,MINT)
        mid(x,1208,'浏览器 '+t,39,GREEN,700)
    mid(540,1291,'共享计算和编码。每条下游连接都要发一份。',36,INK,600)
    save('05-fanout')


def slow():
    begin(6,'交付策略 · 教学例子','如果只发最后一条，会出什么错？','起始总量为 100，连接恢复时只收到第三次更新。',1220)
    for j,(title,vals,tint,c,answer,explain) in enumerate([
        ('完整快照，每次给出当前总量',['90','80','85'],MINT,GREEN,
         '保留最后一份，结果仍为 85。','每一份都能独立还原当前状态。'),
        ('增量，从原有的 100 开始计算',['−10','−10','+5'],WARM,FIRE,
         '只收到 +5，误算为 105。','完整计算为 100 − 10 − 10 + 5 = 85。')]):
        y=284+j*408
        box(54,y,972,378,WHITE)
        label(87,y+62,title,41,INK,650)
        for k,v in enumerate(vals):
            x=89+322*k
            box(x,y+102,254,102,tint if k<2 else c)
            mid(x+127,y+170,v,52,c if k<2 else WHITE,700)
            if k<2: arrow(x+264,y+153,x+310,y+153,c)
        label(90,y+280,answer,42,c,700)
        label(90,y+337,explain,38,MUTE)
    label(54,1157,'增量缺失时，先补缺口或重取基线，再恢复展示。',37,INK,600)
    save('06-snapshot-delta')


def clock():
    begin(7,'故障时间线 · 单源实验','消息每秒都到，为什么要撤价？','时间为 UTC。最后一次有效观测在 02:51:10。',1270)
    line(291,344,291,946,MUTE,4)
    for i,(t,msg,detail,c,tint) in enumerate([
      ('02:51:10','实时显示 0.99995','有效期从这次观测起算 10 秒',GREEN,MINT),
      ('02:51:11','标记为末次报价','新的批次来了，报价时间没变',BLUE,PALE),
      ('02:51:20','撤掉数字','全量为空。本地计时也已到期',FIRE,WARM),
      ('02:51:21','恢复显示 0.99995','价格相同，已收到新观测',GREEN,MINT)]):
        y=290+i*190
        label(54,y+90,t,43,c,650)
        obj('circle',cx=291,cy=y+74,r=16,fill=c)
        box(343,y,683,152,tint)
        label(372,y+62,msg,42,c,700)
        label(372,y+119,detail,37)
    line(54,1079,1026,1079)
    label(54,1145,'采样时间、打包时间持续前进。',39,MUTE)
    label(54,1207,'它们都不能延长上一笔报价的有效期。',41,INK,650)
    save('07-expiry')


def topology():
    begin(12,'技术架构 · 参考部署','故障发生在哪一段，谁来恢复？','箭头表示主动发起的连接，行情沿反向传递。',1500)
    box(282,280,516,92,INK)
    mid(540,340,'浏览器 / App',43,WHITE,700)
    arrow(540,372,540,450)
    label(581,422,'WSS',35,GREEN,650)
    box(54,452,972,98,WHITE)
    mid(540,516,'Nginx   ·   为新握手选择入口',41,INK,650)
    for x in [279,801]:
        arrow(x,550,x,623)
        box(x-225,624,450,111,PALE)
        mid(x,693,'APISIX  '+('0' if x==279 else '1'),43,BLUE,700)
    for x in [279,801]:
        line(x,735,x,799,BLUE,5)
    line(209,799,871,799,BLUE,5)
    for i,x in enumerate([209,540,871]):
        arrow(x,799,x,866,BLUE)
        box(x-155,867,310,105,MINT)
        mid(x,931,'Stream '+str(i),41,GREEN,700)
        arrow(x,972,x,1074)
    box(54,1076,972,102,WHITE)
    mid(540,1141,'Quote   ·   每个 Stream 各开一条 gRPC 流',39,INK,650)
    arrow(540,1178,540,1230)
    box(246,1231,588,86,INK)
    mid(540,1287,'市场数据源',40,WHITE,650)
    label(54,1383,'入口或 Stream 中断，设备重连、重订。',39,BLUE,650)
    label(54,1444,'上游流中断，Stream 重订，设备检查有效期。',38,GREEN,650)
    save('12-deployment')


if __name__ == '__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--png',action='store_true')
    png=parser.parse_args().png
    for fn in (promises,architecture,reply_route,push_route,exchange,routes,fanout,slow,clock,topology):
        fn()
