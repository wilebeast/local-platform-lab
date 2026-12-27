"""Replay application counter deltas, client observations and dispatch outcomes."""
import json
from math import isclose
from pathlib import Path
import sys


def rates(samples):
    before, after = samples[0], samples[-1]
    seconds = (after['at_ms'] - before['at_ms'])/1000
    assert seconds > 0
    def delta(field):
        assert after[field] >= before[field] >= 0, field
        return after[field] - before[field]
    assert delta('frames') * 512 == delta('bytes')
    assert delta('tx_bytes') >= delta('bytes') * .90
    return dict(seconds=seconds, fps=round(delta('frames')/seconds, 2),
                payload_kib=round(delta('bytes')/1024/seconds, 2),
                tx_kib=round(delta('tx_bytes')/1024/seconds, 2),
                cpu_m=round(delta('cpu_us')/1000/seconds, 2),
                queued=max(s['queued'] for s in samples), dropped=delta('dropped'))


def check_stage(stage):
    cases = {
        "base": ((3,3), (27,3)), "count": ((6,6), (39,15)),
        "work": ((3,9), (27,27)), "slow": ((3,4), (27,12)),
        "guard": ((4,4), (31,12)), "recover": ((3,3), (27,3)),
    }
    key = stage['key']
    connections, topics = cases[key]
    assert [row["connections"] for row in stage["nodes"]] == list(connections)
    assert [row["topics"] for row in stage["nodes"]] == list(topics)
    for i, node in enumerate(stage['nodes']):
        assert node['node'] == 'AB'[i] and node['seconds'] >= 2
        assert node['cpu_m'] >= 0 and node['tx_kib'] > 0
        if key in ('slow', 'guard') and i == 1:
            assert 32 <= node['queued'] <= 64 + (topics[i]-9) and node['dropped'] > 0, node
            assert 30 < node['fps'] < 80
        else:
            assert node['dropped'] == 0 and node['queued'] < 32, node
            assert abs(node['fps'] / (topics[i]*10) - 1) < .15, node
        assert abs(node['received_fps'] / node['fps'] - 1) < .2, node


def check_pick(snapshot, count):
    # Recompute the pre-handshake scores. The outcome metrics in stage.nodes
    # were collected later and must not be used to justify the earlier decision.
    costs = []
    for n in snapshot["loads"]:
        score = max(n["topics"]/60, n["fps"]/600, n["payload_kib"]/300,
                    n["tx_kib"]/600, n["cpu_m"]/300)
        assert isclose(score, n["score"])
        if n["queued"] >= 32 or n["dropped"] > 0:
            reason = "backlog"
        elif n["cpu_m"] >= 240:
            reason = "cpu"
        elif n["tx_kib"] >= 480:
            reason = "bandwidth"
        else:
            reason = "ok"
        assert reason == n["reason"]
        costs.append(score if reason == "ok" else float("inf"))
    pending = [0, 0]
    for _ in range(count):
        assert min(costs) < float("inf")
        pick = 0 if costs[0] <= costs[1] else 1
        pending[pick] += 1
        costs[pick] += 4/60
    assert pending == snapshot["pending"]


def verify(data):
    stages = data['stages']
    assert [s['key'] for s in stages] == ['base','count','work','slow','guard','recover']
    assert stages[0]['matrix'] == stages[5]['matrix'] == [[1,1]]*3
    assert stages[1]['matrix'] == [[2,2]]*3 and stages[2]['matrix'] == [[1,3]]*3
    for s in stages:
        check_stage(s)
        assert s['retained'] == (0 if s['key']=='base' else 6)
        assert [g['active'] for g in s['gates']] == s['matrix']
        start, stop = s['clients']
        for sample in (start, stop):
            observed = [[sum(c['gate']==i and c['node']==n for c in sample["clients"])
                         for n in "AB"] for i in range(3)]
            assert observed == s["matrix"]
        if s['key'] not in ('base', 'count'):
            for idx,g in enumerate(s['gates']):
                count = 2 if s['key']=='work' else int(idx==0 and s['key']!='recover')
                check_pick(g["snapshot"], count)
                if count:
                    slot = g["last_pick"] - 1
                    assert g["snapshot"]["pending"][slot] == count
                    assert s["matrix"][idx][slot] >= 1 + count
        dt = (stop['at_ms'] - start['at_ms']) / 1000
        prior = {c['id']:c['frames'] for c in start['clients']}
        for i, row in enumerate(s['nodes']):
            saved = rates([sample[i] for sample in s['samples']])
            assert all(row[key]==value for key,value in saved.items())
            group = [c for c in stop['clients'] if c['node'] == row['node']]
            assert sum(c['topics'] for c in group)==row['topics']
            assert len(group)==row['connections']
            assert all(c['frames'] > prior[c['id']] and c['bytes']==512*c['frames']
                       and c['seen']==c['topics'] for c in group)
            rx = sum(c['frames'] - prior[c['id']] for c in group)
            assert round(rx/dt,2) == row['received_fps']
    for g in stages[2]['gates']:
        a,b = g['snapshot']['loads']
        assert a['score'] > b['score'] and b['reason']=='ok'
        assert g['snapshot']['pending'] == [0,2]
    guard = stages[4]['gates'][0]
    a,b = guard['snapshot']['loads']
    assert b['topics'] < a['topics'] and b['reason']=='backlog' and a['reason']=='ok'
    assert guard['last_pick'] == 1
    assert stages[5]['gates'][0]['snapshot']['loads'][1]['reason']=='ok'
    final = data['final']
    assert data['stale_status']==503 and data['restored']=='B'
    assert sum(g['refused'] for g in final['gates'])==1
    assert sum(g['received'] for g in final['gates'])==21
    assert all(g['received']==g['released'] and g['active']==[0,0] for g in final['gates'])
    assert all(n['connections']==n['subscribers']==n['topics']==n['queued']==0 for n in final['nodes'])


if __name__ == "__main__":
    if not __debug__ or len(sys.argv)!=2:
        raise SystemExit("python3 -B load_check.py evidence/load.json")
    verify(json.loads(Path(sys.argv[1]).read_text()))
    print("6 个场景、21 次握手和归还、1 次过期拒绝、恢复及客户端收帧通过")
