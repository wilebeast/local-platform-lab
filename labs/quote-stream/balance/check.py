"""Check public results of the dedicated WebSocket exercise."""
import json
import sys

def check(state, wanted, apis, streams):
    client = state["driver"]
    assert len(state["apisix"]) == apis and len(state["stream"]) == streams, state
    for key in ("target", "connected", "subscribed", "fresh"):
        assert client[key] == wanted, (key, client)
    assert sum(state["apisix"].values()) == sum(state["stream"].values()) == wanted, state
    assert state["upstreams"] == streams, state

if __name__ == "__main__":
    sample = json.load(sys.stdin)
    check(sample, 10, 2, 3)
    print("10 个客户端均已订阅并收到报价，两层观测总数一致")

def check_expand(before, after):
    for layer in ("apisix", "stream"):
        for pod, count in before[layer].items():
            assert after[layer][pod] == count, (pod, count, after)
        new = set(after[layer])-set(before[layer])
        assert len(new)==1 and after[layer][new.pop()]==0, after
    assert before["driver"]["disconnects"]==after["driver"]["disconnects"]

def check_recovery(before, after, layer, pod, graceful):
    old, new = before["driver"],after["driver"]
    affected = before[layer][pod]
    assert affected>0
    assert new["disconnects"] - old["disconnects"] == affected, (affected,old,new)
    assert new["reconnects"] - old["reconnects"] == affected, (affected,old,new)
    assert new["acks"] - old["acks"] == affected, (affected,old,new)
    if graceful:
        assert new["close_1001"] - old["close_1001"] == affected
        assert after[layer][pod] == 0
        assert old["errors"] == new["errors"]
    else:
        assert new["errors"] > old["errors"]


def verify_distribution(samples):
    """An adopted third APISIX should receive all 200 incremental sockets."""
    assert len({(s["worker_pid"], s["worker_start_ticks"]) for s in samples}) == 1
    assert all(s["old_sockets_kept"] == 1000 for s in samples)
    assert "apisix-2" in samples[1]["probe_peers"]
    baseline, discovered, added = [row["apisix"] for row in samples]
    assert baseline == {"apisix-0": 500, "apisix-1": 500}, baseline
    assert discovered == {**baseline, "apisix-2": 0}, discovered
    assert added == {**baseline, "apisix-2": 200}, added
    for row, target in zip(samples, (1000, 1000, 1200)):
        driver = row["driver"]
        assert driver["acks"] == driver["fresh"] == target, driver
        assert not any(driver[k] for k in ("disconnects", "reconnects", "errors", "dial_errors")), driver
    assert samples[-1]["driver"]["frames"] > samples[0]["driver"]["frames"]
