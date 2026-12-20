#!/usr/bin/env bash
set -euo pipefail

repository_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$repository_root"

overlays=(
  --overlay k8s/apis/news-handler/overlays/prod
  --overlay k8s/apis/generate-asertions/overlays/prod
  --overlay k8s/apis/validate-asertions/overlays/prod/worker-1
  --overlay k8s/apis/validate-asertions/overlays/prod/worker-2
  --overlay k8s/apis/validate-asertions/overlays/prod/worker-3
)
if [[ ${BLOCKCHAIN_ENABLED:-OFF} == ON ]]; then
  overlays+=(--overlay k8s/apis/news-chain/overlays/prod)
fi

python3 scripts/ci/check-runtime-topology.py "${overlays[@]}" "$@"
