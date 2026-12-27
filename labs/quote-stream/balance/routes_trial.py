"""Single-node Kind only. Three isolated APISIX instances discover Stream via DNS."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager, ExitStack
from datetime import datetime, timezone
import ipaddress
import json
import re
import subprocess
import sys
import time

import balance as b
import dns_trial as edge
from check import check
from routes_check import check_scale, check_witness, totals

GATES = [f"apisix-lab-{i}" for i in range(3)]
HOST = f"stream.{b.NS}.svc.cluster.local"


def create_gate(name):
    resolv = b.k("exec", "edge-0", "--", "cat", "/etc/resolv.conf")
    dns = ipaddress.IPv4Address(re.search(r"(?m)^nameserver\s+(\S+)", resolv)[1])
    config = """apisix:
  node_listen: 9080
nginx_config:
  worker_processes: 1
  http:
    enable_access_log: false
deployment:
  role: data_plane
  role_data_plane:
    config_provider: yaml
discovery:
  dns:
    servers: ["%s"]
    order: ["A"]
""" % dns
    routes = f"""routes:
  - id: market
    uri: /v3/stream
    enable_websocket: true
    upstream:
      type: least_conn
      scheme: http
      timeout: {{connect: 2, send: 60, read: 60}}
      discovery_type: dns
      service_name: "{HOST}:8080"
#END
"""
    launch_gate(name, config, routes)


def launch_gate(name, config, routes, *, lab_picker=None):
    cmd = ("cd /usr/local/apisix\ncat > conf/config.yaml <<'CONF'\n"+config+
           "CONF\ncat > conf/apisix.yaml <<'ROUTE'\n"+routes+
           "ROUTE\nexec /docker-entrypoint.sh docker-start")
    if lab_picker is not None:
        # Mount the test-only picker in this temporary APISIX container.
        assert "END_PICKER" not in lab_picker
        cmd = ("cat > /usr/local/apisix/apisix/lab_picker.lua <<'END_PICKER'\n"
               + lab_picker + "\nEND_PICKER\n" + cmd)
    container = {"name": "apisix", "image": b.APISIX, "imagePullPolicy": "Never",
                 "command": ["sh", "-ec", cmd],
                 "env": [{"name": "APISIX_STAND_ALONE", "value": "true"}],
                 "securityContext": {"allowPrivilegeEscalation": False},
                 "resources": {"requests": {"cpu":"20m", "memory":"24Mi"},
                               "limits": {"cpu":"500m", "memory":"192Mi"}},
                 "readinessProbe": {"tcpSocket": {"port":9080}, "periodSeconds":1}}
    doc = {"kind":"Pod", "apiVersion":"v1",
           "metadata":{"name":name, "labels":{**b.OWN, "app":"route-trial"}},
           "spec":{"automountServiceAccountToken":False, "enableServiceLinks":False,
                   "restartPolicy":"Never", "terminationGracePeriodSeconds":2,
                   "containers":[container]}}
    b.k("create", "-f", "-", data=json.dumps(doc))


@contextmanager
def sandbox():
    b.guard()
    check(b.capture(), 0, 2, 3)
    svc = json.loads(b.k("get", "svc/stream", "-o", "json"))["spec"]
    if svc["clusterIP"] != "None" or svc.get("publishNotReadyAddresses"):
        raise RuntimeError("实验需要只发布就绪节点的 Stream 无头服务")
    created = []
    try:
        for gate in GATES:
            create_gate(gate)
            created.append(gate)
        b.until(lambda: set(b.pods("route-trial", True)) == set(GATES), 35)
        edge.launch(b.pods("route-trial", True))
        created.append(edge.POD)
        b.k("wait", "--for=condition=Ready", "pod/"+edge.POD, "--timeout=14s")
        yield
    finally:
        if edge.POD in created:
            try:
                b.target(0, edge.POD)
            except (RuntimeError, TimeoutError, subprocess.CalledProcessError):
                print("客户端未确认清零，继续回收实验 Pod")
        if created:
            b.k("delete", "pod", *created, "--wait=true", "--timeout=14s")
        if edge.POD in created:
            b.scale("stream", 3)
            check(b.capture(), 0, 2, 3)
            print("已复位。原有入口与两台 APISIX 未更改，Stream 恢复三台。")


def read_gate(name):
    # Capture actual ESTABLISHED upstream four-tuples and socket inode.
    # Worker start ticks disambiguate PID reuse. Do not persist socket addresses.
    result = b.k("exec", name, "--", "sh", "-ec", """
