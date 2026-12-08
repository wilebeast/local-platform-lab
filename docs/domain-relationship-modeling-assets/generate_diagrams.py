#!/usr/bin/env python3
"""Generate a cover and fourteen original domain relationship diagrams."""

import sys

sys.dont_write_bytecode = True

from figure_common import Figure, ROOT, INK, MUTED, TEAL, BLUE, ORANGE, RED, PALE, SKY, WARM, ROSE


def cover():
    f=Figure(None,"领域模型里的关系","含义、基数、时间、规则与实现",680,1600)
    f.rect(0,0,1600,680,INK,radius=0)
    f.rect(85,65,400,56,TEAL,radius=14)
    f.text(110,104,"业务用例 · 关系基数 · 业务规则",25,"#FFFFFF",weight=600)
    f.text(85,265,"领域模型",94,"#FFFFFF",weight=700)
    f.text(88,365,"别只画 1:N",70,"#D5E9E5",weight=700)
    f.lines(90,465,["从账户、支付、卡到出入金","把关系背后的业务规则讲透"],34,"#D5E9E5",gap=58)
    for y,label,body,color in [(135,"含义","连起来，究竟意味着什么？",BLUE),(300,"数量与时间","最少几个？最多几个？何时有效？",TEAL),(465,"运行规则","允许怎样操作？如何保证正确？",ORANGE)]:
        f.rect(1000,y,505,137,"#FFFFFF",radius=22)
        f.text(1032,y+52,label,35,color,weight=700)
        f.text(1032,y+101,body,28,INK)
    f.text(90,615,"14 张图 · 15 组 PostgreSQL 实验",30,"#D5E9E5")
    (ROOT/'00-cover.svg').write_text('\n'.join(f.parts+['</svg>'])+'\n')


def payment():
    f=Figure(3,"多次支付，并不必然是多对多","先区分：支付记录的归属，以及订单选择哪笔有效支付",1390)
    f.box(310,255,580,170,"PaymentOrder O1",["收款请求：100 元","允许产生多条实际支付记录"],PALE,TEAL)
    f.arrow("600,425 600,480 315,480 315,550")
    f.arrow("600,480 885,480 885,550")
    f.box(60,550,510,210,"Payment P1",["一次实际支付尝试","仅归属于 O1","结果与恢复由该次记录承载"],SKY,BLUE,body_size=28)
    f.box(630,550,510,210,"Payment P2",["另一次实际支付尝试","也仅归属于 O1","保留各自独立的渠道事实"],SKY,BLUE,body_size=28)
    f.box(60,875,1080,215,"归属关系：Order 1 → 0..N Payment",["看一条 Payment：它仍然只属于一张 Order。","一边有很多，不等于两边都允许多个。"],accent=BLUE)
    f.note(["选择关系另算：O1 的有效支付最多一笔，用于一次履约。","重复收款的事实要保留，不能为凑状态把它改成失败。"],y=1185)
    f.save('03-payment-cardinality')


def questions():
    f=Figure(4,"判断基数，先补齐四个限定","写出一句完整业务规则，再把它压缩成关系图",1410)
    cards=[
      (60,270,"① 动词",["属于？分配给？由它执行？","不同动词可以有不同基数。"],TEAL,PALE),
      (620,270,"② 两个方向",["一个 A 能对应几个 B？","一个 B 又能对应几个 A？"],BLUE,SKY),
      (60,650,"③ 最少与最多",["允许尚未关联吗？","最多一个，还是允许多个？"],BLUE,SKY),
      (620,650,"④ 时间范围",["当前只能有一个，","历史是否可以保留多个？"],TEAL,PALE),
    ]
    for x,y,title,lines,color,fill in cards:
        f.box(x,y,520,300,title,lines,fill,color,body_size=29)
    f.box(60,1060,1080,145,"基数限制关联数量，不替代参与资格与完成条件",["最多一个，不等于必须已经存在；当前与历史要分别定义。"],title_size=29,body_size=28)
    f.note(["先定事实身份与关系含义；重复请求、脏数据不是业务用例。","从一个方向看到“多”，只能说明问题的一半。"],y=1240)
    f.save('04-cardinality-questions')


