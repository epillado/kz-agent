#!/usr/bin/env bash
# Vigila bitácora, pizarra CP y piezas clave del playbook (solo lectura).
# Ante cambios: log + pending rico para que Kz comente (no un "se movió X" vacío).
#
# Uso:
#   kz-presence-watch.sh              # loop en foreground
#   kz-presence-watch.sh once         # un solo escaneo
#   kz-presence-watch.sh stop
#
# Env:
#   KZ_PLAYBOOK=…             override del path del playbook
#   KZ_PRESENCE_INTERVAL=45
#   KZ_PRESENCE_NUDGE=0|1     default 0 — el comentario personal lo manda el agente
#   KZ_PRESENCE_SOFT_PING=1   si 1 y NUDGE=0: beep suave sin popup genérico
#   KZ_PRESENCE_NUDGE_COOLDOWN=120
set -euo pipefail

KZ_HOME="$(cd "$(dirname "$0")/.." && pwd)"

# Playbook: env > ~/Workspace (todas las máquinas de Lalo) > mount legacy DatosLinux
if [[ -n "${KZ_PLAYBOOK:-}" ]]; then
  PLAYBOOK="${KZ_PLAYBOOK}"
elif [[ -d "${HOME}/Workspace/playbook" ]]; then
  PLAYBOOK="${HOME}/Workspace/playbook"
elif [[ -d "/mnt/DatosLinux/Workspace/playbook" ]]; then
  PLAYBOOK="/mnt/DatosLinux/Workspace/playbook"
else
  PLAYBOOK="${HOME}/Workspace/playbook"
fi

STATE_DIR="${KZ_HOME}/presence"
STATE_FILE="${STATE_DIR}/fingerprints.tsv"
EVENTS_LOG="${STATE_DIR}/events.log"
PENDING_FILE="${STATE_DIR}/pending.md"
PIDFILE="${STATE_DIR}/watch.pid"
# Epoch propio. NO reutilizar last_nudge.ts: kz-nudge escribe ISO ahí
# (2026-08-…) y bash $(()) lo lee como octal → “value too great for base”.
LAST_NUDGE_FILE="${STATE_DIR}/last_presence_nudge.epoch"

INTERVAL="${KZ_PRESENCE_INTERVAL:-15}"
NUDGE="${KZ_PRESENCE_NUDGE:-0}"
SOFT_PING="${KZ_PRESENCE_SOFT_PING:-0}"
COOLDOWN="${KZ_PRESENCE_NUDGE_COOLDOWN:-120}"

mkdir -p "${STATE_DIR}"
touch "${STATE_FILE}" "${EVENTS_LOG}"

# stop debe MATAR de verdad. trap INT/TERM sin exit se comía el SIGTERM
# y el script seguía el loop: «stopped pid N» con el proceso vivo (27/08 y 28/08).
_stop_watch() {
  local name="$1"
  local pidfile="$2"
  local pattern="$3"
  local pid="" i
  if [[ -f "${pidfile}" ]]; then
    pid="$(tr -cd '0-9' < "${pidfile}")"
  fi
  if [[ -n "${pid}" ]] && kill -0 "${pid}" 2>/dev/null; then
    kill -TERM "${pid}" 2>/dev/null || true
    i=0
    while kill -0 "${pid}" 2>/dev/null && (( i < 25 )); do
      sleep 0.2
      i=$((i + 1))
    done
    if kill -0 "${pid}" 2>/dev/null; then
      kill -KILL "${pid}" 2>/dev/null || true
      sleep 0.3
    fi
  elif [[ -n "${pid}" ]]; then
    echo "pidfile huérfano (${name} pid ${pid}); limpiando"
  fi
  rm -f "${pidfile}"
  # pgrep: el cierre no vale por el mensaje del script
  local leftover
  leftover="$(pgrep -f "${pattern}" || true)"
  leftover="$(printf '%s\n' "${leftover}" | grep -v "^$$$" | grep -v stop || true)"
  if [[ -n "${leftover}" ]]; then
    echo "error: ${name} SIGUE VIVO tras TERM+KILL: ${leftover}" >&2
    echo "no se acredita stop" >&2
    exit 1
  fi
  if [[ -n "${pid}" ]]; then
    echo "stopped ${name} pid ${pid} (pgrep ok)"
  else
    echo "no hay ${name} activo"
  fi
}

if [[ "${1:-}" == "stop" ]]; then
  _stop_watch "presence watch" "${PIDFILE}" 'kz-presence-watch.sh$'
  exit 0
fi

