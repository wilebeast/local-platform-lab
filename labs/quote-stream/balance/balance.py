"""Two independent layers of local WebSocket load balancing. Only for kind-stream-coach."""
import concurrent.futures as futures
import json
import os
from pathlib import Path
import subprocess
import sys
import time

NS = "stream-balance"
CONTEXT = "kind-stream-coach"
K = ["kubectl", "--kubeconfig", str(Path.home()/".kube/stream-coach.yaml"),
     "--context", CONTEXT, "-n", NS, "--request-timeout=15s"]
APISIX = "apache/apisix:3.13.0-debian"
NGINX = "nginx:1.29-alpine"
OWN = {"app.kubernetes.io/managed-by": "stream-coach-balance"}
ROOT = Path(__file__).resolve().parent

def k(*args, data=None):
    return subprocess.run(K+list(args), input=data, text=True, check=True,
                          stdout=subprocess.PIPE).stdout.strip()

def guard(bootstrap=False):
    url = k("config","view","--minify","-o","jsonpath={.clusters[0].cluster.server}")
    if not url.startswith("https://127.0.0.1:") or k("get","nodes","-o","name")!="node/stream-coach-control-plane":
        raise RuntimeError("Wrong cluster")
    info = k("get","ns",NS,"--ignore-not-found","-o","json")
    if not info and bootstrap:
        apply("Namespace",NS,{})
    elif not info or not OWN.items() <= json.loads(info)["metadata"]["labels"].items():
        raise RuntimeError("Missing or foreign lab namespace")

def apply(kind,name,body):
    doc={"apiVersion":"apps/v1" if kind=="StatefulSet" else "v1","kind":kind,
         "metadata":{"name":name,"labels":OWN},**body}
    k("apply","-f","-",data=json.dumps(doc))

def pods(component,ready=False):
    items=json.loads(k("get","pods","-l","app="+component,"-o","json"))["items"]
    return {p["metadata"]["name"]:p["status"]["podIP"] for p in items
            if "podIP" in p["status"] and not p["metadata"].get("deletionTimestamp")
            and (not ready or any(c["type"]=="Ready" and c["status"]=="True"
                                  for c in p["status"].get("conditions",[])))}

def until(fn,seconds=80):
    end=time.monotonic()+seconds
    while time.monotonic()<end:
        result=fn()
        if result:
            return result
        time.sleep(.6)
    raise TimeoutError(str(fn))

def wait(name,count):
    def settled():
        sts=json.loads(k("get","sts/"+name,"-o","json"))
        status=sts["status"]
        if (status.get("observedGeneration",0)<sts["metadata"]["generation"]
                or status.get("currentRevision")!=status.get("updateRevision")
                or status.get("readyReplicas",0)!=count):
            return False
        # A terminating Pod can keep its Quote stream open after becoming unready.
        items=json.loads(k("get","pods","-l","app="+name,"-o","json"))["items"]
        return len(items)==count and len(pods(name,True))==count
    until(settled,120)

def scale(name,count):
    k("scale","sts/"+name,"--replicas="+str(count))
    wait(name,count)

def deploy(name,count,image,port,*,config=None,cmd=None,env=None,probe=None):
    label={"app":name}
    cpu,mem={"edge":("400m",96),"apisix":("500m",192),"driver":("600m",192)}.get(name,("300m",96))
    check={"tcpSocket":{"port":port}} if not probe else {"httpGet":{"path":probe,"port":port}}
    container={"name":name,"image":image,"imagePullPolicy":"Never",
               "resources":{"requests":{"cpu":"20m","memory":"24Mi"},
                            "limits":{"cpu":cpu,"memory":str(mem)+"Mi"}},
               "securityContext":{"allowPrivilegeEscalation":False},
               "readinessProbe":{**check,"periodSeconds":2,"timeoutSeconds":1}}
    spec={"containers":[container],"terminationGracePeriodSeconds":3,"automountServiceAccountToken":False,"enableServiceLinks":False}
    if env:
        container["env"]=[dict(name=a,value=b) for a,b in env.items()]
    if config:
        spec["volumes"]=[{"name":"initial","configMap":{"name":name}}]
        container["volumeMounts"]=[{"name":"initial","mountPath":"/initial","readOnly":True}]
    if cmd:
        container["command"]=["sh","-ec",cmd]
    ports=[{"name":"main","port":port}]
    if name=="quote":
        ports.append({"name":"control","port":8081})
    apply("Service",name,{"spec":{"clusterIP":"None","selector":label,"ports":ports}})
    apply("StatefulSet",name,{"spec":{"replicas":count,"podManagementPolicy":"Parallel",
        "serviceName":name,"selector":{"matchLabels":label},
        "template":{"metadata":{"labels":label},"spec":spec}}})
    wait(name,count)

def apisix_files(backends):
    if not backends:
        raise RuntimeError("no Stream backends")
    nodes="".join(f'        "{ip}:8080": 1\n' for ip in backends.values())
    return {"config.yaml": """apisix:
  node_listen: 9080
nginx_config:
  worker_processes: 1
  http:
    enable_access_log: false
deployment:
  role: data_plane
  role_data_plane:
    config_provider: yaml
""", "apisix.yaml": """routes:
  - id: market
    uri: /v3/stream
    enable_websocket: true
    upstream:
      type: least_conn
      scheme: http
      timeout: {connect: 2, send: 60, read: 60}
      nodes:
"""+nodes+"#END\n"}

