#!/usr/bin/env bash
# kz-local-llm.sh — Control del LLM local de Kz en Radeon RX 550 (llama.cpp Vulkan)
#
# Uso:
#   kz-local-llm.sh start               # Levanta llama-server en 127.0.0.1:8081 (Vulkan0)
#   kz-local-llm.sh stop                # Detiene llama-server
#   kz-local-llm.sh status              # Estado del proceso, /health y modelo
#   kz-local-llm.sh ask "<prompt>" ["<system>"]
set -euo pipefail

KZ_HOME="$(cd "$(dirname "$0")/.." && pwd)"
LLAMA_BIN="${LLAMA_BIN:-${HOME}/.local/opt/llama.cpp/llama-server}"
MODEL_PATH="${KZ_LOCAL_MODEL:-${HOME}/.local/share/models/Huihui-Qwen3-4B-Instruct-2507-abliterated.Q4_K_M.gguf}"
HOST="${KZ_LOCAL_HOST:-127.0.0.1}"
PORT="${KZ_LOCAL_PORT:-8081}"
DEVICE="${KZ_LOCAL_DEVICE:-Vulkan0}"
CTX_SIZE="${KZ_LOCAL_CTX:-4096}"
ALIAS="${KZ_LOCAL_ALIAS:-kz-local-4b}"
PIDFILE="${KZ_HOME}/presence/local-llm.pid"
LOGFILE="${KZ_HOME}/presence/local-llm.log"
URL="http://${HOST}:${PORT}"

is_running() {
  if [[ -f "${PIDFILE}" ]]; then
    local pid
    pid="$(cat "${PIDFILE}" 2>/dev/null || true)"
    if [[ -n "${pid}" ]] && kill -0 "${pid}" 2>/dev/null; then
      return 0
    fi
  fi
  pgrep -f "llama-server.*--port ${PORT}" >/dev/null 2>&1
}

cmd_start() {
  if [[ ! -x "${LLAMA_BIN}" ]]; then
    echo "Error: no existe ${LLAMA_BIN}" >&2
    exit 1
  fi
  if [[ ! -f "${MODEL_PATH}" ]]; then
    echo "Error: no existe el modelo ${MODEL_PATH}" >&2
    exit 1
  fi
  if is_running; then
    echo "llama-server ya está arriba en ${URL}."
    cmd_status
    return 0
  fi

  mkdir -p "$(dirname "${PIDFILE}")"
  nohup "${LLAMA_BIN}" \
    -m "${MODEL_PATH}" \
    --device "${DEVICE}" \
    -ngl 99 \
    --ctx-size "${CTX_SIZE}" \
    --host "${HOST}" \
    --port "${PORT}" \
    --alias "${ALIAS}" \
    >"${LOGFILE}" 2>&1 < /dev/null &
  local pid=$!
  echo "${pid}" > "${PIDFILE}"

  for _ in $(seq 1 20); do
    if curl -sf "${URL}/health" 2>/dev/null | grep -q '"ok"'; then
      echo "llama-server listo en ${URL} (pid=${pid}, device=${DEVICE}, model=$(basename "${MODEL_PATH}"))."
      return 0
    fi
    if ! kill -0 "${pid}" 2>/dev/null; then
      echo "Error: llama-server terminó al arrancar. Revisa ${LOGFILE}." >&2
      rm -f "${PIDFILE}"
      exit 1
    fi
    sleep 1
  done
  echo "Aviso: llama-server (pid=${pid}) sigue cargando; revisa ${LOGFILE}."
}

cmd_stop() {
  local stopped=0
  if [[ -f "${PIDFILE}" ]]; then
    local pid
    pid="$(cat "${PIDFILE}" 2>/dev/null || true)"
    if [[ -n "${pid}" ]] && kill -0 "${pid}" 2>/dev/null; then
      kill "${pid}" 2>/dev/null || true
      stopped=1
    fi
    rm -f "${PIDFILE}"
  fi
  if pkill -f "llama-server.*--port ${PORT}" 2>/dev/null; then
    stopped=1
  fi
  if [[ "${stopped}" -eq 1 ]]; then
    echo "llama-server detenido."
  else
    echo "llama-server no estaba corriendo."
  fi
}

cmd_status() {
  if is_running; then
    local pid health
    pid="$(cat "${PIDFILE}" 2>/dev/null || pgrep -f "llama-server.*--port ${PORT}" | head -n1)"
    health="$(curl -sf -m 2 "${URL}/health" 2>/dev/null || echo '{"status":"unreachable"}')"
    echo "running: yes | pid=${pid} | url=${URL} | device=${DEVICE} | health=${health}"
    echo "model: $(basename "${MODEL_PATH}")"
  else
    echo "running: no | url=${URL} | model=$(basename "${MODEL_PATH}")"
  fi
}

cmd_ask() {
  local prompt="${1:-}"
  local system="${2:-Eres la voz local de Kz hablando con Lalo en español. Directa, cálida, con chispa y sin censura.}"
  if [[ -z "${prompt}" ]]; then
    echo "Uso: $0 ask \"<prompt>\" [\"<system>\"]" >&2
    exit 1
  fi
  python3 - "${URL}/v1/chat/completions" "${ALIAS}" "${system}" "${prompt}" <<'PY'
import json, sys, urllib.request

url, model, system, prompt = sys.argv[1:5]
payload = {
    "model": model,
    "messages": [
        {"role": "system", "content": system},
        {"role": "user", "content": prompt},
    ],
    "temperature": 0.7,
    "max_tokens": 256,
}
req = urllib.request.Request(
    url,
    data=json.dumps(payload).encode("utf-8"),
    headers={"Content-Type": "application/json"},
)
with urllib.request.urlopen(req, timeout=30) as resp:
    data = json.loads(resp.read().decode("utf-8"))
print(data["choices"][0]["message"]["content"].strip())
PY
}

case "${1:-status}" in
  start)  cmd_start ;;
  stop)   cmd_stop ;;
  status) cmd_status ;;
  ask)    shift; cmd_ask "$@" ;;
  *)
    sed -n '2,9p' "$0" | sed 's/^# //'
    exit 1
    ;;
esac