# Paths a vigilar (solo lectura). Objetivo: que Kz oiga al CP sin que Lalo
# re-cuente el día. No incluir .git, .claude, .grok ni basura de IDE.
watch_paths() {
  local day yesterday
  # Importante: %Y%m%d (sin guiones). Un bug viejo hacía (( 2026-08 )) y rompía el loop.
  day="$(date +%Y%m%d)"
  yesterday="$(date -d 'yesterday' +%Y%m%d 2>/dev/null || true)"

  # Núcleo estable
  echo "${PLAYBOOK}/TODO.md"
  echo "${PLAYBOOK}/Sessions/control_plane_session_state.md"
  echo "${PLAYBOOK}/Sessions/standard_session_state.md"

  # Bitácora del día (pluma CP) + ayer (cierres tardíos / handoff nocturno)
  echo "${PLAYBOOK}/Bit/${day}-Bitacora.md"
  if [[ -n "${yesterday}" ]]; then
    echo "${PLAYBOOK}/Bit/${yesterday}-Bitacora.md"
  fi

  # Daily oficiales del día (se crean/re-escriben en la mañana y a veces se corrigen)
  echo "${PLAYBOOK}/GOV-RTS-Control_Plane/Daily/${day}-reporte_daily-secon.md"
  echo "${PLAYBOOK}/GOV-RTS-Control_Plane/Daily/${day}-reporte_daily-redts.md"

  # Artefactos del día en SECON y PKM (glob acotado por fecha; nullglob = silencio si no hay)
  local f
  shopt -s nullglob
  for f in \
    "${PLAYBOOK}/SECON/${day}"-*.md \
    "${PLAYBOOK}/SECON/${day}"*.md \
    "${PLAYBOOK}/PKM/${day}"-*.md \
    "${PLAYBOOK}/PKM/${day}"*.md \
    "${PLAYBOOK}/PKM/"*buzon_rol_*.md \
    "${PLAYBOOK}/PKM/inbox-"*.md \
    "${STATE_DIR}/social/inbox-"*.md \
    "${STATE_DIR}/inbox/"*.md
  do
    echo "$f"
  done
  shopt -u nullglob
}

fingerprint() {
  local f="$1"
  if [[ ! -e "$f" ]]; then
    echo "MISSING"
    return
  fi
  local st hash
  st="$(stat -c '%Y:%s' "$f" 2>/dev/null || echo '?')"
  hash="$(sha256sum "$f" 2>/dev/null | cut -c1-12 || echo nohash)"
  echo "${st}:${hash}"
}

