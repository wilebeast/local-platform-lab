"""Cross-gateway admission experiment, only on the isolated stream-coach cluster."""
from contextlib import contextmanager
from ipaddress import IPv4Address
import json
import re
import sys
from textwrap import indent

import balance as b
from check import check
from global_check import NINE, check_burst, check_tenth
from routes_check import totals
import routes_trial as r

COORD = "stream-slot-lab"


def start_scheduler(image):
    container = {
        "name": "coordinator", "image": image, "imagePullPolicy": "Never",
        "readinessProbe": {"httpGet": {"path": "/stats", "port": 9090}, "periodSeconds": 1},
        "securityContext": {"allowPrivilegeEscalation": False, "readOnlyRootFilesystem": True},
        "resources": {"requests": {"cpu": "10m", "memory": "12Mi"},
                      "limits": {"cpu": "300m", "memory": "48Mi"}},
    }
    doc = {"apiVersion": "v1", "kind": "Pod",
           "metadata": {"name": COORD, "labels": {**b.OWN, "app": COORD}},
           "spec": {"containers": [container], "restartPolicy": "Never",
                    "automountServiceAccountToken": False, "enableServiceLinks": False,
                    "terminationGracePeriodSeconds": 1}}
    b.k("create", "-f", "-", data=json.dumps(doc))


def files():
    streams = b.pods("stream", True)
    nodes = [str(IPv4Address(streams[f"stream-{i}"])) for i in range(4)]
    url = "http://" + str(IPv4Address(b.pods(COORD, True)[COORD])) + ":9090"

    def plugin(phase):
        source = (b.ROOT / f"global_{phase}.lua").read_text()
        source = source.replace("__COORD__", url).replace("__HOSTS__", json.dumps(nodes)[1:-1])
        return indent(source.rstrip(), "            ")

    # A static list of healthy peers for this experiment. Access selects one
    # allowlisted IP. A missing plugin must not silently route to a random peer.
    return b.apisix_files(streams)["config.yaml"], f"""routes:
  - id: market
    uri: /v3/stream
    enable_websocket: true
    plugins:
      serverless-pre-function:
        phase: access
        functions:
          - |
{plugin("access")}
      serverless-post-function:
        phase: log
        functions:
          - |
{plugin("release")}
    upstream:
      type: roundrobin
      retries: 0
      nodes:
        "127.0.0.1:1": 1
#END
"""


@contextmanager
def sandbox(image):
    b.guard()
    check(b.capture(), 0, 2, 3)
    if b.k("get", "pod", COORD, *r.GATES, "--ignore-not-found", "-o", "name"):
        raise RuntimeError("已有临时实验正在运行，请勿并行演练")
    created = []
    try:
        start_scheduler(image)
        created.append(COORD)
        b.scale("stream", 4)
        b.k("wait", "--for=condition=Ready", "pod/"+COORD, "--timeout=14s")
        conf, routes = files()
        for gate in r.GATES:
            r.launch_gate(gate, conf, routes)
            created.append(gate)
        b.until(lambda: set(b.pods("route-trial", True)) == set(r.GATES), 35)
        yield
    except Exception:
        if r.GATES[0] in created:
            print(b.k("logs", r.GATES[0], "--tail=12"), file=sys.stderr)
        raise
    finally:
        if created:
            try:
                b.k("delete", "pod", *created, "--ignore-not-found", "--wait=true", "--timeout=14s")
            finally:
                b.scale("stream", 3)
            check(b.capture(), 0, 2, 3)
            print("已复位，原入口和两台 APISIX 未变，3 台 Stream、0 个测试客户端。")


def confirmed_stats(expected, acquired, frozen=False):
    def matched():
        stats = json.loads(b.proxy(COORD, 9090, "stats"))
        if stats["counts"] == expected:
            return stats
    stats = b.until(matched, 10)
    assert stats["frozen"] == frozen, stats
    assert (stats["acquired"], stats["released"]) == (acquired, acquired-sum(expected)), stats
    return stats


def observe(name, n, acquired, *, original=None, frozen=False, note=""):
    record, sockets = r.snapshot(name, n, 4, driver=False)
    stats = confirmed_stats(totals(record["matrix"]), acquired, frozen)
    if original:
        for (worker, old), (now, live) in zip(original, sockets):
            assert worker == now and old <= live, "原有连接或进程发生变化"
        record["retained"] = sum(len(old) for _, old in original)
    record.update(coordinator=stats, note=note)
    return record, sockets


