#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$ROOT"

fail() {
    echo "Install failed: $*" >&2
    exit 1
}

command -v docker >/dev/null 2>&1 || fail "Docker Engine is required."
docker compose version >/dev/null 2>&1 || fail "Docker Compose v2 is required."
docker info >/dev/null 2>&1 || fail "Docker is not running."

if [[ ! -f .env ]]; then
    umask 077
    cp .env.example .env
fi

if ! grep -Eq '^APP_SECRET_KEY=.+$' .env || grep -Eq '^APP_SECRET_KEY=replace-me-before-running$' .env; then
    secret="$(od -An -N48 -tx1 /dev/urandom | tr -d ' \n')"
    if grep -q '^APP_SECRET_KEY=' .env; then
        sed -i "s|^APP_SECRET_KEY=.*|APP_SECRET_KEY=$secret|" .env
    else
        printf 'APP_SECRET_KEY=%s\n' "$secret" >> .env
    fi
fi
chmod 600 .env

echo "Building the application container..."
docker compose build
echo "Checking that the worker can access the NVIDIA GPU..."
docker compose run --rm --no-deps worker python -c \
    'import ftfy, torch; assert torch.cuda.is_available(), "CUDA is not available in Docker"; print(torch.cuda.get_device_name(0)); print("Diffusers text-cleaning dependency is installed.")' \
    || fail "GPU access failed. Install NVIDIA Container Toolkit and verify `docker run --rm --gpus all nvidia/cuda:12.8.0-base-ubuntu24.04 nvidia-smi`."

echo "Downloading the default Wan 2.1 text-to-video model (first run may take a while)..."
docker compose run --rm model-init

ollama_model="$(sed -n 's/^OLLAMA_MODEL=//p' .env | tail -n 1)"
ollama_model="${ollama_model:-llama3.2:3b}"
echo "Starting Ollama and preparing $ollama_model for prompt-to-script..."
docker compose up -d --wait ollama
"$ROOT/scripts/ollama-model.sh" "$ollama_model"
docker compose stop ollama

echo
echo "Install complete. Start the app with ./start.sh"
