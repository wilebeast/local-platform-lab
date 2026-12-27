"""Lesson 9. Actual WebSockets and bounded synthetic fan-out on isolated Pods."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from ipaddress import IPv4Address
import json
import re
import sys
import time

import balance as b
from check import check
from load_check import rates, check_stage, verify
from p2c_trial import ROUTES
import routes_trial as r

SERVERS = ["fanout-a", "fanout-b"]
DIAGNOSTICS = """  http_configuration_snippet: |
    server {
      listen 9081;
      location = /refresh {
        content_by_lua_block {
          if ngx.req.get_method() ~= "POST" then return ngx.exit(405) end
          ngx.req.discard_body()
          local picker = require("apisix.lab_picker")
          if not picker.refresh() then return ngx.exit(503) end
          ngx.say(require("cjson").encode(picker.stats()))
        }
      }
      location = /counts {
        content_by_lua_block {
          ngx.say(require("cjson").encode(require("apisix.lab_picker").stats()))
        }
      }
    }
"""


def launch_node(name, image):
    server = dict(name="workload", image=image, imagePullPolicy="Never",
                  env=[dict(name="NODE", value=name[-1].upper())],
                  resources=dict(requests=dict(cpu="20m", memory="16Mi"),
                                 limits=dict(cpu="300m", memory="64Mi")),
                  securityContext=dict(allowPrivilegeEscalation=False, readOnlyRootFilesystem=True),
                  readinessProbe=dict(tcpSocket=dict(port=8080), periodSeconds=2))
    doc = dict(apiVersion="v1", kind="Pod",
               metadata=dict(name=name, labels={**b.OWN, "app":"fanout-lab"}),
               spec=dict(containers=[server], restartPolicy="Never", enableServiceLinks=False,
                         automountServiceAccountToken=False, terminationGracePeriodSeconds=1))
    b.k("create", "-f", "-", data=json.dumps(doc))


@contextmanager
def sandbox(image):
    b.guard()
    check(b.capture(), 0, 2, 3)
    if b.k("get","pod",*SERVERS,*r.GATES,"stream-slot-lab","--ignore-not-found","-o","name"):
        raise RuntimeError("已有临时实验，请勿同时运行")
    created = []
    try:
        for name in SERVERS:
            launch_node(name, image)
            created.append(name)
        b.until(lambda: set(b.pods("fanout-lab", True)) == set(SERVERS), 25)
        nodes = b.pods("fanout-lab", True)
        ips = [str(IPv4Address(nodes[name])) for name in SERVERS]
        picker = (b.ROOT/"load_picker.lua").read_text().replace(
            "__HOSTS__", "{" + json.dumps(ips)[1:-1] + "}")
        config = b.apisix_files(nodes)["config.yaml"].replace(
            "nginx_config:\n", "nginx_config:\n"+DIAGNOSTICS)
        for gate in r.GATES:
            r.launch_gate(gate, config, ROUTES, lab_picker=picker)
            created.append(gate)
        b.until(lambda: set(b.pods("route-trial", True)) == set(r.GATES), 35)
        yield ips
    except Exception:
        for name in created:
            for line in b.k("logs", name, "--tail=12").splitlines():
                if any(x in line for x in ("error", "emerg", "failed", "panic", "stack traceback")):
                    print(name,line[:280],file=sys.stderr)
        raise
    finally:
        if created:
            b.k("delete","pod",*created,"--ignore-not-found","--wait=true","--timeout=14s")
        check(b.capture(), 0, 2, 3)
        print("临时 Pod 已回收，原两台 APISIX、三台 Stream、零个客户端。")


def parallel(fn, peers):
    with ThreadPoolExecutor(len(peers)) as pool:
        return list(pool.map(fn, peers))


def gates(refresh=False):
    return parallel(lambda pod: json.loads(b.proxy(
        pod, 9081, "refresh" if refresh else "counts", refresh)), r.GATES)


def nodes():
    return parallel(lambda pod: json.loads(b.proxy(pod, 8080, "lab/load")), SERVERS)


def matrix(clients):
    return [[sum(c["gate"] == i and c["node"] == name for c in clients)
             for name in "AB"] for i in range(3)]


def measure(send, ips, key, title, note, original):
    # Scrape outside the application path. CPU, payload and interfaces use each
    # Pod's own interval; client rates use a separate pair of local timestamps.
    time.sleep(.4)
    start = send("stats", 0)
    samples = [nodes()]
    for _ in range(5):
        time.sleep(.5)
        samples.append(nodes())
    stop = send("stats", 0)
    live = {c["id"]:c for c in stop["clients"]}
    prior = {c["id"]:c for c in start["clients"]}
    assert prior.keys() == live.keys()
    table = matrix(stop["clients"])
    dt = (stop["at_ms"] - start["at_ms"])/1000
    for cid, c in live.items():
        assert c["frames"] > prior[cid]["frames"] and c["bytes"] == c["frames"]*512
        assert c["seen"] == c["topics"]
    metrics = []
    for i, name in enumerate("AB"):
        group = [c for c in live.values() if c["node"] == name]
        topics = sum(c["topics"] for c in group)
        history = [p[i] for p in samples]
        for x in history:
            assert x["node"] == name and x["connections"] == x["subscribers"] == len(group)
            assert x["topics"] == topics
        rx = sum(c["frames"]-prior[c["id"]]["frames"] for c in group)
        metrics.append(dict(node=name,connections=len(group),topics=topics,
                            received_fps=round(rx/dt,2),**rates(history)))
    statuses = parallel(r.read_gate, r.GATES)
    assert [r.row(s,ips) for _,s in statuses] == table
    if original:
        assert all(pid == now and old <= new for (pid,old),(now,new) in zip(original,statuses))
    diag = gates()
    assert [g["active"] for g in diag] == table
    assert all(g["received"]-g["released"] == sum(g["active"]) for g in diag)
    record = dict(key=key,title=title,note=note,nodes=metrics,matrix=table,
                  samples=samples, clients=[start,stop], gates=diag,
                  retained=6 if original else 0)
    print(title, metrics)
    check_stage(record)
    return record, statuses


def drain(send, first, size):
    send("drop",first,size)
    b.until(lambda: all(g["active"] == [1,1] for g in gates()), 6)
    b.until(lambda: [x["topics"] for x in nodes()] == [27,3], 6)


def trial(ips, send):
    stages = []
    send("heavy",0)
    send("light",3)
    base, original = measure(send, ips, "base", "同样的三条连接",
        "每台 APISIX 各给 A、B 一条连接。A 的每条连接订 9 个主题，B 的每条只订 1 个。", None)
    stages.append(base)
    def observe(*args):
        record, _ = measure(send, ips, *args, original)
        stages.append(record)

    send("batch",10)
    observe("count","按连接数分配",
            "每个入口新增两条连接，每条订 4 个主题。按本地连接数挑较少的一台，A 和 B 各新增 3 条。")
    drain(send,10,6)
    gates(refresh=True)
    send("batch",20)
    observe("work","按业务负载分配",
            "回到原六条连接，再接入相同的六条。握手前只知道历史负载，每条暂按 4 个主题估计，三台入口独立选点。")
    drain(send,20,6)

    gates(refresh=True)
    send("slow",30,0)
    time.sleep(1.3)
    observe("slow","让一条连接发不动",
            "在 B 上新增一条九主题订阅，故意让服务端每帧等 50 毫秒。每秒生成 90 帧，最多写出约 20 帧，队列满后丢弃新帧。")
    gates(refresh=True)
    send("probe",31,0)
    observe("guard","给积压节点暂停引流",
            "B 的订阅仍然更少，但已存在持续积压和丢帧。新连接改去 A。已有慢连接仍在，改路由不能消除它的积压。")
    drain(send,30,2)
    gates(refresh=True)
    observe("recover","解除慢写并复查",
            "关闭慢连接和探测连接，重新采样。B 的排队深度与本窗口丢帧数回到零，历史累计丢帧仍保留。")
    # Withhold refresh beyond the freshness budget. New requests must not
    # silently reuse stale load information or disturb the original sessions.
    time.sleep(5.1)
    send("reject",40,0)
    assert gates()[0]["refused"] == 1
    gates(refresh=True)
    restored = send("probe",41,0)
    assert next(c for c in restored["clients"] if c["id"] == 41)["node"] == "B"
    drain(send,41,1)
    assert send("drop",0,6)["clients"] == []
    def cleared():
        diag = gates()
        reports = nodes()
        if all(g["active"] == [0,0] for g in diag) and all(
            n["connections"] == n["topics"] == n["queued"] == 0 for n in reports):
            return dict(gates=diag,nodes=reports)
    final = b.until(cleared, 8)
    return dict(stages=stages, final=final, stale_status=503, restored="B")


if __name__ == "__main__":
    if not __debug__ or len(sys.argv)!=3 or sys.argv[1] != "run" or not re.fullmatch(
            r"stream-lab/balance-loadstream:[0-9a-f]{16}", sys.argv[2]):
        raise SystemExit("./load.sh")
    with sandbox(sys.argv[2]) as ips, r.clients("load_clients.mjs",json.loads) as send:
        data = trial(ips,send)
        verify(data)
    out = b.ROOT / "latest"
    out.mkdir(exist_ok=True)
    (out / "load.json").write_text(json.dumps(data, ensure_ascii=False,indent=2)+"\n")
    from load_report import render
    (out / "load.html").write_text(render(data))