def matrix(f,y,headers,rows,totals):
    xs=[60,360,620,880]
    widths=[300,260,260,260]
    for i,(x,w,label) in enumerate(zip(xs,widths,headers)):
        f.rect(x,y,w-7,115,INK,radius=13)
        f.lines(x+20,y+46,label,27,"#FFFFFF",gap=39,weight=600)
    for row_index,row in enumerate(rows):
        ry=y+130+row_index*150
        f.rect(60,ry,293,135,SKY,radius=14)
        f.lines(80,ry+48,row[0],28,BLUE,gap=42,weight=600)
        for j,value in enumerate(row[1:],1):
            fill=PALE if value!='0' else '#FFFFFF'
            f.rect(xs[j],ry,253,135,fill,radius=14)
            f.text(xs[j]+126,ry+83,value,44,TEAL if value!='0' else MUTED,weight=700,anchor='middle')
    ry=y+130+len(rows)*150
    for i,value in enumerate(totals):
        f.rect(xs[i],ry,widths[i]-7,110,WARM,radius=14)
        f.text(xs[i]+widths[i]/2-4,ry+69,value,31,ORANGE,weight=700,anchor='middle')


def payin():
    f=Figure(5,"每个非零格子，都要解释分了多少","同一归属、同币种；表中金额单位：元",1420)
    matrix(f,270,[["已确认来款"],["应收 A","10000 元"],["应收 B","15000 元"],["本笔合计"]],[
      (["R1","18000 元"],"10000","8000","18000"),
      (["R2","7000 元"],"0","7000","7000")
    ],["应收累计","10000","15000","25000"])
    f.box(60,955,520,190,"从 R1 看去向",["一笔来款分给两张应收单","来源侧允许拆分"],PALE,TEAL,body_size=27)
    f.box(620,955,520,190,"从 B 看来源",["一张应收由两笔来款结清","目标侧允许分次收齐"],SKY,BLUE,body_size=27)
    f.note(["行净额合计不能超过来款，列净额合计不能超过应收。","未分配来款、未收齐应收，都是需要保留的正常状态。"],y=1220)
    f.save('05-payin-allocation-matrix')


def entity():
    f=Figure(7,"关系带上数量与历史，就有了业务身份","结构上的连接，要进一步成为可校验、可追溯的记录",1450)
    f.box(60,255,1080,165,"只存两个 ID：R1 ↔ B",["能回答关联了谁，不能回答分了多少、怎样纠正。"],SKY,BLUE)
    f.arrow('600,420 600,525')
    f.rect(60,525,1080,570,'#FFFFFF',TEAL)
    f.text(90,581,"ReceiptAllocation AL2 · 来款分配记录",35,TEAL,weight=700)
    for y,title,body in [
      (650,"身份","allocation_id；同一次命令的稳定 request_key"),
      (745,"端点","receipt_id = R1；receivable_id = B"),
      (840,"数量","amount = 8000 元；currency = CNY；资金归属"),
      (935,"依据","操作者、时间、批准与分配说明"),
      (1030,"历史","关联撤销记录；原金额与当前净额分别保留")]:
        f.text(90,y,title,30,TEAL,weight=700)
        f.text(205,y,body,28)
    f.note(["接口应表达分配、查询与纠正，而不只是抽象的 Bind。","有业务身份，不等于必须独立拆成一个微服务。"],y=1235)
    f.save('07-relation-becomes-entity')


def schema():
    f=Figure(8,"四种约束，各自保护不同的问题","表里能存多条，只是第一步；合法金额还需要事务裁决",1480)
    f.box(60,255,520,250,"payin_receipt",["id、owner_id、currency","confirmed_minor","allocated_minor 净额投影"],SKY,BLUE,body_size=28)
    f.box(620,255,520,250,"receivable",["id、owner_id、currency","due_minor","allocated_minor 净额投影"],SKY,BLUE,body_size=28)
    f.arrow('320,505 320,565 480,565 480,630')
    f.arrow('880,505 880,565 720,565 720,630')
    f.text(343,544,'1',28,MUTED)
    f.text(902,544,'1',28,MUTED)
    f.text(366,612,'0..N',28,MUTED)
    f.text(757,612,'0..N',28,MUTED)
    f.box(60,630,1080,280,"receipt_allocation",["独立 ID、稳定请求键、两端 ID、归属与币种","原始 amount_minor；累计 reversed_minor","两端通过复合外键校验 ID + 归属 + 币种","原分配和撤销另留明细，可重新核对净额"],PALE,TEAL,body_size=29)
    cards=[(60,"外键","对象与范围",BLUE,SKY),(335,"唯一键","事实／请求身份",TEAL,PALE),(610,"CHECK","单行字段合法",ORANGE,WARM),(885,"事务","跨行累计额度",RED,ROSE)]
    for x,title,body,color,fill in cards:
        f.box(x,1030,255,160,title,[body],fill,color,title_size=29,body_size=25)
    f.note(["普通 CHECK 不会自动保证“其他所有行的金额之和”。","一笔写入要同时维护分配明细与两端净额投影。"],y=1285)
    f.save('08-schema-and-invariants')


