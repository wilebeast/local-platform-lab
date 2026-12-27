#!/usr/bin/env python3
"""P1 示例的确定性离线验算。时刻以毫秒表示，所有并发情况按指定次序交错。"""
import json
from pathlib import Path
import re
from dataclasses import dataclass, replace
from decimal import Decimal as D, ROUND_DOWN, ROUND_HALF_EVEN, localcontext


@dataclass(frozen=True)
class Point:
    price: D
    quality: int
    quoted: int
    basis: int
    sources: int = 3
    status: str = "live"

    @property
    def until(self):
        return min(self.quoted, self.basis) + 10_000

    def display(self, now, disconnected=False):
        if now >= self.until:
            return None
        return replace(self, status="last_known") if disconnected else self


def observations():
    # 同一市场、无可比序号的来源，WS 与 HTTP 共用水位。
    last = {}

    def accept(source_at, received, price):
        p = D(price)
        if not source_at or source_at > received + 250 or not p.is_finite() or p <= 0:
            return "reject"
        if source_at < last.get("source", 0):
            return "old"
        if source_at == last.get("source"):
            return "duplicate" if p == last["price"] else "conflict"
        last.update(source=source_at, received=received, price=p)
        return "new"

    def eligible(t):
        return last["received"] <= t and 0 <= t - last["source"] < 3000

    assert accept(10_000, 10_000, "1") == "new"
    assert accept(10_000, 10_300, "1.00") == "duplicate"
    assert accept(10_000, 10_500, "2") == "conflict"
    assert accept(9_000, 11_000, "2") == "old"
    assert accept(None, 11_000, "1") == "reject"
    assert accept(11_251, 11_000, "1") == "reject"
    assert accept(11_000, 11_000, "0") == "reject"
    assert eligible(10_000) and eligible(12_999) and not eligible(13_000)
    assert accept(13_000, 13_001, "1") == "new"
    assert not eligible(13_000) and eligible(14_000)
    assert D("50000") * D("0.80") == 40_000
    print("通过  采集  同源去重、冲突与迟到拒收、3 秒截点、同价新观测")


def aggregate(values, age=0):
    # 参数仅含已入选的独立来源，None 表示缺源。三家配置权重合计 100。
    rows = [(D(v), w) for v, w in zip(values, (60, 20, 20)) if v is not None]
    if not rows:
        return None
    prices, weights = zip(*rows)
    spread = (max(prices) - min(prices)) / min(prices)
    price = sum(p * w for p, w in rows) / sum(weights)
    score = sum(weights) - 20 * (spread >= D(".01")) - 10 * (age >= 2000)
    score = min(40 if len(rows) == 1 else 100, max(0, score))
    return price.quantize(D("1e-18"), rounding=ROUND_HALF_EVEN), spread, score


def pricing():
    assert aggregate(("100", "100.5", "99.5")) == (100, D(1) / D("99.5"), 80)
    assert aggregate((None, ".8", ".8")) == (D(".8"), 0, 40)
    assert aggregate(("1", None, None))[2] == 40
    assert aggregate(("1", "1", "1"), age=2000)[2] == 90
    raw_a = aggregate(("1", ".8", ".8"))
    raw_b = aggregate((".8", ".8", ".8"))
    assert raw_a == (D(".92"), D(".25"), 80)
    assert (raw_a[0] - raw_b[0]) / raw_b[0] == D(".15")
    locked, streak = False, 0
    point = None

    def tick(t, values):
        # 非空输入代表该轮确有新观测。无新观测只沿用原始截止。
        nonlocal locked, streak, point
        result = aggregate(values)
        if result is None:
            streak = 0
            point = point.display(t, disconnected=True) if point else None
            return point
        p, spread, score = result
        count = sum(v is not None for v in values)
        if spread >= D(".05"):
            locked = True
        if locked:
            ok = count >= 2 and spread < D(".01") and score >= 70
            streak = streak + 1 if ok else 0
            locked = streak < 2
        point = None if locked or not score else Point(p, score, t, t, count)
        return point

    good, empty = (".8",) * 3, (None,) * 3
    assert tick(1000, good).quality == 100
    assert tick(2000, ("1", ".8", ".8")) is None
    assert tick(3000, good) is None
    assert tick(4000, empty) is None
    assert tick(5000, good) is None
    live = tick(6000, good)
    assert live.price == D(".80") and live.quality == 100
    assert tick(7000, empty) == replace(live, status="last_known")
    assert live.display(15_999, True).until == 16_000
    assert live.display(16_000, True) is None and tick(16_000, empty) is None
    assert tick(17_000, good).quoted == 17_000
    assert tick(18_000, ("1", "1.05", "1")) is None
    print("通过  定价  加权价 100 质量 80，缺源 40，分歧隔离、连续两轮恢复、到期撤下")


