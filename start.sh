#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$ROOT"

if [[ ! -f .env ]] || grep -Eq '^APP_SECRET_KEY=(replace-me-before-running)?$' .env; then
    "$ROOT/install.sh"
else
    docker info >/dev/null 2>&1 || {
        echo "Docker is not running. Start Docker and try again." >&2
        exit 1
    }
fi

docker compose up -d --wait ollama
ollama_model="$(sed -n 's/^OLLAMA_MODEL=//p' .env | tail -n 1)"
ollama_model="${ollama_model:-llama3.2:3b}"
"$ROOT/scripts/ollama-model.sh" "$ollama_model"
docker compose up -d --wait
port="$(sed -n 's/^PORT=//p' .env | tail -n 1)"
port="${port:-8080}"
echo
echo "Local Video Generator is ready: http://localhost:${port}"
echo "View logs with: docker compose logs -f app worker"
echo "Stop the app with: docker compose down"
