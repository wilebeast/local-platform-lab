#!/usr/bin/env python3
"""Ten original explanatory figures and a cover, generated offline."""

import sys
sys.dont_write_bytecode=True
from figure_common import Figure, INK, MUTED, TEAL, BLUE, ORANGE, RED, PALE, SKY, WARM, ROSE


def cover():
    f=Figure(None,'支付系统里的高精尖技术，到底高在哪里？','十类能力：正确性、吞吐、信任与恢复',680,1600)
    f.rect(0,0,1600,680,INK,radius=0)
    f.rect(75,60,590,58,TEAL)
    f.text(100,101,'支付架构 · 高阶技术 · 用例推理',29,'#FFFFFF',700)
    f.text(75,255,'支付系统里的',80,'#FFFFFF',700)
    f.text(75,360,'高精尖技术',89,'#CFE7E2',700)
    f.lines(80,470,['到底在解决哪些硬问题？','10 类能力 · 10 张图 · 5 组原理演算'],32,'#CFE7E2',67)
    for y,title,body,color in [
        (135,'正确','并发与故障下，规则仍然成立',BLUE),
        (290,'快速','高争用与跨地域，代价可解释',TEAL),
        (445,'可信','身份、资金与证据，能够追溯',ORANGE),
    ]:
        f.rect(1000,y,525,130,'#FFFFFF')
        f.text(1030,y+48,title,34,color,700)
        f.text(1030,y+95,body,27)
    f.save('00-cover')


def modeling():
    f=Figure(1,'先定义不能发生的事，再探索交错','形式化模型帮助找设计反例；结论受模型与假设约束',1450)
    f.box(60,270,1080,180,'资金不变量',['已消耗 + 未决占用 <= 可分配额度'],PALE,body_size=32)
    cards=[('甲读取',['读到 100','判断足够']),('乙读取',['也读到 100','也判断足够']),('甲写入',['占用 80','剩余 20']),('乙写入',['再占用 80','累计 160'])]
    for i,(title,body) in enumerate(cards):
        x=60+i*280
        f.box(x,555,240,220,title,body,ROSE if i==3 else SKY,RED if i==3 else BLUE,title_size=27,body_size=23)
        if i<3:
            f.arrow(f'{x+240},665 {x+280},665')
    f.box(60,875,1080,250,'从模型到实现，需要继续验证',['这个小模型：6 种读取/写入交错，4 种会超额。','原子检查与占用：两种执行顺序均守住额度。','这里是有限演算，没有运行 TLA+ 或验证业务服务。'],WARM,ORANGE,body_size=28)
    f.note(['精确描述动作、并发粒度与故障假设，再检查安全和进展。','模型检查、真实代码测试与部署演练，各有验证范围。'])
    f.save('01-model-checking')


def execution():
    f=Figure(2,'可以重复交接，不能盲目重复付款','稳定业务身份、持久化进度与外部契约共同构成恢复协议',1470)
    f.box(60,270,1080,190,'本地提交：先保存工作与原身份',['操作 ID、金额、参数、执行意图共同落库'],PALE)
    f.arrow('310,460 310,560')
    f.box(60,560,500,220,'Worker',['按原身份发送或查单','恢复后仍找到同一操作'],SKY,BLUE,body_size=27)
    f.box(640,560,500,220,'外部渠道',['执行结果可能已经产生','响应可能丢失或延迟'],WARM,ORANGE,body_size=27)
    f.arrow('560,640 640,640')
    f.parts.append(f'<path d="M 640 725 L 617 725" stroke="{RED}" stroke-width="3" stroke-dasharray="6 5"/>')
    f.text(600,737,'×',32,RED,anchor='middle')
    f.box(60,890,1080,235,'结果未知时，围绕原操作恢复',['查单、回调与对账；遵守渠道幂等身份和有效期','取得可靠证据后，幂等确认本地资金动作','Outbox 不会把外部银行纳入本地事务。'],PALE,body_size=28)
    f.note(['Exactly Once 必须说明保证对象、参与方和有效范围。','消息重放、状态只受影响一次与银行付款一次，不可混同。'])
    f.save('02-durable-execution')


def ledger():
    f=Figure(3,'先约定命令顺序，再高效执行','复制状态机与业务单据状态机，职责和故障范围不同',1510)
    layers=[
        (270,'明确的账务命令',['账户、币种、金额、不变量与稳定身份'],SKY,BLUE),
        (520,'可靠记录并复制命令顺序',['命令先满足规定的持久化与复制条件'],PALE,TEAL),
        (770,'批量、确定性地检查与应用',['同版本、同输入，得到约定的一致结果'],SKY,BLUE),
    ]
    for y,title,body,fill,color in layers:
        f.box(60,y,1080,175,title,body,fill,color,body_size=28)
        if y<770:
            f.arrow(f'600,{y+175} 600,{y+250}')
    f.box(60,1040,1080,180,'执行之外：预取、缓存布局、流水线与异步 I/O',['顺序约束不要求所有 I/O 也逐项串行等待。'],WARM,ORANGE,body_size=28)
    f.note(['批量吞吐、单请求延迟、P99 与恢复时间要一起测。','数据库共识不能修正错误会计规则，也不控制银行副作用。'])
    f.save('03-deterministic-ledger')


