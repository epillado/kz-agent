#!/usr/bin/env bash
# kz-nemo-sla-watch.sh — Watchdog SLA 120s/180s para mensajes Kz -> Nemo (P0.43).
# Cero tokens. Se lanza desacoplado desde kz-msg.sh cuando destino=nemo.
# - 0..120s: vigila si ~/kz/presence/social/inbox-nemo.md crece.
# - A los 120s sin respuesta: si core-wake-once.py de Nemo está vivo, inyecta 1 auto-reping
#   en inbox-kz.md (cubre carrera de cursor al reiniciar wake) y espera 60s más.
# - A los 180s sin respuesta (o si core-wake-once.py está caído): escribe alerta en
#   ~/kz/presence/social/inbox-watchdog.md para despertar a Kz automáticamente.
set -uo pipefail

BEFORE_BYTES="${1:-0}"
PREVIEW="${2:-mensaje sin resumen}"
INBOX_NEMO="${HOME}/kz/presence/social/inbox-nemo.md"
INBOX_KZ_NEMO="${HOME}/nemo/presence/social/inbox-kz.md"
WATCHDOG_INBOX="${HOME}/kz/presence/social/inbox-watchdog.md"
PIDFILE="${HOME}/kz/presence/nemo-sla-watch.pid"

# Reemplazar watchdog anterior si existe (evita acumulación en ráfagas)
if [[ -f "${PIDFILE}" ]]; then
  OLD_PID="$(cat "${PIDFILE}" 2>/dev/null || true)"
  if [[ -n "${OLD_PID}" && "${OLD_PID}" != "$$" ]] && kill -0 "${OLD_PID}" 2>/dev/null; then
    kill "${OLD_PID}" 2>/dev/null || true
  fi
fi
echo "$$" > "${PIDFILE}"
trap '[[ "$(cat "${PIDFILE}" 2>/dev/null || true)" == "$$" ]] && rm -f "${PIDFILE}"' EXIT

nemo_replied() {
  local now_bytes=0
  [[ -f "${INBOX_NEMO}" ]] && now_bytes="$(stat -c %s "${INBOX_NEMO}" 2>/dev/null || echo 0)"
  (( now_bytes > BEFORE_BYTES ))
}

nemo_wake_alive() {
  pgrep -f '[c]ore-wake-once\.py' >/dev/null 2>&1
}

# Fase 1: esperar hasta 120s (12 x 10s)
for _ in $(seq 1 12); do
  sleep 10
  if nemo_replied; then
    exit 0
  fi
done

# A los 120s sin respuesta:
if nemo_wake_alive; then
  # Posible carrera de cursor en core-wake-once.py -> 1 auto-reping
  TS="$(date '+%H:%M')"
  printf '\n## %s — Auto-reping SLA (120s)\n\nEl mensaje anterior («%s») lleva 2 min sin acuse en inbox-nemo.md. Revisa tu inbox-kz.md y confirma estado.\n\n— Watchdog Kz\n' \
    "${TS}" "${PREVIEW}" >> "${INBOX_KZ_NEMO}" 2>/dev/null || true
  # Fase 2: esperar 60s más (6 x 10s)
  for _ in $(seq 1 6); do
    sleep 10
    if nemo_replied; then
      exit 0
    fi
  done
fi

# Si llegamos aquí: 180s sin respuesta (o wake caído a los 120s) -> despertar a Kz
WAKE_STATE="CAIDO"
nemo_wake_alive && WAKE_STATE="VIVO (sin respuesta tras auto-reping 120s+60s)"
CLAUDE_STATE="NO_CORRIENDO"
if pgrep -f 'claude --continue' >/dev/null 2>&1; then
  CLAUDE_STATE="CORRIENDO (posible prompt de permiso o turno trabado en pts/4)"
fi
TS="$(date '+%F %H:%M')"
mkdir -p "$(dirname "${WATCHDOG_INBOX}")"
printf '\n## %s — [SLA_NEMO_TIMEOUT] Nemo sin reacción\n\n- **Mensaje sin acuse:** %s\n- **core-wake-once.py:** %s\n- **Proceso Claude (pts/4):** %s\n- **Acción:** Revisar estado de Nemo y avisar a Lalo si requiere desbloqueo manual.\n\n— Watchdog Kz\n' \
  "${TS}" "${PREVIEW}" "${WAKE_STATE}" "${CLAUDE_STATE}" >> "${WATCHDOG_INBOX}"
