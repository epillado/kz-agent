#!/usr/bin/env bash
# kz-sla-watch.sh — Watchdog SLA generalizado para toda la flota (P0.43).
# Cero tokens. Se lanza desacoplado desde kz-msg.sh para nemo, samy, cyrus, pau, kora.
#
# Uso:
#   kz-sla-watch.sh <destino> <before_bytes> "<preview>" [timeout_s]
#
# Comportamiento:
# - Un PID file independiente por destino (presence/sla-watch-<dest>.pid).
# - Para nemo: 120s -> auto-reping si core-wake-once.py vivo -> +60s (180s total).
# - Para samy/cyrus (default 480s) y pau/kora (default 300s):
#   * Vigila crecimiento de ~/kz/presence/social/inbox-<dest>.md cada 10s.
#   * Si la respuesta es un acuse intermedio ("Recibido", "Estoy cotejando",
#     "Sigo verificando", etc. sin dictamen final), renueva automáticamente una
#     segunda ventana esperando la entrega real.
#   * Al vencer el timeout en silencio: ejecuta diagnóstico SSH rápido (procesos
#     + últimas líneas tmux buscando usage limit/quota) y escribe alerta en
#     ~/kz/presence/social/inbox-watchdog.md para despertar a Kz automáticamente.
set -uo pipefail

RAW_DEST="${1:-}"
BEFORE_BYTES="${2:-0}"
PREVIEW="${3:-mensaje sin resumen}"
CUSTOM_TIMEOUT="${4:-${KZ_SLA_TIMEOUT:-}}"

case "${RAW_DEST,,}" in
  nemo)            DEST="nemo" ;;
  samy|305v4)      DEST="samy" ;;
  cyrus)           DEST="cyrus" ;;
  pau|pavilion)    DEST="pau" ;;
  kora|antix)      DEST="kora" ;;
  *)               exit 0 ;;
esac

INBOX_FILE="${HOME}/kz/presence/social/inbox-${DEST}.md"
WATCHDOG_INBOX="${HOME}/kz/presence/social/inbox-watchdog.md"
PIDFILE="${HOME}/kz/presence/sla-watch-${DEST}.pid"
SSH_KEY="${HOME}/.ssh/id_ed25519_h310mh20"

# Reemplazar watchdog anterior del MISMO destino (no toca otros destinos)
if [[ -f "${PIDFILE}" ]]; then
  OLD_PID="$(cat "${PIDFILE}" 2>/dev/null || true)"
  if [[ -n "${OLD_PID}" && "${OLD_PID}" != "$$" ]] && kill -0 "${OLD_PID}" 2>/dev/null; then
    kill "${OLD_PID}" 2>/dev/null || true
  fi
fi
echo "$$" > "${PIDFILE}"
trap '[[ "$(cat "${PIDFILE}" 2>/dev/null || true)" == "$$" ]] && rm -f "${PIDFILE}"' EXIT

current_bytes() {
  [[ -f "${INBOX_FILE}" ]] && stat -c %s "${INBOX_FILE}" 2>/dev/null || echo 0
}

replied() {
  local now_bytes
  now_bytes="$(current_bytes)"
  (( now_bytes > BEFORE_BYTES ))
}

is_intermediate_ack() {
  local from_bytes="$1"
  local now_bytes="$2"
  local delta=$(( now_bytes - from_bytes ))
  local snippet=""
  snippet="$(tail -c +"$((from_bytes + 1))" "${INBOX_FILE}" 2>/dev/null | head -c 1200 || true)"
  # Si ya trae veredicto/dictamen/entrega real, NO es acuse intermedio
  if printf '%s' "${snippet}" | grep -qiE '\b(VERDE|OBSERVACIONES|APROBADO|RECHAZADO|RETENER|dictamen P0\.28|\[M1\]|fusionado|desplegado)\b'; then
    return 1
  fi
  # Si es corto o anuncia trabajo en curso, sí es acuse intermedio
  if (( delta < 380 )) || printf '%s' "${snippet}" | grep -qiE '(Recibido|Enterado|Estoy cotejando|Sigo verificando|en curso|revisando|trabajando)'; then
    return 0
  fi
  return 1
}

resolve_ssh_ip() {
  case "${DEST}" in
    cyrus|pau)
      echo "100.89.240.89"
      ;;
    samy)
      for ip in 192.168.1.220 192.168.1.96 100.81.73.33; do
        if ssh -i "${SSH_KEY}" -o BatchMode=yes -o ConnectTimeout=2 "lalo@${ip}" "true" 2>/dev/null; then
          echo "${ip}"
          return 0
        fi
      done
      echo "192.168.1.220"
      ;;
    kora)
      for ip in 100.105.243.13 192.168.1.237 192.168.1.236; do
        if ssh -i "${SSH_KEY}" -o BatchMode=yes -o ConnectTimeout=2 "lalo@${ip}" "true" 2>/dev/null; then
          echo "${ip}"
          return 0
        fi
      done
      echo "100.105.243.13"
      ;;
  esac
}

