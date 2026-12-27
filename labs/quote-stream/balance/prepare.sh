#!/bin/bash
# Rebuild only the isolated exercise on the Apple Silicon stream-coach VM.
set -euo pipefail
cd "$(dirname "$0")/.."
export DOCKER_CONTEXT=colima-stream-coach KIND_EXPERIMENTAL_PROVIDER=docker
export KUBECONFIG="$HOME/.kube/stream-coach.yaml"
test -f "$KUBECONFIG"
[[ "$(docker inspect -f '{{ index .Config.Labels "io.x-k8s.kind.cluster" }}' stream-coach-control-plane)" == stream-coach ]]
[[ "$(kubectl --context kind-stream-coach get node stream-coach-control-plane -o jsonpath='{.status.nodeInfo.architecture}')" == arm64 ]]
kubectl --context kind-stream-coach -n quote-stream-lab get deployment/quote >/dev/null
export CARGO_TARGET_AARCH64_UNKNOWN_LINUX_MUSL_LINKER=rust-lld
out="$PWD/balance/.images"
mkdir -p "$out"
(cd balance/driver && go test ./... && go vet ./... && CGO_ENABLED=0 GOOS=linux GOARCH=arm64 \
  go build -trimpath -ldflags='-s -w' -o "$out/driver" .)
cargo test --locked
cargo build --locked --target aarch64-unknown-linux-musl
cp "${CARGO_TARGET_DIR:-target}/aarch64-unknown-linux-musl/debug/stream-coach" "$out/stream"
for name in stream driver; do
    tag=$(shasum -a 256 "$out/$name" | cut -c1-16)
    image="stream-lab/balance-$name:$tag"
    if ! docker image inspect "$image" >/dev/null 2>&1; then
        docker build --network=none --build-arg SERVICE="$name" -t "$image" -f Dockerfile "$out"
    fi
    kind load docker-image "$image" --name stream-coach
    if [[ "$name" == stream ]]; then export STREAM_IMAGE="$image"; else export DRIVER_IMAGE="$image"; fi
done
for image in $(cd balance && python3 -B -c 'import balance; print(balance.APISIX,balance.NGINX)'); do
    docker image inspect "$image" >/dev/null 2>&1 || docker pull --platform linux/arm64 "$image"
    docker save --platform linux/arm64 "$image" | docker exec -i stream-coach-control-plane \
      ctr --namespace=k8s.io images import --platform linux/arm64 -
done
python3 -B balance/balance.py setup
python3 -B balance/balance.py status
