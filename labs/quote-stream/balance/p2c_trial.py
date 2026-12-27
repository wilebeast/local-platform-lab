"""Paired WebSocket trials on three single-worker APISIX Pods in kind-stream-coach."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from ipaddress import IPv4Address
import json
import random
import sys

import balance as b
from check import check
from p2c_check import NINE, PAIRS, check_probes, check_batch, verify
import routes_trial as r
from routes_check import totals

SEED = 20261227
ROUNDS = 10


def order(i):
    return ("random", "p2c") if i%2 == 0 else ("p2c", "random")


# A read-only diagnostic listener, isolated from the handshake counters on 9080.
DIAGNOSTICS = """  http_configuration_snippet: |
    server {
      listen 9081;
      location = /counts {
        default_type application/json;
        content_by_lua_block {
          local view = require("apisix.lab_picker").stats()
          ngx.say(require("cjson").encode(view))
        }
      }
    }
"""

ROUTES = """routes:
  - id: market
    uri: /v3/stream
    enable_websocket: true
    plugins:
      serverless-pre-function:
        phase: access
        functions:
          - 'return function(conf, ctx) return require("apisix.lab_picker").access(conf, ctx) end'
      serverless-post-function:
        phase: log
        functions:
          - 'return function(conf, ctx) require("apisix.lab_picker").log(conf, ctx) end'
    upstream:
      type: roundrobin
      retries: 0
      nodes:
        "127.0.0.1:1": 1