def concurrency():
    f=Figure(10,"两个请求各分 80，100 元不能变成 160","共享的是同一笔来款额度，不能只检查各自的关联行",1470)
    f.box(60,255,520,225,"错误路径：请求甲",["先查剩余 100 元","判断足够，插入分配 80 元","自己的 ID、外键与金额都合法"],ROSE,RED,body_size=27)
    f.box(620,255,520,225,"错误路径：请求乙",["也查到剩余 100 元","也插入另一条分配 80 元","两条合计却用了 160 元"],ROSE,RED,body_size=27)
    f.arrow('600,520 600,620')
    f.box(60,620,1080,400,"本例正确路径：同一个本地事务",["按统一顺序锁来款与应收父行","核对稳定请求键与原请求内容","写入分配，条件更新来源额度与目标额度","任何一步失败，全部回滚","最终：一笔成功分出 80，另一笔等待后被拒绝"],PALE,TEAL,body_size=29)
    f.box(60,1095,1080,140,"真实双连接实验：100 元来源，最终只分出 80 元",["不同应收目标，也不能绕过同一个来源额度的保护。"],SKY,BLUE,title_size=30,body_size=28)
    f.note(["UPDATE 自己也会锁行；显式父行锁用于组织多步协作。","跨库时需要重新设计原子性，不能复制这段本地事务。"],y=1280)
    f.save('10-concurrency-and-atomicity')


def reversal():
    f=Figure(11,"撤销分配，保留原事实与纠正依据","分配的纠正，不是银行退款，也不是删除原来款",1390)
    f.box(160,255,880,200,"原分配 AL2：R1 → B",["原金额 8000 元","已确认事实保留，不直接改成 5000 元"],SKY,BLUE)
    f.arrow('600,455 600,560')
    f.text(625,516,"追加纠正记录",28,MUTED)
    f.box(160,560,880,200,"撤销 RV1：引用 AL2",["撤销 3000 元；独立请求键、操作者与时间","累计撤销不能超过 AL2 原金额"],WARM,ORANGE,body_size=28)
    f.arrow('600,760 600,875')
    f.box(160,875,880,200,"当前净额：8000 - 3000 = 5000 元",["来源剩余额度与目标未收齐金额相应恢复","可以从原分配与撤销明细重新核对"],PALE,TEAL,title_size=31,body_size=28)
    f.note(["这里只调整内部匹配关系，没有对外退回现金。","实际退款、退票与资金可用性，仍需各自的业务契约。"],y=1185)
    f.save('11-history-and-reversal')


def payout():
    f=Figure(12,"拆分与合并，需要金额执行映射","前提：同一归属、同币种、同一已验证目的地，产品允许合并",1600)
    matrix(f,270,[["已批准申请"],["指令 T1","100 元"],["指令 T2","47 元"],["计划合计"]],[
      (["W1","98 元"],"98","0","98"),
      (["W2","49 元"],"2","47","49")
    ],["指令计划","100","47","147"])
    f.box(60,960,520,200,"T1 按契约确认完成",["履行 W1：98 元","履行 W2：2 元"],PALE,TEAL)
    f.box(620,960,520,200,"T2 结果 UNKNOWN",["W2 剩余 47 元保留占用","查原单，不盲目重付"],ROSE,RED,body_size=28)
    f.note(["分配到执行计划，不等于已经付款成功。","来源许可、渠道结果与账务完成，需要分别表达。"],y=1300)
    f.save('12-payout-split-and-merge')


