#!/usr/bin/env bash
# Create the Ollama models used for the local pilot (run once; Ollama must be running).
# Each "ab-*" model is the stock model with a 16384-token context window, because
# Ollama's default window is much smaller and silently drops the start of long prompts.
set -euo pipefail
make_model() {  # name, base
  ollama pull "$2"
  printf 'FROM %s\nPARAMETER num_ctx 16384\n' "$2" | ollama create "$1" -f -
}
make_model ab-llama31-8b llama3.1:8b
make_model ab-qwen25-7b qwen2.5:7b
ollama list | grep '^ab-'
