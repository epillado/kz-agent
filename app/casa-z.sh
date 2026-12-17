#!/usr/bin/env bash
# Launcher de Casa Z — interfaz web local dedicada en KDE (sin tocar la CLI de respaldo).
# Uso:
#   ~/kz/app/casa-z.sh start   # levanta servidor en 127.0.0.1:7777 y abre ventana app
#   ~/kz/app/casa-z.sh server  # solo levanta el servidor en background
#   ~/kz/app/casa-z.sh stop    # detiene el servidor
#   ~/kz/app/casa-z.sh status  # muestra estado
set -euo pipefail

APP_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PORT="${CASAZ_PORT:-7777}"
URL="http://127.0.0.1:${PORT}"
PID_FILE="/tmp/casa-z-${USER:-$(id -un)}.pid"
LOG_FILE="/tmp/casa-z-${USER:-$(id -un)}.log"

is_running() {
  [[ -f "$PID_FILE" ]] && kill -0 "$(cat "$PID_FILE")" 2>/dev/null
}

start_server() {
  if is_running; then
    echo "Casa Z ya corriendo (PID $(cat "$PID_FILE")) en ${URL}"
    return 0
  fi
  setsid python3 -u "${APP_DIR}/server.py" </dev/null >>"${LOG_FILE}" 2>&1 &
  echo $! > "${PID_FILE}"
  for _ in $(seq 1 20); do
    if curl -fsS "${URL}/api/state" >/dev/null 2>&1; then
      echo "Casa Z arriba (PID $(cat "$PID_FILE")) en ${URL}"
      return 0
    fi
    sleep 0.2
  done
  echo "ERROR: Casa Z no respondió en ${URL}. Revisa ${LOG_FILE}" >&2
  return 1
}

open_window() {
  if command -v google-chrome >/dev/null 2>&1; then
    setsid google-chrome --app="${URL}" --window-size=1380,860 </dev/null >/dev/null 2>&1 &
  elif command -v chromium >/dev/null 2>&1; then
    setsid chromium --app="${URL}" --window-size=1380,860 </dev/null >/dev/null 2>&1 &
  elif command -v xdg-open >/dev/null 2>&1; then
    setsid xdg-open "${URL}" </dev/null >/dev/null 2>&1 &
  else
    echo "Abre manualmente: ${URL}"
  fi
}

case "${1:-start}" in
  start)
    start_server
    open_window
    ;;
  server)
    start_server
    ;;
  stop)
    if is_running; then
      kill "$(cat "$PID_FILE")" 2>/dev/null || true
      rm -f "$PID_FILE"
      echo "Casa Z detenida."
    else
      echo "Casa Z no estaba corriendo."
    fi
    ;;
  status)
    if is_running; then
      TS_IP="$(tailscale ip -4 2>/dev/null | head -n1 || true)"
      echo "Casa Z ACTIVA (PID $(cat "$PID_FILE")) en ${URL}${TS_IP:+ | Tailscale: http://${TS_IP}:${PORT}}"
    else
      echo "Casa Z detenida."
    fi
    ;;
  restart)
    if is_running; then
      kill "$(cat "$PID_FILE")" 2>/dev/null || true
      rm -f "$PID_FILE"
      sleep 0.3
    fi
    pkill -f "python3.*${APP_DIR}/server\.py" 2>/dev/null || true
    sleep 0.2
    start_server
    ;;
  *)
    echo "Uso: $0 {start|server|stop|restart|status}" >&2
    exit 1
    ;;
esac
