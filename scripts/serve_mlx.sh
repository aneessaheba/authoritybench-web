#!/usr/bin/env bash
# Serve one MLX model on Apple Silicon:  scripts/serve_mlx.sh llama31_8b_q4_mlx
# NOT YET RUN in this project; check `mlx_lm.server --help` for the installed version.
set -euo pipefail
NAME="${1:?model name from configs/models.yaml}"
MODEL_ID="$(python - "$NAME" <<'PY'
import sys, yaml
print(yaml.safe_load(open("configs/models.yaml"))[sys.argv[1]]["model"])
PY
)"
exec mlx_lm.server --model "$MODEL_ID" --host 127.0.0.1 --port 8080
