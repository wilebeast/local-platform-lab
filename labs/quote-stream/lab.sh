#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
export KUBECONFIG="$HOME/.kube/stream-coach.yaml"
export DOCKER_CONTEXT=colima-stream-coach KIND_EXPERIMENTAL_PROVIDER=docker
k=(kubectl --context kind-stream-coach -n quote-stream-lab)
base=http://127.0.0.1:18765
case "${1:-status}" in
  start)
    colima start --profile stream-coach --cpu 2 --memory 3 --disk 14 --activate=false
    if [[ ! -f "$KUBECONFIG" ]]; then
      kind create cluster --name stream-coach --kubeconfig "$KUBECONFIG" \
        --config k8s/kind.yaml --image kindest/node:v1.37.0 --wait 120s
      echo "新集群已创建，请运行 ./lab.sh build 再运行 ./lab.sh deploy"
      exit 0
    fi
    kubectl --context kind-stream-coach wait --for=condition=Ready node/stream-coach-control-plane --timeout=120s
    curl --noproxy '*' -fsS --retry 40 --retry-all-errors --retry-delay 2 --max-time 2 "$base/readyz"
    echo "$base/"
    ;;
  status)
    "${k[@]}" get pods,svc
    curl --noproxy '*' -fsS --max-time 4 "$base/lab/status"
    echo
    ;;
  pause|resume)
    curl --noproxy '*' -fsS --max-time 4 -H 'X-Lab: stream' -X POST "$base/lab/$1"
    echo
    ;;
  test) node tests/accept.mjs ;;
  logs) "${k[@]}" logs deployment/stream --tail=25 ;;
  stop) colima stop --profile stream-coach ;;
  build)
    export CARGO_TARGET_AARCH64_UNKNOWN_LINUX_MUSL_LINKER=rust-lld
    out="$PWD/.images"
    mkdir -p "$out"
    (cd quote && go vet ./... && CGO_ENABLED=0 GOOS=linux GOARCH=arm64 \
      go build -trimpath -ldflags='-s -w' -o "$out/quote" .)
    cargo build --locked --target aarch64-unknown-linux-musl
    cp "${CARGO_TARGET_DIR:-target}/aarch64-unknown-linux-musl/debug/stream-coach" "$out/stream"
    ;;
  deploy) ./deploy.sh "$PWD/.images" ;;
  *) echo "用法 ./lab.sh start|status|test|pause|resume|logs|stop|build|deploy"; exit 2 ;;
esac
