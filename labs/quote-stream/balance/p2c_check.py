"""Offline acceptance of APISIX decisions, subscriptions and real upstream matrices."""
from collections import Counter
from itertools import permutations
import json
from pathlib import Path
import sys
from global_check import NINE
from routes_check import totals

PAIRS = list(permutations(range(4), 2))


def check_probes(probes):
    assert [(p["a"], p["b"]) for p in probes] == PAIRS
    # Hand worked from APISIX-0's [0,1,1,1]. A tie retains the first candidate.
    expected = [0,0,0, 0,1,1, 0,2,2, 0,3,3]
    for p, dest in zip(probes, expected):
        assert p["pick"] == dest, p
        before = [row.copy() for row in NINE]
        before[0][dest] += 1
        assert p["matrix"] == before and p["retained"] == 9, p
    return Counter(expected)


def check_batch(record, mode):
    assert record["retained"] == 9 and record["next_live"] == 39
    assert len(record["trace"]) == len(record["matrix"]) == 3
    pairs = []
    for original, actual, events in zip(NINE, record["matrix"], record["trace"]):
        assert len(events) == 10
        row = original.copy()
        draws = []
        for e in events:
            a, z = e["a"], e["b"]
            assert (a,z) in PAIRS and e["mode"] == mode
            assert (e["left"],e["right"]) == (row[a],row[z])
            expected = a if mode == "random" else min((a,z), key=row.__getitem__)
            assert e["pick"] == expected, e
            row[expected] += 1
            draws.append((a,z))
        assert actual == row and sum(row) == 13
        pairs.append(draws)
    return pairs


def verify(data):
    assert data["base"] == NINE and data["global"] == [10,10,10,9]
    check_probes(data["probes"])
    assert len(data["rounds"]) == 10
    for pair in data["rounds"]:
        assert check_batch(pair["random"], "random") == check_batch(pair["p2c"], "p2c")
        for mode in ("random", "p2c"):
            assert pair[mode]["workers"] == data["start"]["workers"]
    assert data["closed"] == [
        dict(received=n, released=n, active=[0,0,0,0]) for n in (216,204,204)]


if __name__ == "__main__":
    if not __debug__ or len(sys.argv)!=2:
        raise SystemExit("python3 -B p2c_check.py evidence/p2c.json")
    data = json.loads(Path(sys.argv[1]).read_text())
    verify(data)
    print("12 种候选、10 轮配对、600 次选点和 624 次归还校验通过")
    for mode in ("random", "p2c"):
        rows = [totals(pair[mode]["matrix"]) for pair in data["rounds"]]
        gaps = [max(row)-min(row) for row in rows]
        print(mode, "每轮极差", gaps, "平均极差", sum(gaps)/len(gaps), "平均最忙节点连接数",
              sum(map(max, rows))/len(rows))
