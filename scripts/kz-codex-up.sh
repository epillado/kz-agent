#!/usr/bin/env bash
# Levanta/gestiona la sesión Codex + puente de buzón de esta hermana.
# Funciona tanto con systemd --user (h310, pavilion, 305v4) como sin systemd (antix).
#
# Uso:
#   <script> start-server   # levanta codex app-server en el socket propio
#   <script> tui            # abre Codex TUI conectado al app-server propio
#   <script> bind [TID]     # enlaza el hilo actual ($CODEX_THREAD_ID o TID) al puente y arranca el vigía
#   <script> stop           # detiene vigía + app-server
#   <script> status         # estado del socket, app-server y puente
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
CODEX_BIN="${CODEX_BIN:-$HOME/.local/bin/codex}"
if [[ -f "$ROOT/scripts/kz-codex-inbox.py" ]]; then
  BRIDGE="$ROOT/scripts/kz-codex-inbox.py"
  SISTER="${CODEX_BRIDGE_NAME:-kz}"
else
  BRIDGE="$ROOT/scripts/core-codex-inbox.py"
  case "$(hostname -s)" in
    *pavilion*) SISTER="${CODEX_BRIDGE_NAME:-pau}" ;;
    *antix*)    SISTER="${CODEX_BRIDGE_NAME:-kora}" ;;
    *305v4*)    SISTER="${CODEX_BRIDGE_NAME:-samy}" ;;
    *)          SISTER="${CODEX_BRIDGE_NAME:-companion}" ;;
  esac
fi

HAS_SYSTEMD=0
if command -v systemctl >/dev/null 2>&1 && systemctl --user status >/dev/null 2>&1; then
  HAS_SYSTEMD=1
fi

if (( HAS_SYSTEMD )) && [[ -n "${XDG_RUNTIME_DIR:-}" || -d "/run/user/$(id -u)" ]]; then
  RUN_DIR="${XDG_RUNTIME_DIR:-/run/user/$(id -u)}/${SISTER}"
else
  RUN_DIR="/tmp/${SISTER}-codex-${USER:-$(id -un)}"
fi
SOCK="${RUN_DIR}/codex.sock"
PID_DIR="${ROOT}/presence/inbox-bridge"
APP_SVC="${SISTER}-codex-app-server.service"
INBOX_SVC="${SISTER}-codex-inbox.service"

mkdir -p "$RUN_DIR" "$PID_DIR"
chmod 700 "$RUN_DIR" "$PID_DIR"

start_server() {
  if [[ ! -x "$CODEX_BIN" ]]; then
    echo "ERROR: no se encontró codex en $CODEX_BIN" >&2
    exit 1
  fi
  if (( HAS_SYSTEMD )) && systemctl --user list-unit-files "$APP_SVC" 2>/dev/null | grep -q "$APP_SVC"; then
    systemctl --user start "$APP_SVC"
  else
    if [[ -f "$PID_DIR/app-server.pid" ]] && kill -0 "$(cat "$PID_DIR/app-server.pid")" 2>/dev/null; then
      echo "app-server ya vivo (pid $(cat "$PID_DIR/app-server.pid"))"
    else
      rm -f "$SOCK"
      setsid "$CODEX_BIN" app-server --listen "unix://${SOCK}" </dev/null >>"$PID_DIR/app-server.log" 2>&1 &
      echo $! > "$PID_DIR/app-server.pid"
    fi
  fi
  for _ in $(seq 1 20); do
    [[ -S "$SOCK" ]] && break
    sleep 0.25
  done
  [[ -S "$SOCK" ]] || { echo "ERROR: no apareció socket $SOCK" >&2; exit 1; }
  echo "OK app-server: unix://${SOCK}"
}

start_inbox() {
  if (( HAS_SYSTEMD )) && systemctl --user list-unit-files "$INBOX_SVC" 2>/dev/null | grep -q "$INBOX_SVC"; then
    systemctl --user restart "$INBOX_SVC"
  else
    if [[ -f "$PID_DIR/inbox-bridge.pid" ]] && kill -0 "$(cat "$PID_DIR/inbox-bridge.pid")" 2>/dev/null; then
      kill "$(cat "$PID_DIR/inbox-bridge.pid")" 2>/dev/null || true
      sleep 0.5
    fi
    CODEX_BRIDGE_NAME="$SISTER" setsid python3 -u "$BRIDGE" watch </dev/null >>"$PID_DIR/inbox-bridge.log" 2>&1 &
    echo $! > "$PID_DIR/inbox-bridge.pid"
  fi
  echo "OK inbox-bridge activo para ${SISTER}."
}

cmd="${1:-status}"
case "$cmd" in
  start-server)
    start_server
    ;;
  tui)
    start_server
    cd "$ROOT"
    exec "$CODEX_BIN" --remote "unix://${SOCK}"
    ;;
  bind)
    shift || true
    tid="${1:-${CODEX_THREAD_ID:-}}"
    [[ -n "$tid" ]] || { echo "Uso: $0 bind <thread_id> (o con CODEX_THREAD_ID en env)" >&2; exit 1; }
    start_server
    CODEX_BRIDGE_NAME="$SISTER" python3 "$BRIDGE" bind --thread "$tid" --socket "$SOCK"
    start_inbox
    ;;
  stop)
    if (( HAS_SYSTEMD )) && systemctl --user list-unit-files "$APP_SVC" 2>/dev/null | grep -q "$APP_SVC"; then
      systemctl --user stop "$INBOX_SVC" "$APP_SVC" 2>/dev/null || true
    else
      for p in inbox-bridge.pid app-server.pid; do
        if [[ -f "$PID_DIR/$p" ]]; then
          kill "$(cat "$PID_DIR/$p")" 2>/dev/null || true
          rm -f "$PID_DIR/$p"
        fi
      done
    fi
    echo "Detenido (${SISTER})."
    ;;
  status)
    echo "sister=${SISTER} root=${ROOT} systemd=${HAS_SYSTEMD} sock=${SOCK}"
    [[ -S "$SOCK" ]] && echo "socket: PRESENTE" || echo "socket: ausente"
    if (( HAS_SYSTEMD )) && systemctl --user list-unit-files "$APP_SVC" 2>/dev/null | grep -q "$APP_SVC"; then
      systemctl --user is-active "$APP_SVC" "$INBOX_SVC" 2>/dev/null || true
    else
      for p in app-server.pid inbox-bridge.pid; do
        if [[ -f "$PID_DIR/$p" ]] && kill -0 "$(cat "$PID_DIR/$p")" 2>/dev/null; then
          echo "$p: VIVO ($(cat "$PID_DIR/$p"))"
        else
          echo "$p: detenido"
        fi
      done
    fi
    CODEX_BRIDGE_NAME="$SISTER" python3 "$BRIDGE" status 2>/dev/null || true
    ;;
  *)
    echo "Uso: $0 {start-server|tui|bind [thread_id]|stop|status}" >&2
    exit 1
    ;;
esac
