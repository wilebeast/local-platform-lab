#!/usr/bin/env python3
"""Reproduce the five architecture views with the Python standard library."""
from html import escape
from pathlib import Path


ROOT = Path(__file__).resolve().parent
INK, MUTED, LINE = '#172c40', '#40576b', '#617589'
PALETTES = {
    'blue': ('#eaf2fe', '#275f9c'),
    'green': ('#e5f4ed', '#176858'),
    'gold': ('#fff3dc', '#8a5817'),
    'red': ('#faebe8', '#9d4639'),
    'grey': ('#f0f3f7', '#43566c'),
}


class Diagram:
    def __init__(self, number, title, subtitle, height):
        self.height = height
        self.parts = [
            f'<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="{height}" viewBox="0 0 1200 {height}" role="img">',
            f'<title>{escape(title)}</title><desc>{escape(subtitle)}</desc>',
            f'<defs><marker id="arrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto"><path d="M0 0L10 5L0 10Z" fill="{LINE}"/></marker></defs>',
            '<style>text{font-family:"PingFang SC","Noto Sans CJK SC","Microsoft YaHei",sans-serif}</style>',
        ]
        self.rect(0, 0, 1200, height, '#f8fafc', radius=0)
        self.rect(44, 32, 52, 38, '#176858', radius=9)
        self.text(70, 59, number, 20, '#fff', bold=True, middle=True)
        self.text(111, 59, '金融数据平台  /  提现试点', 21, MUTED)
        self.text(44, 114, title, 39, INK, bold=True)
        self.text(44, 153, subtitle, 22, MUTED)

    def rect(self, x, y, w, h, fill, stroke='none', radius=15):
        self.parts.append(
            f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{radius}" fill="{fill}" stroke="{stroke}" stroke-width="2"/>'
        )

    def text(self, x, y, value, size=21, color=INK, bold=False, middle=False):
        anchor = 'middle' if middle else 'start'
        weight = '650' if bold else '400'
        self.parts.append(
            f'<text x="{x}" y="{y}" text-anchor="{anchor}" font-size="{size}" fill="{color}" font-weight="{weight}">{escape(value)}</text>'
        )

    def box(self, x, y, w, h, title, lines, color='blue'):
        fill, accent = PALETTES[color]
        self.rect(x, y, w, h, fill, accent)
        self.text(x + 18, y + 36, title, 25, accent, bold=True)
        for i, line in enumerate(lines):
            self.text(x + 18, y + 70 + i * 28, line, 20)

    def link(self, coordinates, dashed=False, arrow=True):
        points = ' '.join(f'{x},{y}' for x, y in coordinates)
        dash = ' stroke-dasharray="8 7"' if dashed else ''
        end = ' marker-end="url(#arrow)"' if arrow else ''
        self.parts.append(
            f'<polyline points="{points}" fill="none" stroke="{LINE}" stroke-width="2.6" stroke-linejoin="round"{dash}{end}/>'
        )

    def note(self, y, message, color='grey'):
        fill, accent = PALETTES[color]
        self.rect(44, y, 1112, 46, fill, radius=10)
        self.text(61, y + 30, message, 20, accent, bold=True)

    def save(self, slug):
        (ROOT / f'{slug}.svg').write_text('\n'.join([*self.parts, '</svg>']) + '\n', encoding='utf-8')


