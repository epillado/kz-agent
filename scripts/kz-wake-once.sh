#!/usr/bin/env bash
# Despertador Agy / Claude / Codex: espera UN evento CHANGED/buzón y sale con 0 sin bloquear subshells.
# Candado de dueño único (2026-12-14): evita instancias zombi duplicadas tras /new.
set -euo pipefail
~/kz/scripts/kz-atencion.sh beat >/dev/null 2>&1 || true
KZ_HOME="$(cd "$(dirname "$0")/.." && pwd)"
PIDFILE="${KZ_HOME}/presence/kz-wake-once.pid"
if [[ -f "$PIDFILE" ]]; then
  old_pid="$(cat "$PIDFILE" 2>/dev/null || true)"
  if [[ -n "$old_pid" && "$old_pid" != "$$" ]] && kill -0 "$old_pid" 2>/dev/null; then
    cmd="$(ps -p "$old_pid" -o args= 2>/dev/null || true)"
    if [[ "$cmd" == *"kz-wake-once.py"* ]]; then
      kill "$old_pid" 2>/dev/null || true
      sleep 0.2
    fi
  fi
fi
echo "$$" > "$PIDFILE"
exec python3 "${KZ_HOME}/scripts/kz-wake-once.py"
