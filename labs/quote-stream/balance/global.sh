#!/usr/bin/env bash
# Build only the local scheduler. Reuse the existing lab and its cached APISIX.
set -euo pipefail
cd "$(dirname "$0")"
export DOCKER_CONTEXT=colima-stream-coach KIND_EXPERIMENTAL_PROVIDER=docker
export KUBECONFIG="$HOME/.kube/stream-coach.yaml"
test -f "$KUBECONFIG"
python3 -B -c 'import balance; balance.guard()'
[[ "$(docker inspect -f '{{ index .Config.Labels "io.x-k8s.kind.cluster" }}' stream-coach-control-plane)" == stream-coach ]]
[[ "$(kubectl --context kind-stream-coach get node stream-coach-control-plane -o jsonpath='{.status.nodeInfo.architecture}')" == arm64 ]]
out="$PWD/.images/global"
mkdir -p "$out"
(cd coordinator && go test -race ./... && go vet ./... &&
  CGO_ENABLED=0 GOOS=linux GOARCH=arm64 go build -trimpath -ldflags='-s -w' -o "$out/coordinator" .)
tag=$(shasum -a 256 "$out/coordinator" | cut -c1-16)
image="stream-lab/balance-coordinator:$tag"
if ! docker image inspect "$image" >/dev/null 2>&1; then
    docker build --network=none --build-arg SERVICE=coordinator -t "$image" -f ../Dockerfile "$out"
fi
kind load docker-image "$image" --name stream-coach
python3 -B -u global_trial.py run "$image"