def business():
    d = Diagram('01', '业务架构｜一笔提现服务三类使用者', '试点目标 · 谁提供事实，谁对业务结果负责', 710)
    d.box(44, 191, 346, 122, '提现运营', ['确认申请与外部执行结果', '拥有提现单状态'], 'blue')
    d.box(427, 191, 346, 122, '资金与财务', ['确认账户动账与差异处理', '拥有账务及核对结论'], 'green')
    d.box(810, 191, 346, 122, '外部托管方', ['执行并出具独立交易记录', '拥有渠道执行事实'], 'gold')
    for x in (217, 600, 983):
        d.link([(x, 313), (x, 355)])
    d.box(44, 355, 1112, 100, '共享能力｜查询提现、核对来源、说明资金差异', ['以同一笔交易为线索，保留三份可核验的业务证据'], 'grey')
    for x in (217, 600, 983):
        d.link([(x, 455), (x, 500)])
    d.box(44, 500, 346, 115, '资金运营与财务', ['查看逐笔证据与日切差异'], 'green')
    d.box(427, 500, 346, 115, '经营运营', ['查看实付笔数、金额及明细'], 'blue')
    d.box(810, 500, 346, 115, '风控', ['按本次业务请求评估历史活动'], 'blue')
    d.note(640, '责任边界：提现、过账及风险决定仍各由其业务系统裁决。')
    d.save('01-business')


def data():
    d = Diagram('02', '数据架构｜同一笔资金的三份证据', '逻辑目标 · 自上而下表示证据的加工与消费', 846)
    columns = (44, 427, 810)
    for x, title, lines, color in zip(columns, (
        '提现服务｜订单', '资金系统｜动账', '渠道｜独立清单',
    ), (
        ['source_scope + withdrawal_id', '预期实付、确认时间'],
        ['ledger_scope + movement_id', '实际扣账、预占与冲正'],
        ['provider_scope + tx_key', '实付、费用、渠道完成时间'],
    ), ('blue', 'green', 'gold')):
        d.box(x, 190, 346, 121, title, lines, color)
        d.link([(x + 173, 311), (x + 173, 355)])
    d.box(44, 355, 1112, 99, 'ODS｜原始证据、来源位点、校验与覆盖清单', ['三侧独立冻结输入。每条引用可追溯到对象版本与来源位置。'], 'grey')
    for x, title in zip(columns, ('DWD 提现历史', 'DWD 动账历史', 'DWD 托管执行历史')):
        d.link([(x + 173, 454), (x + 173, 495)])
        d.box(x, 495, 346, 100, title, ['保留稳定身份与来源修订'], 'green')
    d.link([(217, 595), (217, 623), (983, 623)], arrow=False)
    for x in (600, 983):
        d.link([(x, 595), (x, 623)], arrow=False)
    for x in (217, 600, 983):
        d.link([(x, 623), (x, 663)])
    d.box(44, 663, 346, 105, '对账证据', ['R01 订单↔渠道 / R02 订单↔账务'], 'gold')
    d.box(427, 663, 346, 105, 'DWS 运营指标', ['订单实付 × 日期 × 资产 × 版本'])
    d.box(810, 663, 346, 105, '特征 History / Current', ['已确认订单 × 账户 × 资产 × 窗口'])
    d.note(789, '各使用者按自己的事实口径取数。订单、扣账与渠道实付分别计量。')
    d.save('02-data')


def application():
    d = Diagram('03', '应用架构｜接入、核对和决策如何协作', '逻辑目标 · 实线为数据交付，虚线为业务评估触发', 765)
    d.box(44, 192, 346, 122, '源业务系统', ['提现服务 + 账务系统', '发已提交的事实投影'])
    d.box(810, 192, 346, 122, '外部托管方', ['按账期提供独立文件／列表', '采集凭据仅有读取权限'], 'gold')
    d.link([(217, 314), (217, 362), (427, 362)])
    d.link([(983, 314), (983, 362), (773, 362)])
    d.box(427, 327, 346, 122, '数据服务', ['采集、规范化、验证、发布', '提供可追溯的数据入口'], 'green')
    d.link([(600, 449), (600, 488), (217, 488), (217, 530)])
    d.link([(600, 488), (600, 530)])
    d.link([(600, 488), (983, 488), (983, 530)])
    d.link([(44, 269), (24, 269), (24, 688), (1022, 688), (1022, 659)], dashed=True)
    d.box(44, 530, 346, 129, '对账应用', ['比较两侧冻结证据', '持有对账 Run 和差异工单'], 'gold')
    d.box(427, 530, 346, 129, '运营查询', ['使用指定版本的指标', '从汇总追溯到明细'])
    d.box(810, 530, 346, 129, '风控引擎', ['Feature Factor 查询特征', '策略持有 Decision 与证据'])
    d.note(708, '业务请求触发风控评估。特征发布只更新可读数据。')
    d.save('03-application')