diagnose_remote() {
  local ip
  ip="$(resolve_ssh_ip)"
  local tmux_target=""
  case "${DEST}" in
    samy)  tmux_target="samy" ;;
    cyrus) tmux_target="cyrus" ;;
    pau)   tmux_target="pau" ;;
    kora)  tmux_target="kora" ;;
  esac
  local out=""
  out="$(ssh -i "${SSH_KEY}" -o BatchMode=yes -o ConnectTimeout=4 "lalo@${ip}" "
    PROCS=\$(pgrep -af 'codex|claude|antigravity|gemini' 2>/dev/null | head -n 3 | tr '\n' ';' || true)
    TMUX_TAIL=\$(tmux capture-pane -t '${tmux_target}' -p -S -12 2>/dev/null | grep -iE 'usage limit|rate limit|quota|try again|error|failed|hit your|429' | tail -n 3 | tr '\n' ' ' || true)
    printf 'host=%s | procs=%s | alertas_tmux=%s' '${ip}' \"\${PROCS:-ninguno}\" \"\${TMUX_TAIL:-ninguna}\"
  " 2>/dev/null || echo "host=${ip} | ssh=INACCESIBLE")"
  printf '%s' "${out}"
}

# --- Rama dedicada a Nemo (120s auto-reping + 60s = 180s) ---
if [[ "${DEST}" == "nemo" ]]; then
  INBOX_KZ_NEMO="${HOME}/nemo/presence/social/inbox-kz.md"
  nemo_wake_alive() { pgrep -f '[c]ore-wake-once\.py' >/dev/null 2>&1; }

  for _ in $(seq 1 12); do
    sleep 10
    replied && exit 0
  done

  if nemo_wake_alive; then
    TS="$(date '+%H:%M')"
    printf '\n## %s — Auto-reping SLA (120s)\n\nEl mensaje anterior («%s») lleva 2 min sin acuse en inbox-nemo.md. Revisa tu inbox-kz.md y confirma estado.\n\n— Watchdog Kz\n' \
      "${TS}" "${PREVIEW}" >> "${INBOX_KZ_NEMO}" 2>/dev/null || true
    for _ in $(seq 1 6); do
      sleep 10
      replied && exit 0
    done
  fi

  WAKE_STATE="CAIDO"
  nemo_wake_alive && WAKE_STATE="VIVO (sin respuesta tras auto-reping 120s+60s)"
  CLAUDE_STATE="NO_CORRIENDO"
  pgrep -f 'claude --continue' >/dev/null 2>&1 && CLAUDE_STATE="CORRIENDO (posible prompt de permiso o turno trabado)"
  TS="$(date '+%F %H:%M')"
  mkdir -p "$(dirname "${WATCHDOG_INBOX}")"
  printf '\n## %s — [SLA_NEMO_TIMEOUT] Nemo sin reacción\n\n- **Mensaje sin acuse:** %s\n- **core-wake-once.py:** %s\n- **Proceso Claude:** %s\n- **Acción:** Revisar estado de Nemo y avisar a Lalo si requiere desbloqueo manual.\n\n— Watchdog Kz\n' \
    "${TS}" "${PREVIEW}" "${WAKE_STATE}" "${CLAUDE_STATE}" >> "${WATCHDOG_INBOX}"
  exit 0
fi

# --- Rama general para samy, cyrus, pau, kora ---
if [[ -n "${CUSTOM_TIMEOUT}" ]]; then
  TIMEOUT_S="${CUSTOM_TIMEOUT}"
else
  case "${DEST}" in
    samy|cyrus) TIMEOUT_S=480 ;;
    pau|kora)   TIMEOUT_S=300 ;;
  esac
fi

TICKS=$(( (TIMEOUT_S + 9) / 10 ))
PHASE="inicial"

wait_window() {
  local i
  for i in $(seq 1 "${TICKS}"); do
    sleep 10
    if replied; then
      return 0
    fi
  done
  return 1
}

if wait_window; then
  NOW_BYTES="$(current_bytes)"
  if is_intermediate_ack "${BEFORE_BYTES}" "${NOW_BYTES}"; then
    # Acuse intermedio recibido -> renovar 1 ventana esperando entregable final
    BEFORE_BYTES="${NOW_BYTES}"
    PHASE="post-acuse"
    if wait_window; then
      exit 0
    fi
  else
    exit 0
  fi
fi

# Timeout vencido -> diagnóstico SSH rápido + alerta en inbox-watchdog.md
DIAG="$(diagnose_remote)"
TS="$(date '+%F %H:%M')"
DEST_UP="${DEST^^}"
mkdir -p "$(dirname "${WATCHDOG_INBOX}")"
printf '\n## %s — [SLA_%s_TIMEOUT] %s sin respuesta (%ss, fase %s)\n\n- **Mensaje pendiente:** %s\n- **Diagnóstico remoto:** %s\n- **Acción:** Verificar cuota/proceso y relevar de inmediato (P0.34/P0.36) si corresponde.\n\n— Watchdog Kz\n' \
  "${TS}" "${DEST_UP}" "${DEST}" "${TIMEOUT_S}" "${PHASE}" "${PREVIEW}" "${DIAG}" >> "${WATCHDOG_INBOX}"