for pid in $(cat /proc/1/task/1/children); do
  f=/proc/$pid/cmdline
  if grep -aEq '^nginx: worker process|^openresty: worker process' "$f" 2>/dev/null; then
    awk '{print $1,$22}' "${f%/*}/stat"
  fi
done
echo sockets
awk '$3 ~ /:1F90$/ && $4=="01" {print $2,$3,$10}' /proc/net/tcp
""")
    worker, _, entries = result.partition("sockets")
    pid, tick = map(int, worker.split())
    return (pid, tick), set(entries.strip().splitlines())


def row(entries, ips):
    counts = [0]*len(ips)
    for item in entries:
        ip = ipaddress.IPv4Address(bytes.fromhex(item.split()[1][:8])[::-1])
        counts[ips.index(str(ip))] += 1
    return counts


def snapshot(stage, n, columns, driver=True, original=None):
    ready = b.pods("stream", True)
    ips = [ready[f"stream-{i}"] for i in range(columns)]
    def sample():
        with ThreadPoolExecutor(10) as pool:
            outbound = [pool.submit(read_gate, gate) for gate in GATES]
            inbound = [pool.submit(b.counts, gate) for gate in GATES]
            streams = [pool.submit(b.counts, f"stream-{i}") for i in range(columns)]
            statuses = [f.result() for f in outbound]
            matrix = [row(socks, ips) for _, socks in statuses]
            if sum(totals(matrix)) != n or [sum(r) for r in matrix] != [f.result() for f in inbound]:
                return None
            try:
                if totals(matrix) != [f.result() for f in streams]:
                    return None
            except ValueError:
                return None
            return matrix, statuses
    matrix, statuses = b.until(sample, 15)
    record = dict(stage=stage, matrix=matrix, workers=[list(w) for w,_ in statuses],
                  utc=datetime.now(timezone.utc).isoformat(timespec="seconds"))
    if original:
        assert record["workers"] == [list(w) for w,_ in original]
        record["retained"] = sum(len(a[1] & z[1]) for a,z in zip(original, statuses))
        assert record["retained"] == 1000
    if driver:
        stats = b.stats(edge.POD)
        assert all(stats[k] == n for k in ("target","connected","subscribed","fresh")), stats
        assert not any(stats[k] for k in ("disconnects","reconnects","errors")), stats
        record["driver"] = stats
    print(stage, matrix, "合计", totals(matrix))
    return record, statuses


def scale_trial():
    b.target(1000, edge.POD)
    first, reference = snapshot("扩容前", 1000, 3)
    worker, ingress = edge.inspect_edge()
    assert len(ingress) == 1000
    start = time.monotonic()
    b.scale("stream", 4)
    # A short-lived group verifies all three pickers have used the fourth Pod.
    # A completed WS handshake with a live quote is stronger than a DNS answer.
    probes = 0
    while True:
        b.target(1012, edge.POD)
        probes += 12
        warm, _ = snapshot("探测新节点", 1012, 4, original=reference)
        b.target(1000, edge.POD)
        if all(r[3] for r in warm["matrix"]):
            break
        if time.monotonic()-start > 60:
            raise TimeoutError("三台 APISIX 未全部接入第四台 Stream")
        time.sleep(2)
    idle, _ = snapshot("已发现第四台", 1000, 4, original=reference)
    idle.update(probes=probes, probe_matrix=warm["matrix"])
    b.target(1200, edge.POD)
    last, _ = snapshot("新增 200 条", 1200, 4, original=reference)
    now, sockets = edge.inspect_edge()
    assert now == worker and len(sockets) == 1200 and ingress <= sockets
    last["ingress_retained"] = len(ingress & sockets)
    assert last["driver"]["acks"] - idle["driver"]["acks"] == 200
    assert last["driver"]["frames"] > idle["driver"]["frames"]
    delta = [[after-before for before,after in zip(old,new)]
             for old,new in zip(idle["matrix"],last["matrix"])]
    added = {"stage":"只看增量","matrix":delta}
    first["note"] = "入口 Nginx 固定三台 APISIX。每一行表示一台 APISIX 通过动态 DNS 发现三台 Stream 后建立的连接。"
    idle["note"] = f"只扩容 Stream。用 {probes} 条短时订阅验证三个入口都能选到新节点，退出探测后保留原来的 1,000 条连接。"
    last["note"] = f"原有 1,000 条连接仍在，1,200 个客户端均收到实时报价。新 Stream 接到 {totals(last['matrix'])[3]} 条。"
    added["note"] = "逐格用第 03 步减去第 02 步。这张表只显示新增的 200 条。APISIX 3.13.0 更新节点名单后保留旧连接，新建的选路器从头计数。"
    check_scale(first["matrix"], idle["matrix"], last["matrix"])
    return [first, idle, last, added]


@contextmanager
def clients(script="routes_clients.mjs", decode=int):
    """Pin a handful of local clients to chosen gateways without changing routing."""
    with ExitStack() as stack:
        ports = []
        for name in GATES:
            cmd = b.K + ["--request-timeout=0", "port-forward", "--address=127.0.0.1",
                         "pod/"+name, ":9080"]
            pf = stack.enter_context(subprocess.Popen(cmd, text=True, stdout=subprocess.PIPE))
            stack.callback(pf.terminate)
            line = pf.stdout.readline()
            match = re.search(r"127\.0\.0\.1:(\d+) -> 9080", line)
            if not match:
                raise RuntimeError("port-forward failed: "+line)
            ports.append(match[1])
        child = stack.enter_context(subprocess.Popen(
            ["node", str(b.ROOT/script), *ports],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True))
        stack.callback(child.terminate)

        def send(action, key, gate=None):
            child.stdin.write(json.dumps({"action":action, "id":key, "gate":gate})+"\n")
            child.stdin.flush()
            result = child.stdout.readline()
            if not result:
                raise RuntimeError("受控客户端意外退出")
            return decode(result)
        yield send


def witness():
    b.target(0, edge.POD)
    _, empty = snapshot("切换客户端", 0, 4, driver=False)
    ips = [ip for name, ip in sorted(b.pods("stream", True).items())]
    ids = {}
    with clients() as send:
        for i, gate in enumerate(GATES):
            prior = set()
            for j in range(4):
                key = 4*i+j
                send("open", key, i)
                worker, current = read_gate(gate)
                assert worker == empty[i][0] and len(current) == j+1 and prior < current
                stream = row(current-prior, ips).index(1)
                ids[i, stream] = key
                prior = current
        full, _ = snapshot("每格一条", 12, 4, driver=False)
        assert len(ids) == 12
        removed = {(0, 0), (1, 3), (2, 3)}
        for pair in sorted(removed):
            send("drop", ids[pair])
        before, held = snapshot("下一条去哪", 9, 4, driver=False)
        count = send("open", 12, 0)
        assert count == 10
        after, final = snapshot("实际选点", 10, 4, driver=False)
        assert all(a[1] <= z[1] for a,z in zip(held,final))
        assert full["workers"] == before["workers"] == after["workers"]
        check_witness(before["matrix"], after["matrix"])
        full["note"] = "上一组客户端已退出。固定 3 台 APISIX 和 4 台 Stream。分别向每台 APISIX 建立 4 条订阅，再主动关闭 3 条指定连接。"
        before["note"] = "下一条握手指定进入 apisix-0。只看第一行，stream-0 有 0 条。看列合计，stream-3 只有 1 条。先预测再揭晓。"
        after["note"] = "新连接落到 stream-0，全局连接数从 2 变成 3。全局最空的 stream-3 仍是 1 条。此处不涉及扩容或配置更新。"
        for key in [k for pair,k in ids.items() if pair not in removed] + [12]:
            send("drop", key)
    snapshot("客户端已退出", 0, 4, driver=False)
    return [full, before, after]


def save(stages):
    from ws_routes_report import render
    out = b.ROOT/"latest"
    out.mkdir(exist_ok=True)
    (out/"routes.json").write_text(json.dumps(stages, ensure_ascii=False, indent=2)+"\n")
    (out/"routes.html").write_text(render(stages))


if __name__ == "__main__":
    if not __debug__ or sys.argv[1:] != ["run"]:
        raise SystemExit("python3 -B routes_trial.py run")
    with sandbox():
        stages = scale_trial()
        stages.extend(witness())
    save(stages)
