"""Keep the clients connected across both scale-outs, a Pod loss and a controlled drain."""
from datetime import datetime, timezone
import json
import time
import sys

import balance as b
from check import check, check_expand, check_recovery
import report


def snapshot(name, note, n, apis, streams):
    # TCP and application counters are read independently, only save settled samples.
    def sample():
        try:
            state=b.capture()
            check(state,n,apis,streams)
        except (AssertionError,ValueError):
            return None
        return state
    state=b.until(sample,60 if n==0 else 20)
    state.update(stage=name,note=note,utc=datetime.now(timezone.utc).isoformat(timespec="seconds"))
    print(name, json.dumps(state,ensure_ascii=False),flush=True)
    return state


def pause(question):
    if sys.argv[1:] == ["step"]:
        input("\n"+question+"  先想一想，按回车继续。Ctrl+C 退出并复位。")


def expand():
    baseline=snapshot("保持 1000 条","从两台 APISIX、三台 Stream 起步。对比每层的柱高，同时核对近 4 秒有报价的订阅数。",1000,2,3)
    pause("如果只扩容，两台新 Pod 分别能接走多少条老连接？")
    b.scale("stream",4)
    b.refresh("apisix")
    b.scale("apisix",3)
    b.refresh("edge")
    enlarged=snapshot("只扩容","两层各增加一个 Pod，原连接保持。观察第四条上游行情流与新实例的客户端连接数。",1000,3,4)
    check_expand(baseline,enlarged)
    pause("现在新增 200 条。它们会全部落在新 Pod 上吗？")
    b.target(1200)
    added=snapshot("再接 200 条","Nginx 和每个 APISIX 各自选点。两层的最少连接计数相互独立。比较新 Pod 在两层各拿到了多少条。",1200,3,4)
    assert added["apisix"]["apisix-2"]>0 and added["stream"]["stream-3"]>0
    assert added["driver"]["disconnects"]==baseline["driver"]["disconnects"]
    return [baseline,enlarged,added]


def observe(before, expected, start, min_lost):
    # This is the first sampled recovery point, not a latency percentile.
    low=expected
    history=[]
    while time.monotonic()-start<60:
        d=b.stats()
        elapsed=round(time.monotonic()-start,2)
        low=min(low,d["fresh"])
        history.append([elapsed,d["fresh"],d["disconnects"]-before["driver"]["disconnects"]])
        if history[-1][2]>=min_lost and all(d[key]==expected for key in ("connected","subscribed","fresh")):
            return {"sample_min_fresh":low,"observed_recovery_s":elapsed,"samples":history}
        time.sleep(.20)
    raise RuntimeError(history[-5:])


def lose_proxy(before):
    name="apisix-0"
    uid=b.k("get","pod",name,"-o","jsonpath={.metadata.uid}")
    start=time.monotonic()
    b.k("delete","pod",name,"--wait=false","--grace-period=1")
    progress=observe(before,1200,start,before["apisix"][name])
    b.until(lambda: name in b.pods("apisix",True) and
            b.k("get","pod",name,"-o","jsonpath={.metadata.uid}")!=uid)
    b.refresh("edge")
    state=snapshot("代理中断后","删除实验 Pod apisix-0，客户端检测到连接中断后，退避重连并重新订阅。同名 Pod 已重建，旧连接不会自动回去。",1200,3,4)
    state.update(progress)
    check_recovery(before,state,"apisix",name,False)
    return state


def drain_stream(before):
    name="stream-0"
    b.refresh("apisix",exclude=[name])
    start=time.monotonic()
    b.proxy(name,8080,"lab/drain",True)
    # The first batch closing is not the end of a staggered drain.
    progress=observe(before,1200,start,before["stream"][name])
    state=snapshot("主动排空后","先从上游地址表摘掉 stream-0，再分 50 组发出关闭码 1001。该 Pod 仍运行，客户端已迁走，所以 Quote 仍有四条流。",1200,3,4)
    state.update(progress)
    check_recovery(before,state,"stream",name,True)
    return state


def control():
    # Control: same final replica counts, this time with no pre-existing connections.
    b.target(0)
    if "stream-0" not in b.pods("stream",True):
        b.k("delete","pod","stream-0","--grace-period=2","--wait=true","--timeout=12s")
    b.wait("stream",4)
    b.refresh("apisix")
    b.refresh("edge")
    b.target(1200)
    result=snapshot("同规模重新建连","作为对照，主动退出全部模拟客户端，恢复四台 Stream 后重新接入 1200 条。只在实验环境做全量重建。",1200,3,4)
    for layer in ("apisix","stream"):
        counts=result[layer].values()
        assert max(counts)-min(counts)<=0.05*1200/len(counts),result
    return result


def save(stages,root):
    root.mkdir(exist_ok=True)
    (root/"evidence.json").write_text(json.dumps(stages,ensure_ascii=False,indent=2)+"\n")
    (root/"report.html").write_text(report.render(stages))


def reset():
    """Release synthetic traffic and leave a usable 2 + 3 topology."""
    b.target(0)
    if "stream-0" not in b.pods("stream",True):
        b.k("delete","pod","stream-0","--ignore-not-found","--grace-period=2","--wait=true","--timeout=12s")
    b.scale("stream",3)
    b.refresh("apisix")
    b.scale("apisix",2)
    b.refresh("edge")
    b.until(lambda:len(b.pods("apisix"))==2 and len(b.pods("stream"))==3)
    return snapshot("已复位","无测试客户端。",0,2,3)


def main():
    b.guard()
    if b.stats()["target"]:
        raise SystemExit("已有模拟客户端，请先执行 python3 -B balance.py target 0")
    # Start with fresh cumulative counters, and never overwrite the reference report.
    reset()
    b.k("delete","pod","driver-0","--grace-period=2","--wait=true","--timeout=12s")
    b.wait("driver",1)
    try:
        b.target(10)
        snapshot("小流量验证","10 条连接均已收到报价。",10,2,3)
        b.target(1000)
        start=b.stats()
        time.sleep(5)
        stages=expand()
        assert stages[0]["driver"]["frames"]>start["frames"]
        assert stages[0]["driver"]["errors"]==0
        pause("即将删除 apisix-0。要恢复多少个客户端？只看 connected 足够吗？")
        stages.append(lose_proxy(stages[-1]))
        pause("即将分批排空 stream-0。预期异常数、1001 和订阅回执各增加多少？")
        stages.append(drain_stream(stages[-1]))
        pause("如果提前备齐 3 台 APISIX、4 台 Stream，再全新接入 1200 条，分布会怎样？")
        stages.append(control())
        save(stages,b.ROOT/"latest")
        pause("对照第三阶段的分布。下一步会关闭模拟客户端，恢复初始规模。")
    finally:
        reset()


if __name__=="__main__":
    if not __debug__:
        raise SystemExit("请开启 Python 断言运行验收")
    if len(sys.argv)==2 and sys.argv[1] in ("run","step"):
        try:
            main()
        except (EOFError, KeyboardInterrupt):
            raise SystemExit("演练已中断。若未显示已复位，请执行 python3 -B rehearse.py reset")
    elif len(sys.argv)==2 and sys.argv[1]=="reset":
        b.guard()
        reset()
    else:
        raise SystemExit("rehearse.py run | step | reset")
