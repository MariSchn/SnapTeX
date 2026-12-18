#!/usr/bin/env bash
# Same as run_ollama.sh, but always with the model the benchmark in bench/
# picked, glm-ocr:q8_0, whatever .env says.
set -e

cd "$(dirname "$0")/.."
source .env

MODEL="${1:-glm-ocr:q8_0}"

if ! ollama list >/dev/null 2>&1; then
    ollama serve &
    until ollama list >/dev/null 2>&1; do sleep 1; done
fi

ollama pull "$MODEL"
MODEL_NAME="$MODEL" uv run main.py