def swap():
    # 两腿来自同一快照，固定 USD 按批次时间合成。
    def quote(sell, buy, now, adjustment=D(".00015")):
        market = [p for p in (sell, buy) if p.status != "fixed"]
        if not market or any(p.status != "live" or p.quality < 70 or p.sources < 2
                             or not 0 < p.basis <= p.quoted <= now for p in market):
            return None
        if len(market) == 2 and abs(sell.quoted - buy.quoted) > 1000:
            return None
        until = min(sell.until, buy.until, *(p.basis + 3000 for p in market))
        if now >= until:
            return None
        rate = (sell.price / buy.price * (1 - adjustment)).quantize(D("1e-8"), rounding=ROUND_DOWN)
        return (rate, until) if rate > 0 else None

    usd = Point(D(1), 100, 10_000, 10_000, 0, "fixed")
    leg = Point(D(".99995"), 100, 10_000, 10_000)
    assert quote(leg, usd, 12_999) == (D("0.99980000"), 13_000)
    assert quote(leg, usd, 13_000) is None
    assert quote(usd, leg, 10_000)[0] == D("0.99989999")
    assert quote(replace(leg, basis=9000), usd, 12_000) is None
    for bad in (replace(leg, quality=69), replace(leg, status="last_known"),
                replace(leg, sources=1), replace(leg, price=D("1e-10"))):
        assert quote(bad, usd, 10_000) is None
    assert quote(leg, replace(leg, quoted=12_000, basis=12_000), 12_000) is None
    print("通过  试算  正向 0.99980000，反向 0.99989999，双腿门槛与截止边界")


def failover():
    # 单币全量流的提交临界区，query=None 表示来自流。
    generation, pending, sampled, removed = 1, None, 0, 0
    point = None

    def commit(g, t, p, query=None):
        nonlocal pending, sampled, removed, point
        if g != generation or (query is not None and pending != query) or t < sampled:
            return False
        if t == sampled and p != point:
            return False
        if p and (p.quoted <= removed or (point and
                (p.quoted < point.quoted or p.basis < point.basis or
                 (p.quoted == point.quoted and p != point and
                  p != replace(point, status="last_known"))))):
            return False
        if p is None:
            removed = t
        pending = None  # 补查只能提交一次，同截点的流首包也结束交接。
        sampled, point = t, p
        return True

    def fresh(t):
        return Point(D("1"), 100, t, t)

    assert commit(1, 12_000, fresh(12_000))
    generation, pending = 2, "q2"
    assert not commit(2, 14_000, fresh(8000))
    assert not commit(1, 15_000, fresh(15_000))
    assert commit(2, 16_000, fresh(16_000))
    assert not commit(2, 17_000, fresh(17_000), "q2")
    assert not commit(2, 16_000, replace(point, price=D("2")))
    generation, pending = 3, "q3"
    assert commit(3, 17_000, fresh(17_000), "q3")
    assert commit(3, 17_000, fresh(17_000))
    assert commit(3, 18_000, None)
    assert not commit(3, 19_000, fresh(18_000))
    assert commit(3, 20_000, fresh(20_000))
    print("通过  切流  旧代次、单币倒退、同刻异价、补查先后与删除水位")