def rights():
    f=Figure(4,'拆开消费权，不要复制同一份余额','收入分桶与可支出额度分配，是两类不同问题',1530)
    f.box(60,270,1080,180,'可分配总额度：100',['把使用许可分给不同执行者，总额不能凭空增加。'],PALE,body_size=28)
    f.arrow('600,450 600,495 320,495 320,550')
    f.arrow('600,495 880,495 880,550')
    f.box(60,550,520,300,'A：权利 60',['已消费 50','本地剩余 10','不能继续消费超过这 10。'],SKY,BLUE,body_size=27)
    f.box(620,550,520,300,'B：权利 40',['已消费 30','本地剩余 10','想再用 20，需要转入权利。'],WARM,ORANGE,body_size=27)
    f.box(60,950,1080,250,'权利转移与恢复，也是资金协议',['转移不能让 A、B 同时获得同一份许可。','重复转入、未决消费、旧节点恢复都要受控。','总已消费 80 + 剩余权利 20 = 初始额度 100。'],PALE,body_size=28)
    f.note(['局部独立执行依赖先前获得的有限权利。','代价是额度碎片、协调再平衡与更复杂的崩溃恢复。'])
    f.save('04-escrow-rights')


def consensus():
    f=Figure(5,'切换地域，还要切清执行权与操作身份','示意共识与旧执行者隔离，不代表某个产品的部署配置',1520)
    for x,title,body in [(60,'A：领导者',['提出写入','等待必要确认']),(440,'B：投票副本',['记录并投票','参与写入确认']),(820,'C：投票副本',['记录并投票','参与写入确认'])]:
        f.box(x,270,320,235,title,body,SKY,BLUE,title_size=27,body_size=26)
    f.box(60,600,1080,230,'示意：3 个投票者，写入需要 2 个同意',['网络隔离时，不能让双方继续独立批准同一份钱。','副本与法定人数的位置，会影响写入时延与可用性。'],PALE,body_size=28)
    f.box(60,930,1080,250,'旧执行者恢复之后，谁拒绝它？',['任期 / fencing token 需要接受端真实校验。','外部渠道不支持时，本地 token 不会自动阻止付款。','恢复地域继续使用原操作身份，并查清未知结果。'],WARM,ORANGE,body_size=28)
    f.note(['RPO、RTO 必须注明覆盖哪些数据、操作和完成点。','恢复流量，不等于已恢复所有外部资金事实。'])
    f.save('05-consensus-fencing')


def routing():
    f=Figure(6,'先限定允许动作，再优化支付结果','成功率、成本、风险与体验共同决定目标',1500)
    f.box(60,270,1080,190,'安全候选集',['币种、地区、业务资格、渠道额度、原付款结果等约束'],PALE,body_size=28)
    f.arrow('600,460 600,500 320,500 320,540')
    f.arrow('600,500 880,500 880,540')
    f.box(60,540,520,300,'路由 A：教学假设',['成功率 98%','服务收入 19600','渠道成本 1000，损失 5000','示例净贡献：13600'],SKY,BLUE,body_size=26)
    f.box(620,540,520,300,'路由 B：教学假设',['成功率 96%','服务收入 19200','渠道成本 1500，损失 1000','示例净贡献：16700'],WARM,ORANGE,body_size=26)
    f.box(60,940,1080,230,'验证策略，而不只比较历史均值',['相同口径与可比流量；控制选择偏差，等待滞后标签','离线评估、灰度与业务损失核算共同验证','原渠道结果未知时，不能为了优化再扣一次。'],PALE,body_size=28)
    f.note(['数字用于原理演算，不是渠道表现或模型实测收益。','更好的预测，仍必须在安全执行协议内作出选择。'])
    f.save('06-constrained-routing')


