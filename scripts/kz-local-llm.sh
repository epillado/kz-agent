#!/usr/bin/env bash
# Levanta el LLM local de Kz en la Radeon RX 550 (Vulkan) si no está arriba. Uso: kz-local-llm.sh [start|status|stop]
set -euo pipefail
PORT=8081; BIN=~/llm/llama.cpp/build/bin/llama-server; MODEL=~/llm/models/Qwen3-4B-Instruct-2507-Q4_K_M.gguf
case "${1:-start}" in
  status) curl -sf 127.0.0.1:$PORT/health && echo || { echo down; exit 1; } ;;
  stop) pkill -f "llama-server.*--port $PORT" && echo stopped || echo "no corría" ;;
  start) curl -sf 127.0.0.1:$PORT/health >/dev/null && { echo "ya arriba"; exit 0; }
    GGML_VK_VISIBLE_DEVICES=0 setsid nohup "$BIN" -m "$MODEL" -ngl 99 -c 8192 --no-mmap --host 127.0.0.1 --port $PORT -np 1 --log-disable >/tmp/llm-server.log 2>&1 < /dev/null &
    for i in $(seq 30); do curl -sf 127.0.0.1:$PORT/health >/dev/null && { echo arriba; exit 0; }; sleep 2; done; echo "no levantó"; exit 1 ;;
esac