def technology():
    d = Diagram('04', '技术架构｜数据怎样安全地进入可查询状态', '首期部署目标 · 实线为数据写入或查询，虚线为后续增量计算', 788)
    d.box(44, 194, 346, 120, '源数据库 / 渠道', ['受控快照 + 增量 / 只读采集', '保留各自的截止位置'], 'gold')
    d.box(427, 194, 346, 120, 'Kafka / Go Collector', ['内部事件流与外部原始证据', '传输失败可重投'], 'blue')
    d.box(810, 194, 346, 120, '对象存储', ['原文、版本和内容指纹', '按清单冻结重放输入'], 'green')
    d.link([(390, 254), (427, 254)])
    d.link([(773, 254), (810, 254)])
    d.link([(983, 314), (983, 348), (600, 348), (600, 398)])
    d.box(44, 398, 346, 122, 'ClickHouse', ['DWD、批计算和历史结果', '读已发布范围'], 'green')
    d.box(427, 398, 346, 122, 'Go Worker', ['从固定输入装载和校验', '仅合格 Run 可发起发布'], 'blue')
    d.box(810, 398, 346, 122, 'PostgreSQL', ['Run、输入指纹和发布代数', '提交时切换可见指针'], 'green')
    d.link([(427, 458), (390, 458)])
    d.link([(773, 458), (810, 458)])
    d.box(44, 581, 346, 111, 'Flink Shadow · S4', ['有时延需求再引入'], 'grey')
    d.link([(600, 520), (600, 552), (217, 552), (217, 581)], dashed=True)
    d.box(427, 581, 729, 111, 'Go 查询入口', ['按 PG 发布指针读取历史结果或已发布的小结果'], 'blue')
    d.link([(983, 520), (983, 581)])
    d.link([(158, 520), (158, 543), (455, 543), (455, 581)])
    d.note(726, 'Kafka 位点、文件覆盖、结果发布各有提交边界。基础设施故障进入重试或停止发布。')
    d.save('04-technology')


def recovery():
    d = Diagram('05', '关键时序｜写完结果，发布之前宕机', 'S1 正确性切片 · 时间从上到下，发布点决定读者可见什么', 776)
    xs = (160, 440, 720, 1000)
    for x, name in zip(xs, ('Worker A', '结果存储', 'PG 发布指针', 'Worker B / 查询方')):
        d.rect(x - 108, 200, 216, 62, '#eaf2fe')
        d.text(x, 239, name, 23, INK, bold=True, middle=True)
        d.link([(x, 263), (x, 670)], dashed=True, arrow=False)
    for left, right, y, label in (
        (0, 1, 318, '写入 Run B 的结果'),
        (3, 2, 403, '查询仍返回 Run A'),
        (3, 1, 475, '按指纹核验并接管'),
        (3, 2, 548, '校验通过，以新令牌提交'),
        (0, 2, 620, '旧进程恢复，旧令牌拒绝'),
    ):
        a, b = xs[left], xs[right]
        d.text((a + b) // 2, y - 13, label, 19, MUTED, middle=True)
        d.link([(a, y), (b, y)])
    d.text(160, 368, '发布前退出', 18, '#9d4639', bold=True, middle=True)
    d.note(705, '暂存结果可重读或重建。发布成功后，读者才切换到 Run B。', 'green')
    d.save('05-recovery')


if __name__ == '__main__':
    for draw in (business, data, application, technology, recovery):
        draw()