def subscriptions():
    # 两台设备独立观察同一最新值。控制回执串行，待发引用带订阅版本。
    class Device:
        epoch, active, last = 0, False, None

        def subscribe(self, ready):
            if not ready:
                return 503
            self.active = True
            return 200

        def send(self, ticket, latest):
            if self.active and self.epoch == ticket and latest != self.last:
                self.last = latest
                return latest

        def unsubscribe(self):
            self.epoch += 1
            self.active, self.last = False, None
            return 200

    slow, fast = Device(), Device()
    assert slow.subscribe(False) == 503 and not slow.active
    wire = [fast.subscribe(True)]
    latest = 2  # 成功应答与首帧间发布了新版本。
    wire.append(fast.send(fast.epoch, latest))
    assert wire == [200, 2]
    assert fast.subscribe(True) == 200 and fast.send(fast.epoch, latest) is None
    assert slow.subscribe(True) == 200
    for latest in range(3, 7):
        assert fast.send(fast.epoch, latest) == latest
    assert slow.send(slow.epoch, latest) == 6
    old = slow.epoch
    assert slow.unsubscribe() == 200 and slow.unsubscribe() == 200
    assert slow.subscribe(True) == 200 and slow.send(old, 7) is None
    assert slow.send(slow.epoch, 8) == 8
    print("通过  订阅  冷启 503、先应答后首帧、慢设备只取最新、退订代次隔离")


def identity():
    binding, version, expiry = ("c1", "u1", "A", 1), 1, 10_000

    def renew(expected, user, now, new_exp):
        nonlocal version, expiry
        if expected != (binding, version) or user != binding[1] or not now < expiry < new_exp:
            return False
        version, expiry = version + 1, new_exp
        return True

    def should_close(timer, now):
        return timer == version and now >= expiry

    old = binding, version
    assert not renew(old, "u2", 9000, 20_000)
    assert renew(old, "u1", 9000, 20_000)
    assert not should_close(old[1], 10_000)
    assert not renew(old, "u1", 10_000, 30_000)
    pending = binding, version
    binding = ("c1", "u1", "B", 2)
    assert not renew(pending, "u1", 11_000, 30_000)
    binding = ("c1", "u1", "A", 3)
    assert pending[0] != binding  # A → B → A，旧消息仍不能发。
    assert should_close(version, 20_000)
    assert not renew((binding, version), "u1", 20_000, 30_000)
    print("通过  身份  异用户续期、旧到期回调、往返切户、过期后迟到响应")


def capacity():
    clients, kib = 30_000, 1024
    payload = clients * D(".6") * 6 * kib
    mbps = payload * 8 / 1_000_000
    assert payload == 110_592_000
    assert round(payload / kib**2, 2) == D("105.47")
    assert round(mbps, 2) == D("884.74")
    assert (round(mbps / 3), round(mbps / 2)) == (295, 442)
    assert round(mbps * 5 / 1000, 2) == D("4.42")
    assert [D(clients) * size / kib for size in (16, 32)] == [D("468.75"), D("937.5")]
    print("通过  容量  105.47 MiB/s，884.74 Mbit/s，200 ms 周期约 4.42 Gbit/s，内存单位一致")



