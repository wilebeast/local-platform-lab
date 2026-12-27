#!/usr/bin/env bash
# Build only the two temporary load nodes. Reuse the existing lab and its cached APISIX.
set -euo pipefail
cd "$(dirname "$0")"
export DOCKER_CONTEXT=colima-stream-coach KIND_EXPERIMENTAL_PROVIDER=docker
export KUBECONFIG="$HOME/.kube/stream-coach.yaml"
test -f "$KUBECONFIG"
python3 -B -c 'import balance; balance.guard()'
[[ "$(docker inspect -f '{{ index .Config.Labels "io.x-k8s.kind.cluster" }}' stream-coach-control-plane)" == stream-coach ]]
[[ "$(kubectl --context kind-stream-coach get node stream-coach-control-plane -o jsonpath='{.status.nodeInfo.architecture}')" == arm64 ]]
out="$PWD/.images/load"
mkdir -p "$out"
(cd loadstream && go test -race ./... && go vet ./... &&
  CGO_ENABLED=0 GOOS=linux GOARCH=arm64 go build -trimpath -ldflags='-s -w' -o "$out/loadstream" .)
tag=$(shasum -a 256 "$out/loadstream" | cut -c1-16)
image="stream-lab/balance-loadstream:$tag"
if ! docker image inspect "$image" >/dev/null 2>&1; then
    docker build --network=none --build-arg SERVICE=loadstream -t "$image" -f ../Dockerfile "$out"
fi
kind load docker-image "$image" --name stream-coach
python3 -B -u load_trial.py run "$image"
