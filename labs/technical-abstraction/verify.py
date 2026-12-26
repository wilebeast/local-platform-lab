"""只演示 USD → CNY。单进程、内存、串行，不联网，不验证并发或真实交易。"""
from dataclasses import dataclass
from decimal import Decimal as D


@dataclass(frozen=True)
class Observation:
    observed_at: int  # 距 12:00:00 的秒数，重发时保留
    rate: D           # 每美元对应的人民币元数


def normalize(value, per_usd, observed_at):
    """输入限于相同口径的美元兑人民币市场参考价。"""
    return Observation(observed_at, D(value) / per_usd)


def fresh_within(obs, now, limit):
    return 0 <= now - obs.observed_at < limit


def display(obs, now, limit=60):
    return obs.rate if fresh_within(obs, now, limit) else None


def estimate(obs, now, usd):
    if not fresh_within(obs, now, 5):
        return None
    return usd * (obs.rate - D("0.02"))


@dataclass
class LockedQuote:
    owner: str
    usd: int
    cny: D
    issued_at: int
    expires_at: int
    used_by: str = ""  # 此凭证已被哪个请求消费

    def redeem(self, now, owner, usd, request):
        if (owner, usd) != (self.owner, self.usd) or not request:
            return "拒绝：身份、金额或请求号不符"
        if self.used_by:
            if self.used_by == request:
                return f"复用原结果 {self.cny} 元"
            return "拒绝：凭证已使用"
        if not self.issued_at <= now < self.expires_at:
            return "拒绝：不在有效期"
        self.used_by = request
        return f"首次确认 {self.cny} 元"


def issue(obs, now, owner, usd, duration=30):
    cny = estimate(obs, now, usd)
    if cny is None:
        return None
    return LockedQuote(owner, usd, cny, now, now + duration)


obs = normalize("7.20", 1, 0)
print("教学验算｜单进程串行，不联网，不验证并发或实际资金交付")
print("t=0..59，每秒分别判定展示、试算一次，共 120 次。")
# 期望值直接列举可用秒数，避免用待测函数生成标准答案。
for mode in (5, 60, None):
    rejected = allowed = 0
    for t in range(60):
        if mode is None:
            actual = (display(obs, t) is not None, estimate(obs, t, 100) is not None)
        else:
            is_valid = t < mode
            actual = (is_valid, is_valid)
        expected = (True, t in {0, 1, 2, 3, 4})
        for want, got in zip(expected, actual):
            rejected += want and not got
            allowed += not want and got
    assert (rejected, allowed) == {5: (55, 0), 60: (0, 55), None: (0, 0)}[mode]
    label = f"共用 {mode} 秒" if mode else "分别判定"
    print(f"{label}｜误拒 {rejected} 次，误放 {allowed} 次")

q = issue(obs, 2, "小林", 100)
assert q.cny == D("718.00") and q.expires_at == 32
print(f"t=2｜小林卖出 100 美元，汇率 {obs.rate} − 0.02 = 7.18，锁定 {q.cny} 元，有效区间 [2, 32)。")
assert issue(obs, 5, "小林", 100) is None
assert display(obs, 60) is None
assert display(obs, 12) == D("7.20") and estimate(obs, 12, 100) is None
assert issue(obs, 12, "小林", 100) is None
print("t=12｜重发 t=0 的行情，仍可展示 7.20，不能试算或新发锁价。")
for who, usd, req, expected in [
    ("小陈", 100, "R1", "拒绝：身份、金额或请求号不符"),
    ("小林", 200, "R1", "拒绝：身份、金额或请求号不符"),
    ("小林", 100, "R1", "首次确认 718.00 元"),
    ("小林", 100, "R1", "复用原结果 718.00 元"),
    ("小林", 100, "R2", "拒绝：凭证已使用"),
]:
    result = q.redeem(12, who, usd, req)
    assert result == expected
    print(f"t=12｜{who}，{usd} 美元，{req} → {result}")
# 独立重放，避免已消费的凭证干扰有效期边界判断。
assert issue(obs, 2, "小林", 100).redeem(31, "小林", 100, "R1") == "首次确认 718.00 元"
assert issue(obs, 2, "小林", 100).redeem(32, "小林", 100, "R1") == "拒绝：不在有效期"
print("边界复测｜未使用的凭证 t=31 可确认，t=32 到期。原行情 t=60 不再展示。")

# 另起一组情形。每次拿独立、未使用的锁价来比较。
old = issue(obs, 2, "小林", 100)
recovered = normalize("7.10", 1, 12)
assert estimate(recovered, 12, 100) == D("708")
assert old.redeem(12, "小林", 100, "R3") == "首次确认 718.00 元"
assert old.redeem(40, "小林", 100, "R3") == "复用原结果 718.00 元"
print("独立复测｜t=12 行情恢复至 7.10，新试算 708 元，旧锁价仍确认 718 元。")
for val, units in [("720.00", 100), ("7200.00", 1000)]:
    other = normalize(val, units, 0)
    assert other.rate == obs.rate and estimate(other, 2, 100) == D("718")
assert display(obs, 70, 90) == D("7.20") and estimate(obs, 70, 100) is None
assert issue(obs, 2, "小林", 100, duration=15).expires_at == 17
assert old.expires_at == 32
print("变更复测｜计价单位改为每千美元、展示改为 90 秒、锁价改为 15 秒，三组断言通过。")