def posting():
    f=Figure(9,"Posting 不只是两个外键","一行代表一次分录；同一凭证、同一账户可以出现多条",1440)
    f.box(230,255,740,145,"Journal J1",["本例保留两条具有不同来源的收入分录"],PALE,TEAL,body_size=28)
    f.arrow('600,400 600,475')
    for y,title,lines,color,fill in [
      (475,"序号 1 · 现金资产",["debit 100 元；账户 cash"],BLUE,SKY),
      (675,"序号 2 · 平台收入",["credit 30 元；账户 income；来源甲"],TEAL,PALE),
      (875,"序号 3 · 同一平台收入账户",["credit 70 元；账户 income；来源乙"],TEAL,PALE)]:
        f.box(110,y,980,150,title,lines,fill,color,body_size=29)
    f.box(60,1090,1080,145,"借贷平衡：100 = 30 + 70",["本例分录身份用 (journal_id, sequence_no)，不限制每账户只一行。"],WARM,ORANGE,body_size=27)
    f.note(["UNIQUE(journal_id, account_id) 会禁止本例两条收入分录。","是否合并同账户分录，是额外的行粒度规则，不是普遍定律。"],y=1260)
    f.save('09-postings-and-identity')


def fanout():
    f=Figure(13,"JOIN 以后，一行代表的东西变了","一笔来款展开成多条分配，不能继续随意累加来款金额",1470)
    f.box(60,250,1080,145,"原来款：R1 18000 元 + R2 7000 元 = 25000 元",["原始粒度：一笔来款一行"],PALE,TEAL,title_size=31,body_size=28)
    f.arrow('600,395 600,485')
    f.text(625,451,"JOIN 分配明细",28,MUTED)
    y=485
    for idx,(receipt,target,original,allocation) in enumerate([('R1','A','18000','10000'),('R1','B','18000','8000'),('R2','B','7000','7000')]):
        ry=y+idx*105
        f.rect(60,ry,1080,90,ROSE if receipt=='R1' else SKY,radius=14)
        f.text(90,ry+57,f"{receipt} → {target}",31,INK,weight=600)
        f.text(360,ry+57,f"来款 {original}",30,RED if receipt=='R1' else BLUE)
        f.text(790,ry+57,f"分配 {allocation}",30,TEAL)
    f.box(60,865,1080,165,"错误 SUM：18000 + 18000 + 7000 = 43000 元",["R1 被复制到两条结果行；不是又收到了一笔钱。"],ROSE,RED,title_size=30,body_size=28)
    f.box(60,1090,1080,170,"先选统计粒度，再写 SQL",["统计来款：在来款表求和，或用 EXISTS 筛选。","统计已分配：汇总分配净额，再按需要 JOIN 父表。"],PALE,TEAL,body_size=28)
    f.note(["SUM(DISTINCT 金额) 也不对：两笔同为 100 元，会漏算一笔。","应该按记录身份保留一行，不是按数值去重。"],y=1310)
    f.save('13-query-grain-and-fanout')


def checklist():
    f=Figure(14,"从用例推模型，顺着七个问题走","先解释现实中的事实与规则，再决定表和唯一键",1550)
    values=[
      ("事实","两端分别代表什么？义务、请求、证据还是投影？"),
      ("动词","属于、分配给、由它执行，具体是哪种关系？"),
      ("基数","两个方向各有什么合法用例？当前还是历史？"),
      ("行粒度","一行是配对、累计投影，还是一次独立发生？"),
      ("关系身份","它需要金额、依据、状态与纠正记录吗？"),
      ("约束","外键、唯一键、行内检查、跨行事务分别管什么？"),
      ("恢复","重复、超时、并发与错配后，怎样安全收敛？"),
    ]
    for i,(title,body) in enumerate(values):
        y=255+i*150
        f.rect(60,y,1080,130,PALE if i%2==0 else SKY,radius=18)
        f.text(85,y+53,f"{i+1:02d}  {title}",31,TEAL if i%2==0 else BLUE,weight=700)
        f.text(85,y+99,body,28)
    f.note(["基数是关系模型的一层；含义、范围、时间和行为不能省略。","生命周期、职责与事务边界，要由业务规则继续推导。"],y=1370)
    f.save('14-modeling-decision-checklist')