def features():
    f=Figure(7,'事件在过去，不代表当时已经知道','决策发生在 12:10；历史取值要明确可见性口径',1530)
    f.box(60,270,1080,225,'快照 A：12:10 时已经可获得',['业务 as_of：12:00，可获得时间：12:01','示例值：0.20，可以用于当时的取值。'],PALE,body_size=29)
    f.box(60,580,1080,225,'快照 B：12:10 时尚不可获得',['业务 as_of：12:03，可获得时间：12:11','示例值：0.95，不能假装当时已经使用。'],WARM,ORANGE,body_size=29)
    f.box(60,900,1080,285,'从生产计算到规则消费',['事实 → 流 / 批计算 → 特征平台 → Feature Factor','业务请求 → 因子 → 规则 / 策略 → Decision + Actions','Event Time、Watermark、迟到和补算各有契约。','历史最终事实与当时可见事实，要分开定义。'],SKY,BLUE,body_size=27)
    f.note(['Point-in-time 不能只看事件发生时间。','版本、可获得时间、窗口与来源证据共同支持可解释回放。'])
    f.save('07-temporal-features')


def security():
    f=Figure(8,'凭据安全，不等于付款请求必然合法','密码操作、持卡人认证与业务授权是不同职责',1490)
    entries=[
        (60,270,'HSM / 支付密码服务',['保护密钥与执行密码操作','用途、权限、轮换与审计'],SKY,BLUE),
        (620,270,'Payment Tokenisation',['用受约束凭据替代敏感数据','明确商户、设备等使用范围'],PALE,TEAL),
        (60,660,'EMV 3DS',['用于无卡交易消费者认证','通过后仍需支付授权与清算'],WARM,ORANGE),
        (620,660,'业务付款批准',['金额、收款人、额度与权限','不能由“签名合法”替代'],SKY,BLUE),
    ]
    for x,y,title,body,fill,color in entries:
        f.box(x,y,520,290,title,body,fill,color,title_size=28,body_size=26)
    f.box(60,1040,1080,180,'链上扩展：门限签名与最终性',['分布信任还要定义串谋门槛、恢复和链重组处理。'],PALE,body_size=28)
    f.note(['密钥没有泄露，也可能被有权限的错误请求调用。','工具保护密码边界，业务仍需保护谁能批准什么资金操作。'])
    f.save('08-payment-security')


def reconciliation():
    f=Figure(9,'多份独立证据，按各自粒度核对','不能只让内部同源记录互相证明自己正确',1520)
    rows=[
        (270,'业务 Payment / Refund','平台 ChannelOperation'),
        (490,'平台渠道操作','渠道独立交易事实'),
    ]
    for y,left,right in rows:
        f.box(60,y,500,150,left,[],SKY,BLUE,title_size=28)
        f.box(640,y,500,150,right,[],PALE,TEAL,title_size=28)
        f.arrow(f'560,{y+75} 640,{y+75}')
    for x,title in [(60,'渠道回款单'),(440,'银行资金流水'),(820,'资金凭证与分录')]:
        f.box(x,710,320,150,title,[],PALE,TEAL,title_size=26)
    f.arrow('380,785 440,785')
    f.arrow('760,785 820,785')
    f.box(60,950,1080,250,'差异与修复，保留独立身份和依据',['原始证据 → 标准事实 → 匹配版本 → 差异 → 修复命令','流式初核与离线终核，分别说明完整性和异步窗口','哈希 / Merkle 可辅助核验，但不能证明业务事实真实。'],WARM,ORANGE,body_size=27)
    f.note(['箭头代表核对关系，不代表所有对象一一对应。','对账发现问题，不能替代主链路的资金许可与防重约束。'])
    f.save('09-reconciliation-evidence')


def reliability():
    f=Figure(10,'服务还活着，资金是否已经说不清？','业务 SLO 与可复现故障验证，将技术表现连接完成点',1530)
    f.box(60,270,520,290,'技术表现',['成功率、排队与 P99','队列、数据库、CPU / I/O','限流、背压、隔离与重试预算'],SKY,BLUE,body_size=27)
    f.box(620,270,520,290,'业务完成',['未决数量、金额与账龄','待入账与对账差异','已有操作的恢复与查证能力'],PALE,body_size=27)
    f.box(60,660,1080,225,'定义指标：数字代表什么？',['受理成功与付款完成，使用不同完成点。','未决金额是调查口径，不直接等于已发生损失。'],WARM,ORANGE,body_size=29)
    f.box(60,980,1080,240,'故障验证：注入、断言、记录、重放',['控制时钟、网络、存储与调度，保存失败轨迹','持续检查资金不变量，也验证故障后的推进与恢复','模拟验证、真实压测与部署演练，互相补充。'],SKY,BLUE,body_size=28)
    f.note(['一个高级组件的名称，不等于一份完整的系统保证。','把保证范围、代价与验证证据说清，才有选型依据。'])
    f.save('10-business-reliability')


if __name__=='__main__':
    for generate in [cover,modeling,execution,ledger,rights,consensus,routing,features,security,reconciliation,reliability]:
        generate()
