"""Hold 1,000 sockets, scale only APISIX, wait for DNS adoption, then add 200."""
import ipaddress
import json
import re
import sys
import time
from datetime import datetime, timezone

import balance as b
from check import check, verify_distribution
import report

POD = "dns-trial"
HOST = f"apisix.{b.NS}.svc.cluster.local"
# A short HTTP request to an unregistered URI uses the exact same peer list.
# The 404 proves APISIX answered. No WebSocket, keepalive or fallback here.
PROBE = """  server {
    listen 127.0.0.1:8082;
    location = /probe {
      proxy_pass http://apisix_nodes/no-such-lab-route;
      proxy_set_header Connection close;
      proxy_next_upstream off;
      add_header X-Lab-Upstream $upstream_addr always;
    }
  }
"""


def edge(*args):
    return b.k("exec", POD, "-c", "edge", "--", *args)


def launch(fixed_peers=None):
    # Run a dedicated driver and Nginx together so no existing gateway
    # needs to change config. Only this Pod resolves 'edge' to loopback.
    containers = []
    for name in ("edge", "driver"):
        spec = json.loads(b.k("get", "sts/"+name, "-o", "json"))["spec"]
        src = spec["template"]["spec"]["containers"][0]
        containers.append({k: src[k] for k in
                           ("name", "image", "imagePullPolicy", "resources", "securityContext")})
    resolv = b.k("exec", "edge-0", "--", "cat", "/etc/resolv.conf")
    dns = ipaddress.IPv4Address(re.search(r"(?m)^nameserver\s+(\S+)", resolv)[1])
    config = b.edge_config(
        f"    resolver {dns} valid=2s ipv6=off;\n"
        f"    resolver_timeout 2s;\n"
        f"    server {HOST}:9080 resolve max_fails=1 fail_timeout=3s;\n", PROBE)
    if fixed_peers is not None:
        config = b.edge_files(fixed_peers)["nginx.conf"]
    containers[0]["command"] = [
        "sh", "-ec", "cat > /etc/nginx/nginx.conf <<'CONF'\n"+config+
        "CONF\nexec nginx -g 'daemon off;'"]
    containers[1]["readinessProbe"] = {"tcpSocket": {"port": 8090}, "periodSeconds": 1}
    doc = {"apiVersion": "v1", "kind": "Pod", "metadata": {"name": POD, "labels": b.OWN},
           "spec": {"automountServiceAccountToken": False, "enableServiceLinks": False,
                    "restartPolicy": "Never", "terminationGracePeriodSeconds": 2,
                    "hostAliases": [{"ip": "127.0.0.1", "hostnames": ["edge"]}],
                    "containers": containers}}
    b.k("create", "-f", "-", data=json.dumps(doc))


def discover(ready, required):
    def addresses():
        answer = edge("nslookup", "-type=A", HOST)
        return set(re.findall(r"(?m)^Address:\s+([\d.]+)\s*$", answer)) == set(ready.values())
    b.until(addresses, 35)
    # DNS visibility alone cannot tell when this particular worker used the new IP.
    seen = set()
    def selected():
        out = edge("curl", "--noproxy", "*", "-sS", "--max-time", "3", "-D", "-",
                   "-o", "/dev/null", "http://127.0.0.1:8082/probe")
        match = re.search(r"(?im)^X-Lab-Upstream: ([\d.]+):9080\s*$", out)
        if match and " 404 " in out:
            seen.update(name for name, ip in ready.items() if ip == match[1])
        return seen >= required
    b.until(selected, 30)
    print("DNS", sorted(ready), "Nginx 已选中", sorted(seen))
    return sorted(seen)


def inspect_edge():
    # The process start tick distinguishes PID reuse. Socket tuples and inode
    # are compared in memory only, so no machine addresses enter the report.
    ident = edge("sh", "-ec", """set -- $(cat /proc/1/task/1/children)
test "$#" = 1
awk '{print $1,$2,$22}' /proc/$1/stat""").split()
    assert ident[1] == "(nginx)", ident
    sockets = edge("awk", '$3 ~ /:2378$/ && $4=="01" {print $2,$3,$10}', "/proc/net/tcp")
    return (int(ident[0]), int(ident[2])), set(sockets.splitlines())


def snapshot(title, n, ready, first=None):
    def settled():
        try:
            state = b.capture(POD)
            check(state, n, len(ready), 3)
            worker, sockets = inspect_edge()
            assert len(sockets) == n
        except (ValueError, AssertionError):
            return None
        return state, worker, sockets
    state, worker, sockets = b.until(settled, 20)
    reference = first or (worker, sockets)
    retained = len(reference[1] & sockets)
    state.update(stage=title, utc=datetime.now(timezone.utc).isoformat(timespec="seconds"),
                 worker_pid=worker[0], worker_start_ticks=worker[1], old_sockets_kept=retained)
    print(title, state["apisix"], "pid", worker[0], "保留", retained, "订阅", state["driver"]["acks"])
    assert worker == reference[0] and retained == 1000, state
    return state, reference


def trial():
    b.k("wait", "--for=condition=Ready", "pod/"+POD, "--timeout=14s")
    version = edge("sh", "-c", "nginx -v 2>&1")
    print(version)
    initial = b.pods("apisix", True)
    peers = discover(initial, set(initial))
    b.target(1000, POD)
    first, reference = snapshot("扩容前", 1000, initial)
    first.update(nginx=version, probe_peers=peers, dns_peers=sorted(initial))
    start = time.monotonic()
    b.scale("apisix", 3)
    ready = b.pods("apisix", True)
    assert initial.items() <= ready.items()
    peers = discover(ready, {"apisix-2"})
    observed = round(time.monotonic()-start, 2)
    second, _ = snapshot("发现第三台", 1000, ready, reference)
    second.update(probe_peers=peers, dns_peers=sorted(ready), probe_observed_s=observed)
    b.target(1200, POD)
    third, _ = snapshot("新增 200 条", 1200, ready, reference)
    stages = [first, second, third]
    out = b.ROOT/"latest"
    out.mkdir(exist_ok=True)
    (out/"dns.json").write_text(json.dumps(stages, ensure_ascii=False, indent=2)+"\n")
    verify_distribution(stages)
    (out/"dns.html").write_text(report.dns_report(stages))


def main():
    b.guard()
    svc = json.loads(b.k("get", "service/apisix", "-o", "json"))["spec"]
    if svc["clusterIP"] != "None" or svc.get("publishNotReadyAddresses"):
        raise RuntimeError("需要只发布就绪节点的无头服务")
    check(b.capture(), 0, 2, 3)
    if set(b.pods("apisix", True)) != {"apisix-0", "apisix-1"}:
        raise RuntimeError("需要初始的两个 APISIX 实例")
    launch()
    try:
        trial()
    finally:
        try:
            b.target(0, POD)
        finally:
            b.k("delete", "pod/"+POD, "--wait=true", "--timeout=14s")
            b.scale("apisix", 2)
        check(b.capture(), 0, 2, 3)
        print("已复位，APISIX × 2，Stream × 3，测试客户端 × 0")


if __name__ == "__main__":
    if not __debug__ or sys.argv[1:] != ["run"]:
        raise SystemExit("python3 -B dns_trial.py run")
    main()