def edge_files(backends):
    if not backends:
        raise RuntimeError("no APISIX backends")
    nodes="".join(f"    server {ip}:9080 max_fails=1 fail_timeout=3s;\n" for ip in backends.values())
    return {"nginx.conf": edge_config(nodes)}

def edge_config(nodes, probe=""):
    return """worker_processes 1;
events { worker_connections 8192; }
http {
  access_log off;
  upstream apisix_nodes {
    zone apisix_nodes 128k;
    least_conn;
"""+nodes+"""  }
"""+probe+"""  server {
    listen 8080;
    location = /v3/stream {
      proxy_pass http://apisix_nodes;
      proxy_http_version 1.1;
      proxy_set_header Upgrade $http_upgrade;
      proxy_set_header Connection "upgrade";
      proxy_next_upstream error timeout http_502 http_503;
      proxy_connect_timeout 2s;
      proxy_read_timeout 75s;
    }
    location / { return 404; }
  }
}
"""

def refresh(name,exclude=()):
    nxt="stream" if name=="apisix" else "apisix"
    targets={n:ip for n,ip in pods(nxt,True).items() if n not in exclude}
    files=(apisix_files if name=="apisix" else edge_files)(targets)
    apply("ConfigMap",name,{"data":files})
    if name=="apisix":
        command="cd /usr/local/apisix/conf && cat > next.yaml && mv next.yaml apisix.yaml"
        contents=files["apisix.yaml"]
    else:
        command="cd /etc/nginx && cat > next.conf && nginx -t -c /etc/nginx/next.conf && mv next.conf nginx.conf && nginx -s reload"
        contents=files["nginx.conf"]
    for pod in pods(name,True):
        k("exec","-i",pod,"--","sh","-ec",command,data=contents)
    time.sleep(3 if name=="apisix" else 1)

def setup():
    if pods("driver") and stats()["target"]:
        raise RuntimeError("Stop active clients before changing the topology")
    quote=k("get","deployment/quote","-n","quote-stream-lab","-o","jsonpath={.spec.template.spec.containers[0].image}")
    if not quote.startswith("stream-lab/quote:"):
        raise RuntimeError("Use only the existing simulated quote source")
    deploy("quote",1,quote,50051)
    deploy("stream",3,os.environ["STREAM_IMAGE"],8080,env={"LAB_DRAIN":"1"},probe="/readyz")
    refresh("apisix")
    deploy("apisix",2,APISIX,9080,config=True,
           cmd="cp /initial/*.yaml /usr/local/apisix/conf/; exec /docker-entrypoint.sh docker-start",
           env={"APISIX_STAND_ALONE":"true"})
    refresh("edge")
    deploy("edge",1,NGINX,8080,config=True,
           cmd="""cp /initial/nginx.conf /etc/nginx/nginx.conf; exec nginx -g 'daemon off;'""")
    deploy("driver",1,os.environ["DRIVER_IMAGE"],8090)

def proxy(pod,port,path,post=False):
    url=f"/api/v1/namespaces/{NS}/pods/{pod}:{port}/proxy/{path}"
    if post:
        return k("create","--raw",url,"-f","-",data="{}")
    return k("get","--raw",url)

def stats(driver="driver-0"):
    return json.loads(proxy(driver,8090,"stats"))

def target(n, driver="driver-0"):
    if not 0<=n<=1500:
        raise ValueError(n)
    proxy(driver,8090,"target?n="+str(n),True)
    def converged():
        d=stats(driver)
        return d if all(d[key]==n for key in ("target","connected","subscribed","fresh")) else None
    return until(converged,50)

def counts(pod):
    if pod.startswith("apisix-"):
        # Only ESTABLISHED sockets coming into 9080, excluding the outgoing 8080 leg.
        return int(k("exec",pod,"--","awk",'$2 ~ /:2378$/ && $4=="01" {n++} END {print n+0}',
                     "/proc/net/tcp","/proc/net/tcp6"))
    d=json.loads(proxy(pod,8080,"lab/status"))
    if d["connections"]!=d["subscribers"]:
        raise ValueError("in-flight subscriptions")
    return d["subscribers"]

def capture(driver="driver-0"):
    with futures.ThreadPoolExecutor(10) as executor:
        api,stream=executor.map(pods,("apisix","stream"))
        d=executor.submit(stats,driver)
        q=executor.submit(proxy,"quote-0",8081,"lab/status")
        for layer in (api,stream):
            layer.update(zip(layer, executor.map(counts,layer)))
        return {"apisix":api,"stream":stream,"driver":d.result(),
                "upstreams":json.loads(q.result())["upstream_streams"]}

if __name__=="__main__":
    op=sys.argv[1]
    guard(op=="setup")
    if op=="setup":
        setup()
    elif op=="target":
        print(json.dumps(target(int(sys.argv[2]))))
    elif op=="status":
        print(json.dumps(capture()))
    elif op=="stats":
        print(json.dumps(stats()))
    else:
        raise SystemExit("setup | target N | status | stats")
