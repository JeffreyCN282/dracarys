#!/bin/bash
set -e

echo "Dracarys is waking up..."

# Wait for Ollama to be ready (if using local LLM)
if [ "${LLM_PROVIDER:-ollama}" = "ollama" ]; then
    echo "Waiting for Ollama..."
    until curl -s http://ollama:11434/api/tags > /dev/null 2>&1; do
        sleep 2
    done

    # Pull default model if not present
    MODEL="${LLM_MODEL:-llama3.1:8b}"
    echo "Ensuring model $MODEL is available..."
    curl -s http://ollama:11434/api/pull -d "{\"name\": \"$MODEL\"}" > /dev/null
    echo "Model ready."
fi

echo "Dracarys is ready. Say the word."
exec python -m dracarys