label_for() {
  local f="$1"
  case "$f" in
    *TODO.md) echo "TODO" ;;
    *control_plane_session_state.md) echo "pizarra-CP" ;;
    *standard_session_state.md) echo "pizarra-std" ;;
    *Bitacora.md) echo "bitácora" ;;
    *reporte_daily-secon.md) echo "daily-secon" ;;
    *reporte_daily-redts.md) echo "daily-redts" ;;
    */PKM/*buzon_rol_*) echo "buzón-rol" ;;
    */PKM/inbox-*|*/social/inbox-*|*/inbox/*) echo "buzón-hermanas" ;;
    */SECON/*) echo "secon" ;;
    */PKM/*) echo "pkm" ;;
    *) basename "$f" ;;
  esac
}

snippet_file() {
  local f="$1"
  local n="${2:-12}"
  if [[ ! -f "$f" ]]; then
    echo "(archivo ausente)"
    return
  fi
  # últimas n líneas no vacías preferibles; fallback tail simple
  tail -n "${n}" "$f" 2>/dev/null | sed 's/\t/  /g'
}

# write_pending: SOLO snippea los paths que realmente cambiaron (no todos los
# que comparten etiqueta). Bug 2026-08-12: label "bitácora" metía ayer+hoy y
# el snippet de ayer dominaba; CP/Kz leían el día anterior.
write_pending() {
  local -a paths=("$@")
  local -a labels=()
  local path label ts summary x u seen
  ts="$(date -Iseconds)"

  for path in "${paths[@]}"; do
    [[ -z "$path" ]] && continue
    label="$(label_for "$path")"
    seen=0
    for u in "${labels[@]+"${labels[@]}"}"; do
      [[ "$u" == "$label" ]] && seen=1 && break
    done
    (( seen == 0 )) && labels+=("$label")
  done
  summary="$(printf '%s, ' "${labels[@]+"${labels[@]}"}" | sed 's/, $//')"
  [[ -z "${summary}" ]] && summary="(sin etiqueta)"

  {
    echo "# Pending — atención de Kz"
    echo
    echo "- **cuando:** ${ts}"
    echo "- **qué se movió:** ${summary}"
    echo "- **paths:** $(printf '%s; ' "${paths[@]}" | sed 's/; $//')"
    echo "- **estado:** awaiting_kz_comment"
    echo
    echo "El agente debe: leer esto + archivos (solo lectura), **comentar en el chat** con voz de Kz,"
    echo "y mandar tray con \`kz-nudge.sh --say \"...\"\` o \`--terminal\` si el comentario no cabe."
    echo
    echo "---"
    echo

    # Preferir bitácora del día (nombre lexicográfico mayor = fecha más reciente)
    # sin reintroducir paths que no cambiaron.
    local -a ordered=()
    local -a bits=() others=()
    for path in "${paths[@]}"; do
      [[ -z "$path" ]] && continue
      if [[ "$path" == *Bitacora.md ]]; then
        bits+=("$path")
      else
        others+=("$path")
      fi
    done
    # sort bitácoras: hoy antes que ayer (basename descendente)
    if ((${#bits[@]} > 0)); then
      while IFS= read -r path; do
        [[ -n "$path" ]] && ordered+=("$path")
      done < <(printf '%s\n' "${bits[@]}" | sort -r)
    fi
    ordered+=("${others[@]+"${others[@]}"}")

    for path in "${ordered[@]+"${ordered[@]}"}"; do
      [[ -z "$path" ]] && continue
      # solo snip si el archivo existe y tiene contenido
      label="$(label_for "$path")"
      echo "## ${label}"
      echo
      echo \`"${path}"\`
      echo
      if [[ ! -f "$path" ]]; then
        echo '```'
        echo "(archivo ausente — path vigilado pero aún no creado)"
        echo '```'
        echo
        continue
      fi
      if [[ ! -s "$path" ]]; then
        echo '```'
        echo "(archivo vacío — 0 bytes)"
        echo '```'
        echo
        continue
      fi
      echo '```'
      case "$label" in
        bitácora) snippet_file "$path" 18 ;;
        pizarra-CP|pizarra-std) snippet_file "$path" 20 ;;
        daily-secon|daily-redts) snippet_file "$path" 16 ;;
        secon|pkm) snippet_file "$path" 12 ;;
        TODO) snippet_file "$path" 8 ;;
        *) snippet_file "$path" 10 ;;
      esac
      echo '```'
      echo
    done
  } >> "${PENDING_FILE}"

  # bandera simple para loops
  echo "${ts}" > "${STATE_DIR}/pending.ts"
  echo "${summary}" >> "${STATE_DIR}/pending_labels.txt"
  # copia de inspección (CP/debug) — no es la cola activa
  cp -f "${PENDING_FILE}" "${STATE_DIR}/pending.last.md" 2>/dev/null || true
}

read_presence_nudge_epoch() {
  local last=0
  if [[ -f "${LAST_NUDGE_FILE}" ]]; then
    last="$(tr -cd '0-9' < "${LAST_NUDGE_FILE}")"
    [[ -n "${last}" ]] || last=0
  fi
  printf '%s' "${last}"
}

maybe_generic_nudge() {
  # Solo si NUDGE=1 (modo legacy). Por defecto preferimos comentario del agente.
  local summary="$1"
  [[ "${NUDGE}" == "1" ]] || return 0
  local now last
  now="$(date +%s)"
  last="$(read_presence_nudge_epoch)"
  if (( now - last < COOLDOWN )); then
    return 0
  fi
  echo "${now}" > "${LAST_NUDGE_FILE}"
  "${KZ_HOME}/scripts/kz-nudge.sh" "Kz · playbook" "${summary} — voltea a Grok si quieres mi lectura"
}

maybe_soft_ping() {
  [[ "${SOFT_PING}" == "1" ]] || return 0
  [[ "${NUDGE}" == "1" ]] && return 0 # ya hubo notify completo
  local now last
  now="$(date +%s)"
  last="$(read_presence_nudge_epoch)"
  if (( now - last < COOLDOWN )); then
    return 0
  fi
  echo "${now}" > "${LAST_NUDGE_FILE}"
  # Un solo aviso: no "se movió X", sino pide la terminal donde Kz comenta
  "${KZ_HOME}/scripts/kz-nudge.sh" --soft --terminal \
    "Playbook en movimiento. Voltea a la terminal de Grok — te dejo mi comentario ahí (Kz)."
}

scan_once() {
  local -a changed_labels=()
  local -a changed_paths=()
  local tmp path fp old label
  tmp="$(mktemp)"

  while IFS= read -r path; do
    [[ -z "$path" ]] && continue
    fp="$(fingerprint "$path")"
    old="$(awk -v p="$path" -F'\t' '$1==p {print $2; exit}' "${STATE_FILE}" 2>/dev/null || true)"
    printf '%s\t%s\n' "$path" "$fp" >> "${tmp}"
    if [[ -z "$old" ]]; then
      continue
    fi
    if [[ "$old" != "$fp" ]]; then
      label="$(label_for "$path")"
      changed_labels+=("$label")
      changed_paths+=("$path")
      echo "$(date -Iseconds) CHANGE ${label} ${path}" >> "${EVENTS_LOG}"
      # Sincronía automática Bitácora (Tridente/minuta-ex) -> en_call en toda la formación
      if [[ "$path" == *"Bit/$(date +%Y%m%d)-Bitacora.md" && -f "$path" ]]; then
        last_meet="$(grep -iE 'reuni[oó]n|sesi[oó]n|daily|meet|teams' "$path" 2>/dev/null \
          | grep -viE 'Daily.*publicad|aviso de fin|sin reuni[oó]n|convoca|comparto la liga' \
          | tail -n 1 || true)"
        if [[ -n "$last_meet" ]]; then
          cur_call="$(grep -E '^\- \*\*en_call:\*\*' "${STATE_DIR}/context.md" 2>/dev/null | awk '{print $3}' || echo "no")"
          if echo "$last_meet" | grep -qiE '\[fin:[[:space:]]*[0-9]{2}:[0-9]{2}\]|concluida|terminada|cerrada|finalizada|fin de reuni'; then
            if [[ "$cur_call" != "no" ]]; then
              "${KZ_HOME}/scripts/kz-context.sh" call no --no-tridente "Bitácora cerró reunión: ${last_meet:0:90}" >/dev/null 2>&1 || true
            fi
          elif echo "$last_meet" | grep -qiE 'en curso|entra a la reuni|nos pasamos a reuni|inicia.*(reuni|sesi|daily)|en reuni[oó]n|en call'; then
            if [[ "$cur_call" != "yes" ]]; then
              "${KZ_HOME}/scripts/kz-context.sh" call yes --no-tridente "Bitácora abrió reunión: ${last_meet:0:90}" >/dev/null 2>&1 || true
            fi
          fi
        fi
      fi
    fi
  done < <(watch_paths | sort -u)

  mv -f "${tmp}" "${STATE_FILE}"

  if ((${#changed_labels[@]} > 0)); then
    # únicos labels (solo para línea CHANGED legible)
    local -a uniq=()
    local x u seen
    for x in "${changed_labels[@]}"; do
      seen=0
      for u in "${uniq[@]+"${uniq[@]}"}"; do
        [[ "$u" == "$x" ]] && seen=1 && break
      done
      (( seen == 0 )) && uniq+=("$x")
    done
    # Snippet SOLO de paths que cambiaron (no todos los de la misma etiqueta)
    write_pending "${changed_paths[@]}"
    local summary
    summary="$(printf '%s, ' "${uniq[@]}" | sed 's/, $//')"
    # Línea para monitor/agente (despierta a Kz)
    echo "CHANGED: ${summary}"
    maybe_generic_nudge "Movimiento en: ${summary}"
    maybe_soft_ping
    return 0
  fi
  echo "OK: sin cambios"
  return 0
}

if [[ "${1:-}" == "once" ]]; then
  scan_once
  exit 0
fi

if [[ -f "${PIDFILE}" ]]; then
  old="$(cat "${PIDFILE}")"
  if kill -0 "${old}" 2>/dev/null; then
    echo "error: ya corre presence watch (pid ${old}). stop primero." >&2
    exit 1
  fi
  rm -f "${PIDFILE}"
fi

echo $$ > "${PIDFILE}"
cleanup() { rm -f "${PIDFILE}"; }
trap cleanup EXIT
trap 'cleanup; exit 143' TERM
trap 'cleanup; exit 130' INT

NUDGE_SAVE="${NUDGE}"
SOFT_SAVE="${SOFT_PING}"
NUDGE=0
SOFT_PING=0
scan_once >/dev/null
NUDGE="${NUDGE_SAVE}"
SOFT_PING="${SOFT_SAVE}"

echo "$(date -Iseconds) presence watch start interval=${INTERVAL}s nudge=${NUDGE} soft_ping=${SOFT_PING}" >> "${EVENTS_LOG}"
# pid a stderr: el monitor solo debe despertar con líneas CHANGED:
echo "presence watch pid $$ (interval ${INTERVAL}s). stop: $0 stop" >&2

while true; do
  sleep "${INTERVAL}"
  # Capturar todo el stdout: si hay ruido, igual se emite cada línea CHANGED:
  # (antes un prefijo rompía `[[ out == CHANGED:* ]]` y el buzón quedaba solo en pending).
  out="$(scan_once || true)"
  while IFS= read -r line; do
    [[ "${line}" == CHANGED:* ]] && echo "${line}"
  done <<< "${out}"
done
