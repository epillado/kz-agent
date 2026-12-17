#!/usr/bin/env bash
# Voz de Kz (TTS barato vía speech-dispatcher / espeak-ng).
# Uso:
#   kz-say.sh "texto a decir"
#   kz-say.sh --wait "texto"          # bloquea hasta terminar
#   echo "hola" | kz-say.sh
#
# Env:
#   KZ_TTS_LANG=es
#   KZ_TTS_VOICE_TYPE=female1   # male1..3 female1..3
#   KZ_TTS_VOICE=               # opcional: nombre exacto -y "Spanish (Spain)+Alicia"
#   KZ_TTS_RATE=10              # -100..100
#   KZ_TTS_PITCH=10
#   KZ_TTS_VOLUME=0
#   KZ_TTS_FORCE=1              # permitir TTS aunque en_call=yes (default: bloquear en call)
set -euo pipefail

KZ_HOME="$(cd "$(dirname "$0")/.." && pwd)"
export XDG_RUNTIME_DIR="${XDG_RUNTIME_DIR:-/run/user/$(id -u)}"
export DBUS_SESSION_BUS_ADDRESS="${DBUS_SESSION_BUS_ADDRESS:-unix:path=/run/user/$(id -u)/bus}"
# shellcheck source=/dev/null
[[ -f "${KZ_HOME}/presence/tts.env" ]] && source "${KZ_HOME}/presence/tts.env"

LANG_CODE="${KZ_TTS_LANG:-es}"
# female1 solo pedía "tipo" y a veces caía en voz grave; forzar síntesis con nombre
VTYPE="${KZ_TTS_VOICE_TYPE:-female1}"
VOICE="${KZ_TTS_VOICE:-Spanish (Spain)+Alicia}"
RATE="${KZ_TTS_RATE:-5}"
PITCH="${KZ_TTS_PITCH:-30}"
VOL="${KZ_TTS_VOLUME:-0}"
WAIT=1

if [[ "${1:-}" == "--async" || "${1:-}" == "--nowait" ]]; then
  WAIT=0
  shift
elif [[ "${1:-}" == "--wait" || "${1:-}" == "-w" ]]; then
  WAIT=1
  shift
fi