def contracts():
    # This checks the specific subset used by the examples. It is not an OpenAPI linter.
    root = Path(__file__).resolve().parent
    docs = (root / "README.md").read_text(encoding="utf-8")
    wire = root / "contracts"
    api = json.loads((wire / "openapi.json").read_text(encoding="utf-8"))
    cfg = json.loads((wire / "p1.example.json").read_text(encoding="utf-8"))
    frames = [json.loads(line) for line in (wire / "stream.jsonl").read_text().splitlines()]
    schemas = api["components"]["schemas"]

    def check(spec, value):
        if "$ref" in spec:
            return check(schemas[spec["$ref"].split("/")[-1]], value)
        if "oneOf" in spec:
            count = 0
            for alt in spec["oneOf"]:
                try:
                    check(alt, value)
                except AssertionError:
                    continue
                count += 1
            assert count == 1
            return
        if "enum" in spec:
            assert value in spec["enum"]
        if value is None:
            assert spec["nullable"]
            return
        kind = spec["type"]
        assert type(value) is {"object": dict, "array": list, "integer": int, "string": str}[kind]
        if kind == "object":
            assert set(value) == set(spec["required"]) == set(spec["properties"])
            for key, val in value.items():
                check(spec["properties"][key], val)
        if kind == "array":
            for item in value:
                check(spec["items"], item)
        if kind == "string" and "pattern" in spec:
            assert re.fullmatch(spec["pattern"], value)
        if kind == "integer":
            assert spec.get("minimum", value) <= value <= spec.get("maximum", value)

    examples = {}
    for path, item in api["paths"].items():
        for status, response in item["get"]["responses"].items():
            body = response["content"]["application/json"]
            check(body["schema"], body["example"])
            examples[path, status] = body["example"]
    def excerpt(lang):
        return docs.split("\x60\x60\x60" + lang + "\n")[1].split("\n\x60\x60\x60")[0]
    swap_result = examples["/v3/quote/swap", "200"]
    assert swap_result == json.loads(excerpt("json"))
    assert frames[:4] + frames[-2:] == list(map(json.loads, excerpt("jsonl").splitlines()))
    assert len(frames) == 9 and len(examples) == 11
    assert frames[0]["op"] == "connected"
    for i, op in ((1, "subscribe"), (7, "unsubscribe")):
        req, ack = frames[i:i+2]
        assert req["op"] == ack["op"] == op and req["id"] == ack["id"]
        assert req["topics"] == ack["data"]["topics"] == ["price"] and ack["code"] == 200
    t = cfg["effective_at"]
    for frame, delta in zip(frames[3:7], (0, 1000, 10000, 12000)):
        assert frame["op"] == "push" and frame["topic"] == "price"
        check(schemas["FullSet"], frame["data"])
        assert frame["data"]["sampled_at"] == t + delta <= frame["event_at"]
    assert examples["/v3/quote/prices", "200"]["data"] == frames[3]["data"]
    live, old, empty, new = (f["data"]["prices"] for f in frames[3:7])
    assert old == [dict(live[0], status="last_known")] and empty == []
    assert live[0]["valid_until"] == t + cfg["display_ms"] == t + 10000
    assert new[0]["quoted_at"] == t + 12000 and new[0]["price"] == live[0]["price"]
    data = swap_result["data"]
    assert data["from_quote"] == live[0] and data["to_quote"]["status"] == "fixed"
    assert all(data[side] == data[side + "_quote"]["symbol"] for side in ("from", "to"))
    assert data["evaluated_at"] < data["valid_until"] == t + cfg["swap"]["max_age_ms"]
    adjustment = next(D(item["adjustment"]) for item in cfg["swap"]["directions"]
                      if (item["from"], item["to"]) == (data["from"], data["to"]))
    net = D(data["from_quote"]["price"]) / D(data["to_quote"]["price"]) * (1 - adjustment)
    assert net.quantize(D("1e-8"), rounding=ROUND_DOWN) == D(data["exchange_rate"])
    assert [item["weight"] for item in cfg["markets"][0]["inputs"]] == [60, 20, 20]
    print("通过  契约  11 个 HTTP 样例、9 帧 WS、正文片段、P1 时间与调整比例一致")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("请关闭优化选项以启用断言，执行 python3 -B verify.py")
    print("P1 离线示例验算，仅覆盖公式与模拟事件顺序，未连接网络或验证生产服务。")
    with localcontext() as context:
        context.prec = 80
        for check in (observations, pricing, swap, failover, subscriptions, identity, capacity, contracts):
            check()
