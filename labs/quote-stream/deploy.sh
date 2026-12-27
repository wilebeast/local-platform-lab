#!/bin/bash
# Only imports two binaries into the local single-node stream-coach cluster.
set -euo pipefail
cd "$(dirname "$0")"
export DOCKER_CONTEXT=colima-stream-coach KIND_EXPERIMENTAL_PROVIDER=docker
export KUBECONFIG="$HOME/.kube/stream-coach.yaml"
k=(kubectl --context kind-stream-coach)
test -f "$KUBECONFIG"
[[ "$(docker inspect -f '{{ index .Config.Labels "io.x-k8s.kind.cluster" }}' stream-coach-control-plane)" == stream-coach ]]
[[ "$("${k[@]}" get nodes -o name)" == node/stream-coach-control-plane ]]
out="${1:?provide a directory containing only the Linux arm64 binaries quote and stream}"
test -x "$out/quote" && test -x "$out/stream"
publish() {
    local service="$1" tag="$2" image="stream-lab/$1:$2"
    if ! docker image inspect "$image" >/dev/null 2>&1; then
        docker build --network=none --build-arg SERVICE="$service" -t "$image" -f Dockerfile "$out"
    fi
    kind load docker-image "$image" --name stream-coach
}
quote=$(shasum -a 256 "$out/quote" | cut -c1-16)
stream=$(shasum -a 256 "$out/stream" | cut -c1-16)
publish quote "$quote"
publish stream "$stream"
sed -e "s/@QUOTE@/$quote/g" -e "s/@STREAM@/$stream/g" k8s/lab.tmpl.yaml | "${k[@]}" apply -f -
for component in quote stream; do
    "${k[@]}" -n quote-stream-lab rollout status "deployment/$component" --timeout=90s
done
"${k[@]}" -n quote-stream-lab get pods,services
# EndpointSlice updates may finish slightly after rollout status.
curl --noproxy '*' -fsS --retry 15 --retry-all-errors --retry-delay 1 --max-time 2 http://127.0.0.1:18765/readyz
echo "http://127.0.0.1:18765/"