#END
"""


def fixtures():
    # Bootstrap one socket per cell, then enumerate all distinct ordered pairs.
    plans = [[("setup", i, (i+1)%4) for i in range(4)] for _ in r.GATES]
    plans[0].extend(("p2c", a, z) for a, z in PAIRS)
    # Replay the same local arrival-order draws under both policies. No slot
    # decision can be computed from the client or another gateway's counters.
    for gate, plan in enumerate(plans):
        rng = random.Random(f"{SEED}/{gate}")
        for i in range(ROUNDS):
            draws = [rng.choice(PAIRS) for _ in range(10)]
            for mode in order(i):
                plan.extend((mode, a, z) for a, z in draws)
    return plans


@contextmanager
def sandbox(plans):
    b.guard()
    check(b.capture(), 0, 2, 3)
    if b.k("get", "pod", "stream-slot-lab", *r.GATES, "--ignore-not-found", "-o", "name"):
        raise RuntimeError("已有临时实验，请勿同时运行")
    created = []
    try:
        b.scale("stream", 4)
        streams = b.pods("stream", True)
        hosts = [str(IPv4Address(streams[f"stream-{i}"])) for i in range(4)]
        config = b.apisix_files(streams)["config.yaml"].replace(
            "nginx_config:\n", "nginx_config:\n" + DIAGNOSTICS)
        template = (b.ROOT / "p2c_picker.lua").read_text().replace(
            "__HOSTS__", "{" + json.dumps(hosts)[1:-1] + "}")
        for gate, plan in zip(r.GATES, plans):
            picker = template.replace("__SCHEDULE__", json.dumps(plan, separators=(",", ":")))
            r.launch_gate(gate, config, ROUTES, lab_picker=picker)
            created.append(gate)
        b.until(lambda: set(b.pods("route-trial", True)) == set(r.GATES), 35)
        yield
    except Exception:
        for gate in created:
            for line in b.k("logs", gate, "--tail=20").splitlines():
                if any(word in line for word in ("error", "emerg", "failed", "stack traceback")):
                    print(gate, line[:300], file=sys.stderr)
        raise
    finally:
        try:
            if created:
                b.k("delete", "pod", *created, "--ignore-not-found", "--wait=true", "--timeout=14s")
        finally:
            b.scale("stream", 3)
        check(b.capture(), 0, 2, 3)
        print("已复位，原两台 APISIX、三台 Stream、零个测试客户端。")


def views(matrix):
    def read(pair):
        gate, row = pair
        def ready():
            state = json.loads(b.proxy(gate, 9081, "counts"))
            assert state["received"] - state["released"] == sum(state["active"]), state
            return state if state["active"] == row else None
        return b.until(ready, 6)
    with ThreadPoolExecutor(3) as pool:
        return list(pool.map(read, zip(r.GATES, matrix)))


def sample(stage, n, original):
    record, peers = r.snapshot(stage, n, 4, driver=False)
    for (worker, old), (now, live) in zip(original, peers):
        assert worker == now and old <= live, "原连接丢失或网关重启"
    record["retained"] = sum(len(old) for _, old in original)
    return record, views(record["matrix"])


def prepare(send):
    for key in range(12):
        assert send("open", key, key//4) == key+1
    grid, _ = r.snapshot("铺底", 12, 4, driver=False)
    assert grid["matrix"] == [[1]*4]*3
    for key in (0, 7, 11):
        send("drop", key)
    start, original = r.snapshot("共同起点", 9, 4, driver=False)
    assert start["matrix"] == NINE
    views(NINE)
    return start, original


def probe(send, original):
    results = []
    for i, (a, z) in enumerate(PAIRS):
        assert send("open", 20+i, 0) == 10
        record, state = sample(f"候选 {a}、{z}", 10, original)
        assert state[0]["received"] == 5+i
        trace = state[0]["recent"][-1]
        assert [trace["a"], trace["b"]] == [a,z]
        assert [trace["left"], trace["right"]] == [NINE[0][a],NINE[0][z]]
        results.append({**record, **trace})
        assert send("drop", 20+i) == 9
        views(NINE)
    print("12 组第十条落点", check_probes(results))
    return results


def close(send, plans):
    for key in (1, 2, 3, 4, 5, 6, 8, 9, 10):
        send("drop", key)
    end, _ = r.snapshot("清零", 0, 4, driver=False)
    stats = views(end["matrix"])
    for gate, plan in zip(stats, plans):
        assert gate["received"] == gate["released"] == len(plan)
    return [{k:s[k] for k in ("received","released","active")} for s in stats]


def compare(send, original, plans):
    rounds = []
    for i in range(ROUNDS):
        pair = {}
        draws = []
        for arm, mode in enumerate(order(i)):
            step = i*2+arm
            start = 100 + 30*step
            assert send("burst", start) == 39
            record, state = sample(f"第 {i+1} 轮 {mode}", 39, original)
            record["next_live"] = send("live", 0)
            record["trace"] = [gate["recent"] for gate in state]
            observed = check_batch(record, mode)
            for j, gate in enumerate(state):
                end = (16 if j == 0 else 4) + 10*(step+1)
                assert gate["received"] == end
                assert plans[j][end-10:end] == [(mode,a,z) for a,z in observed[j]]
            draws.append(observed)
            pair[mode] = record
            assert send("drain", start) == 9
            # If any original socket is lost it cannot silently reconnect.
            views(NINE)
        assert draws[0] == draws[1]
        rounds.append(pair)
    return rounds


def run():
    prior = json.loads((b.ROOT / "evidence/global.json").read_text())
    assert prior[0]["matrix"] == NINE
    plans = fixtures()
    with sandbox(plans), r.clients() as send:
        start, old = prepare(send)
        probes = probe(send, old)
        rounds = compare(send, old, plans)
        closed = close(send, plans)
    data = dict(base=start["matrix"], start=start, probes=probes,
                seed=SEED, rounds=rounds, closed=closed,
                **{"global": totals(prior[4]["matrix"])})
    verify(data)
    out = b.ROOT / "latest"
    out.mkdir(exist_ok=True)
    (out / "p2c.json").write_text(json.dumps(data, ensure_ascii=False)+"\n")
    from p2c_report import render
    (out / "p2c.html").write_text(render(data))


if __name__ == "__main__":
    if not __debug__ or sys.argv[1:] != ["run"]:
        raise SystemExit("python3 -B p2c_trial.py run")
    run()
