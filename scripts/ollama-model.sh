#!/usr/bin/env bash
set -euo pipefail

if [[ $# -ne 1 || -z "$1" ]]; then
    echo "Usage: scripts/ollama-model.sh MODEL_TAG" >&2
    exit 2
fi

model="$1"
if docker compose exec -T ollama ollama list | awk 'NR > 1 {print $1}' | grep -Fqx "$model"; then
    echo "Ollama model already installed: $model"
else
    echo "Downloading Ollama model: $model"
    docker compose exec -T ollama ollama pull "$model"
fi