def complete_contract():
    f=Figure(1,"完整的关系，不只是一组数量关系","先回答业务含义，再确定关联数量与运行约束",1440)
    entries=[
      ("对象","请求、义务、证据还是汇总？","两端必须有清楚的身份。"),
      ("含义","属于、承接、分配给、选择？","同一对对象可以有不同关系。"),
      ("范围与资格","归属、币种、权限与参与条件。","两个 ID 存在，不代表可以关联。"),
      ("数量","两端各自最少几个、最多几个？","0..1、1、0..N、1..N。"),
      ("金额与额度","本次承接多少？累计不能超过谁？","不是所有关系都需要金额。"),
      ("时间与状态","当前、历史？什么时候有效？","计划、占用和完成要分开。"),
      ("行为与历史","谁能创建、替换、解除或纠正？","哪些事实需要保留？"),
      ("一致性","并发、重放与失败怎样收敛？","数据库、事务与状态机各有职责。"),
    ]
    for i,(title,line1,line2) in enumerate(entries):
        x=60+(i%2)*560
        y=255+(i//2)*230
        color,fill=(TEAL,PALE) if i%2==0 else (BLUE,SKY)
        f.box(x,y,520,195,f"{i+1:02d} {title}",[line1,line2],fill,color,title_size=31,body_size=27)
    f.note(["基数只限制数量，不能单独推出生命周期、聚合或事务边界。","完整模型要让合法操作能发生，让错误操作被拒绝。"],y=1250)
    f.save('01-complete-relationship-contract')


def balance():
    f=Figure(2,"1:1：先保证唯一，再检查是否必须存在","限定：单币种账户、当前时点、一个已入账余额口径",1440)
    f.box(60,270,460,175,"Account A1",["账户的业务身份","初始化完成后才允许相关操作"],SKY,BLUE,title_size=31,body_size=26)
    f.box(660,270,480,175,"当前余额汇总 B1",["仅代表 A1 的约定余额口径","可由已入账分录核对"],PALE,TEAL,title_size=31,body_size=27)
    f.arrow('520,370 660,370')
    f.text(590,340,'1:1',31,MUTED,anchor='middle')
    f.box(60,560,1080,185,"初始化之前：允许没有，不允许重复",["0..1 表达最多一条；唯一键不能让缺失的汇总自动出现。","需要动账时，另行检查它已经存在且可用。"],WARM,ORANGE,body_size=28)
    f.box(60,840,1080,235,"历史快照：另一段关系，可以有多条",["账户 A1 → 周一快照、周二快照、周三快照……","“当前只一条”与“历史有多条”并不矛盾。","必须写清楚时间范围和余额口径。"],SKY,BLUE,body_size=29)
    f.note(["1:1 不强制拆两张表，也不自动证明余额正确。","结构唯一性、存在性与分录核对，是不同的规则。"],y=1235)
    f.save('02-one-to-one-balance-projection')


def current_history():
    f=Figure(6,"当前只有一个，历史却可以有多个","本例产品：同卡同币种最多一个有效资金来源；账户可供多卡使用",1580)
    f.box(60,270,500,155,"卡 C1",["当前有效绑定 B2"],SKY,BLUE)
    f.box(640,270,500,155,"卡 C2",["当前有效绑定 B3"],SKY,BLUE)
    f.arrow('310,425 310,485 470,485 470,550')
    f.arrow('890,425 890,485 730,485 730,550')
    f.box(300,550,600,165,"资金账户 A2",["当前同时供 C1、C2 使用"],PALE,TEAL)
    f.box(60,810,1080,285,"保留完整绑定历史",["B1：C1 → A1，inactive","B2：C1 → A2，active","B3：C2 → A2，active","C1 有两条历史绑定，当前只有一条有效绑定。"],accent=BLUE,body_size=29)
    f.box(60,1185,1080,150,"只对有效部分限制唯一",["UNIQUE(card_id, currency) WHERE status = 'active'"],WARM,ORANGE,title_size=31,body_size=28)
    f.note(["唯一性只保护数量；归属、币种、账户资格与改绑权限仍需检查。","历史不删除，不等于允许同时激活两个资金来源。"],y=1390)
    f.save('06-current-and-history')


if __name__=='__main__':
    for generate in [cover,complete_contract,balance,payment,questions,payin,current_history,entity,schema,concurrency,reversal,payout,posting,fanout,checklist]:
        generate()
    print('Generated 1 cover and 14 original SVG figures.')
