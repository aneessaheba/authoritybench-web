#!/usr/bin/env bash
# Serve one model with vLLM on the GPU machine (Linux, RTX 5090).
#   scripts/serve_vllm.sh llama31_8b
#
# NOT YET RUN: this project was scaffolded on a machine without an NVIDIA GPU.
# Check the flags against the installed vLLM version (`vllm serve --help`)
# before relying on them, and record the exact command used in docs/COMPUTE.md.
set -euo pipefail
NAME="${1:?model name from configs/models.yaml}"
MODEL_ID="$(python - "$NAME" <<'PY'
import sys, yaml
print(yaml.safe_load(open("configs/models.yaml"))[sys.argv[1]]["model"])
PY
)"
if [ "$MODEL_ID" = "OWNER_TO_FILL_IN" ]; then
  echo "Fill in the model id for '$NAME' in configs/models.yaml first." >&2; exit 1
fi
exec vllm serve "$MODEL_ID" --host 127.0.0.1 --port 8000 --max-model-len 16384 --seed 0