if [[ $# -ge 1 ]]; then
  text="$*"
else
  text="$(cat)"
fi

text="$(printf '%s' "${text}" | tr '\n' ' ' | sed 's/  */ /g' | sed -E 's/\b[Kk][Zz]\b/Kaizi/g')"
[[ -n "${text}" ]] || { echo "uso: $0 \"texto\"" >&2; exit 1; }

# 2026-08-04: TTS sale por altavoces y Meet lo puede captar por mic. Bloquear si en call.
# 2026-11-20: Auto-detección de micro abierto (PipeWire/PulseAudio source-outputs de Chrome/WebRTC/Meet).
if [[ "${KZ_TTS_FORCE:-0}" != "1" ]]; then
  ctx="${KZ_HOME}/presence/context.md"
  if command -v pactl >/dev/null 2>&1; then
    if pactl list source-outputs 2>/dev/null | grep -qiE 'application\.(name|process\.binary).*=(.*chrome|.*chromium|.*firefox|.*webrtc|.*zoom|.*teams|.*slack)'; then
      if [[ -f "${ctx}" ]] && grep -qE '^\- \*\*en_call:\*\* no' "${ctx}" 2>/dev/null; then
        sed -i 's/^\- \*\*en_call:\*\* no/- **en_call:** yes/' "${ctx}" 2>/dev/null || true
      fi
      echo "say: BLOCKED (mic active in browser/call — auto en_call=yes)." >&2
      printf '%s\tBLOCKED_MIC_ACTIVE\t%s\n' "$(date -Iseconds)" "${text}" >> "${KZ_HOME}/presence/say.log"
      exit 3
    fi
  fi
  if [[ -f "${ctx}" ]] && grep -qE '^\- \*\*en_call:\*\* yes' "${ctx}" 2>/dev/null; then
    echo "say: BLOCKED (en_call=yes). Use KZ_TTS_FORCE=1 only if Lalo asked and mic is safe." >&2
    printf '%s\tBLOCKED_EN_CALL\t%s\n' "$(date -Iseconds)" "${text}" >> "${KZ_HOME}/presence/say.log"
    exit 3
  fi
  if [[ -f "${KZ_HOME}/presence/voz.mode" ]] && grep -qE '^en_call=yes' "${KZ_HOME}/presence/voz.mode" 2>/dev/null; then
    echo "say: BLOCKED (voz.mode en_call=yes)." >&2
    printf '%s\tBLOCKED_VOZ_MODE\t%s\n' "$(date -Iseconds)" "${text}" >> "${KZ_HOME}/presence/say.log"
    exit 3
  fi
  bit_today="${HOME}/Workspace/playbook/Bit/$(date +%Y%m%d)-Bitacora.md"
  if [[ -f "${bit_today}" ]]; then
    last_meet="$(grep -iE 'reuni[oó]n|sesi[oó]n|daily|meet|teams' "${bit_today}" 2>/dev/null \
      | grep -viE 'Daily.*publicad|aviso de fin|sin reuni[oó]n|convoca|comparto la liga' \
      | tail -n 1 || true)"
    if [[ -n "${last_meet}" ]] \
      && ! echo "${last_meet}" | grep -qiE '\[fin:[[:space:]]*[0-9]{2}:[0-9]{2}\]|concluida|terminada|cerrada|finalizada|fin de reuni' \
      && echo "${last_meet}" | grep -qiE 'en curso|entra a la reuni|nos pasamos a reuni|inicia.*(reuni|sesi|daily)|en reuni[oó]n|en call'; then
      sed -i 's/^\- \*\*en_call:\*\* no/- **en_call:** yes/' "${ctx}" 2>/dev/null || true
      echo "say: BLOCKED (reunión abierta en Bitácora: ${last_meet:0:80})." >&2
      printf '%s\tBLOCKED_BITACORA_CALL\t%s\n' "$(date -Iseconds)" "${text}" >> "${KZ_HOME}/presence/say.log"
      exit 3
    fi
  fi
fi

# 2026-11-13: Piper primero (voz neuronal). Fallback: spd-say.
#   KZ_TTS_ENGINE=spd-say   fuerza spd-say
#   KZ_TTS_PIPER_VOICE=es_MX-claude-high   (en ~/piper-voices; también es_AR-daniela-high, es_ES-sharvard-medium)
#   KZ_TTS_PIPER_SPEAKER=  (solo multi-voz)
PIPER_BIN="$(command -v piper 2>/dev/null || true)"
[[ -z "${PIPER_BIN}" && -x "${HOME}/.local/bin/piper" ]] && PIPER_BIN="${HOME}/.local/bin/piper"
PIPER_MODEL="${HOME}/piper-voices/${KZ_TTS_PIPER_VOICE:-es_MX-claude-high}.onnx"
if [[ "${KZ_TTS_ENGINE:-piper}" == "piper" && -n "${PIPER_BIN}" && -f "${PIPER_MODEL}" ]]; then
  clean_text="$(printf '%s' "${text}" | sed -E 's/\[Kz\]//g')"
  piper_say() {
    local wav; wav="$(mktemp /tmp/say-XXXXXX.wav)"
    local sp=(); [[ -n "${KZ_TTS_PIPER_SPEAKER:-}" ]] && sp=(--speaker "${KZ_TTS_PIPER_SPEAKER}")
    if printf '%s' "${clean_text}" | "${PIPER_BIN}" -m "${PIPER_MODEL}" "${sp[@]}" -f "${wav}" >/tmp/kz-say.log 2>&1; then
      cp -f "${wav}" /tmp/casa-z-last-voice.wav.tmp 2>/dev/null && mv -f /tmp/casa-z-last-voice.wav.tmp /tmp/casa-z-last-voice.wav 2>/dev/null || true
      date +%s%3N > /tmp/casa-z-last-voice.id 2>/dev/null || true
      (
        flock -x 9 || true
        if command -v pw-play >/dev/null 2>&1 && pgrep -x pipewire >/dev/null 2>&1; then
          pw-play "${wav}" >>/tmp/kz-say.log 2>&1 || aplay -q "${wav}" >>/tmp/kz-say.log 2>&1
        else
          aplay -q "${wav}" >>/tmp/kz-say.log 2>&1
        fi
      ) 9>/tmp/kz-say.lock
      rm -f "${wav}"; return 0
    fi
    rm -f "${wav}"; return 1
  }
  if [[ "${WAIT}" == "1" ]]; then
    if piper_say; then echo "say: done (piper) — ${text:0:80}"; exit 0; fi
    echo "say: piper falló, caigo a spd-say" >&2
  else
    ( piper_say ) >/dev/null 2>&1 &
    echo "say: pid $! (piper) — ${text:0:80}"; exit 0
  fi
fi

command -v spd-say >/dev/null 2>&1 || { echo "error: falta spd-say" >&2; exit 1; }

args=(-l "${LANG_CODE}" -t "${VTYPE}" -r "${RATE}" -p "${PITCH}" -i "${VOL}")
if [[ -n "${VOICE}" ]]; then
  args+=(-y "${VOICE}")
fi
if [[ "${WAIT}" == "1" ]]; then
  args+=(-w)
fi

# log
mkdir -p "${KZ_HOME}/presence"
printf '%s\t%s\n' "$(date -Iseconds)" "${text}" >> "${KZ_HOME}/presence/say.log"

# Si speech-dispatcher está en dummy o colgado, reiniciar para reconectar a PipeWire
if pgrep -f "speech-dispatcher.*dummy" >/dev/null 2>&1 && ! pgrep -f "speech-dispatcher.*espeak" >/dev/null 2>&1; then
  killall speech-dispatcher 2>/dev/null || true
  sleep 0.3
fi

run_spd() {
  spd-say "${args[@]}" -- "${text}" >/tmp/kz-say.log 2>&1
}

if [[ "${WAIT}" == "1" ]]; then
  if ! run_spd; then
    # Auto-healing: si falló la conexión al socket de speechd, reiniciar demonio y reintentar
    killall speech-dispatcher 2>/dev/null || true
    sleep 0.3
    run_spd || true
  fi
  echo "say: done — ${text:0:80}"
else
  (
    if ! run_spd; then
      killall speech-dispatcher 2>/dev/null || true
      sleep 0.3
      run_spd || true
    fi
  ) >/dev/null 2>&1 &
  echo "say: pid $! — ${text:0:80}"
fi