def trial(send):
    # Equal counts break ties by slot number. Four round trips per ingress.
    for key in range(12):
        assert send("open", key, key//4) == key+1
    grid, _ = observe("每格一条", 12, 12)
    assert grid["matrix"] == [[1]*4]*3
    for key in (0, 7, 11):
        send("drop", key)
    before, original = observe("保留九条连接", 9, 12,
        note="指定下一条请求进入 APISIX-0。它自己通往 Stream-0 的连接为零，但另外两个入口各有一条。看列合计，哪台最空？")
    assert before["matrix"] == NINE
    assert send("open", 12, 0) == 10
    tenth, _ = observe("第十条连接", 10, 13, original=original,
        note="三个入口向同一个调度器申请名额。它选中总数为 1 的 Stream-3，先把计数改为 2，再把目标交给 APISIX-0。")
    check_tenth(before["matrix"], tenth["matrix"])
    assert send("drop", 12) == 9
    observe("撤掉第十条", 9, 13, original=original)

    # Deliberately freeze just the scheduling view. Actual counts continue changing.
    b.proxy(COORD, 9090, "freeze", True)
    assert send("burst", 100) == 39
    stale, _ = observe("共享旧快照", 39, 43, original=original, frozen=True,
        note="故意固定选点用的快照，模拟 30 次握手都发生在下一次刷新之前。每个入口各发起 10 次，看到的最小值一直是 1。")
    check_burst(stale["matrix"], True)
    stale["next_live"] = send("live", 0)
    assert stale["next_live"] == 39
    assert send("drain", 100) == 9
    b.proxy(COORD, 9090, "unfreeze", True)
    reset, _ = observe("恢复原来九条", 9, 43, original=original,
        note="只断开刚才新增的 30 条。逐条核对原来的九个上游 socket 都还在，等待调度器收回名额，再测试相同的流量。")
    assert reset["matrix"] == NINE
    assert send("burst", 200) == 39
    atomic, _ = observe("选点时立即预占", 39, 73, original=original,
        note="调度器在同一把锁内选择最少的节点并加一。下一次选择已经能看到前面的预占，即使之前的握手还在进行。")
    check_burst(atomic["matrix"], False)
    atomic["next_live"] = send("live", 0)
    assert atomic["next_live"] == 39
    assert send("drain", 200) == 9
    for key in (1, 2, 3, 4, 5, 6, 8, 9, 10):
        send("drop", key)
    observe("已关闭所有订阅", 0, 73)
    # A rejected handshake had already reserved a slot, despite never subscribing.
    assert send("bad_protocol", 0, 0) == 0
    # HTTP 400 can leave an idle HTTP keepalive socket in the upstream pool.
    # Verify the reservation and subscriptions separately before the next upgrade.
    failed = confirmed_stats([0]*4, 74)
    subs = [b.counts(f"stream-{i}") for i in range(4)]
    assert subs == [0]*4
    _, idle = r.read_gate(r.GATES[0])
    print("HTTP 400 后", "预占", failed["counts"], "订阅", subs, "上游 TCP", len(idle))
    assert send("open", 300, 0) == 1
    probe, peers = observe("再用正确协议握手", 1, 75)
    assert probe["matrix"][0] == [1,0,0,0]
    reused = len(idle & peers[0][1])
    assert send("drop", 300) == 0
    end, _ = observe("全部断开", 0, 75,
        note="关闭所有订阅后，再试一次错误协议和一次正确协议。累计 74 次成功、1 次被拒，调度器预占与归还各 75 次。")
    end["rejection"] = dict(status=400, coordinator=failed, subscriptions=subs,
                            upstream_tcp=len(idle), reused_on_upgrade=reused)
    return [before, tenth, stale, reset, atomic, end]


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) != 3 or sys.argv[1] != "run" or not re.fullmatch(
            r"stream-lab/balance-coordinator:[0-9a-f]{16}", sys.argv[2]):
        raise SystemExit("./global.sh")
    with sandbox(sys.argv[2]), r.clients() as send:
        stages = trial(send)
    out = b.ROOT / "latest"
    out.mkdir(exist_ok=True)
    (out / "global.json").write_text(json.dumps(stages, ensure_ascii=False, indent=2)+"\n")
    from global_report import render
    (out / "global.html").write_text(render(stages))
