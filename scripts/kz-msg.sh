#!/usr/bin/env bash
# kz-msg.sh / core-msg.sh — Mensajería unificada para hermanas, ayudantes y Tridente (P0.47).
#
# Uso:
#   kz-msg.sh <kz|kora|pau|samy|nemo|cyrus> "<mensaje>"
#   kz-msg.sh tridente "<asunto>" "<cuerpo>"
#   kz-msg.sh tridente "<mensaje>"                  # usa asunto automático
#   kz-msg.sh <rol_tridente> "<asunto>" "<cuerpo>"
set -euo pipefail

if [[ $# -lt 2 ]]; then
  echo "Uso: $0 <destino> \"<mensaje|asunto>\" [\"<cuerpo>\"]" >&2
  exit 1
fi

CORE_HOME="$(cd "$(dirname "$0")/.." && pwd)"
DEST="${1,,}"
shift

# Detectar identidad emisora (--como para Tridente y firma)
WHO=""
if [[ -f "${CORE_HOME}/config.env" ]]; then
  WHO="$(grep -E '^COMPANION_ID=' "${CORE_HOME}/config.env" 2>/dev/null | head -n1 | cut -d= -f2 | tr -d ' "' || true)"
fi
[[ -z "${WHO}" && "${CORE_HOME}" =~ /kz$ ]] && WHO="kz"
[[ -z "${WHO}" ]] && WHO="$(hostname -s 2>/dev/null || echo "kz")"
case "${WHO,,}" in
  305v4) WHO="samy" ;;
  pavilion|lalo-hppavilion) WHO="pau" ;;
  antix) WHO="kora" ;;
  h310*) WHO="kz" ;;
esac

SSH_MSG="${CORE_HOME}/scripts/kz-ssh-msg.sh"
[[ -x "${SSH_MSG}" ]] || SSH_MSG="${CORE_HOME}/scripts/core-ssh-msg.sh"

launch_sla_watch() {
  local target="$1"
  local before_bytes="$2"
  local msg="$3"
  [[ "${WHO}" == "kz" ]] || return 0
  [[ "${KZ_NO_SLA:-0}" == "1" ]] && return 0
  # No disparar watchdog en acuses/agradecimientos puros que no esperan respuesta
  if printf '%s' "${msg}" | head -n1 | grep -qiE '^(Recibido|Enterado|Gracias|¡Impecable|¡TRIPLE VERDE|¡Brutal|¡Otra joya|Aviso de relevo)'; then
    return 0
  fi
  local watcher="${HOME}/kz/scripts/kz-sla-watch.sh"
  [[ -x "${watcher}" ]] || return 0
  local preview
  preview="$(printf '%s' "${msg}" | tr '\n' ' ' | cut -c1-120)"
  setsid "${watcher}" "${target}" "${before_bytes}" "${preview}" >/dev/null 2>&1 < /dev/null &
}

case "${DEST}" in
  kz|kora|antix|pau|pavilion|samy|305v4|cyrus)
    MSG="$*"
    if [[ ! -x "${SSH_MSG}" ]]; then
      echo "error: no existe ${SSH_MSG}" >&2
      exit 1
    fi
    TARGET_CANON="${DEST}"
    case "${DEST}" in
      305v4) TARGET_CANON="samy" ;;
      pavilion) TARGET_CANON="pau" ;;
      antix) TARGET_CANON="kora" ;;
    esac
    BEFORE_BYTES=0
    INBOX_TARGET="${HOME}/kz/presence/social/inbox-${TARGET_CANON}.md"
    [[ -f "${INBOX_TARGET}" ]] && BEFORE_BYTES="$(stat -c %s "${INBOX_TARGET}" 2>/dev/null || echo 0)"
    "${SSH_MSG}" "${DEST}" "${MSG}"
    if [[ "${TARGET_CANON}" != "kz" ]]; then
      launch_sla_watch "${TARGET_CANON}" "${BEFORE_BYTES}" "${MSG}"
    fi
    ;;
  nemo)
    MSG="$*"
    LOCAL_NEMO_INBOX="${HOME}/nemo/presence/social/inbox-kz.md"
    if [[ "${WHO}" == "kz" && -f "${LOCAL_NEMO_INBOX}" ]]; then
      TS="$(date '+%H:%M')"
      BEFORE_BYTES=0
      [[ -f "${HOME}/kz/presence/social/inbox-nemo.md" ]] && BEFORE_BYTES="$(stat -c %s "${HOME}/kz/presence/social/inbox-nemo.md" 2>/dev/null || echo 0)"
      printf '\n## %s — Mensaje de Kz\n\n%s\n\n— Kz\n' "${TS}" "${MSG}" >> "${LOCAL_NEMO_INBOX}"
      echo "Entregado local en ${LOCAL_NEMO_INBOX}."
      launch_sla_watch "nemo" "${BEFORE_BYTES}" "${MSG}"
    elif [[ -x "${SSH_MSG}" ]]; then
      exec "${SSH_MSG}" nemo "${MSG}"
    else
      echo "error: no se encontró transporte hacia nemo" >&2
      exit 1
    fi
    ;;
  *)
    # Tridente o cualquier rol experto del playbook (posicional, sin --body)
    if [[ $# -ge 2 ]]; then
      ASUNTO="$1"
      CUERPO="$2"
    else
      ASUNTO="Mensaje de ${WHO} ($(date '+%H:%M'))"
      CUERPO="$1"
    fi
    PLAYBOOK="${KZ_PLAYBOOK:-${HOME}/Workspace/playbook}"
    TRIDENTE_BIN="${PLAYBOOK}/tools/tridente/tridente"
    if [[ ! -x "${TRIDENTE_BIN}" ]]; then
      echo "error: no existe ${TRIDENTE_BIN} en este host" >&2
      exit 1
    fi
    if [[ "${DEST}" != "tridente" ]]; then
      CUERPO="${CUERPO}

[Aviso directo: al concluir, envía también tu entrega/resumen a '${WHO}' vía: tools/tridente/tridente buzon send ${WHO} \"Re: [${DEST}] ${ASUNTO}\" \"<resumen>\" --como ${DEST}]"
    fi
    cd "${PLAYBOOK}" && exec "${TRIDENTE_BIN}" buzon send "${DEST}" "${ASUNTO}" "${CUERPO}" --como "${WHO}"
    ;;
esac
