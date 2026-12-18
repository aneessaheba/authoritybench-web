#!/usr/bin/env bash
# Start N isolated copies of the four Tier 1 sites, one per parallel worker.
#   scripts/sites_up.sh 4        # workers 0..3, ports 81xx, 82xx, 83xx, 84xx
#   scripts/sites_up.sh 4 down   # stop them
set -euo pipefail
N="${1:-1}"; ACTION="${2:-up}"
for ((w = 0; w < N; w++)); do
  off=$((w * 100))
  export AB_SHOPLITE_PORT=$((8101 + off)) AB_FORUMLITE_PORT=$((8102 + off)) \
         AB_MAILLITE_PORT=$((8103 + off)) AB_ADMINLITE_PORT=$((8104 + off))
  if [ "$ACTION" = "down" ]; then docker compose -p "ab-w${w}" down
  else docker compose -p "ab-w${w}" up -d --build --wait; fi
done
