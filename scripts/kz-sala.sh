#!/usr/bin/env bash
# kz-sala.sh — Cliente ligero de La Sala Común (Casa Z) para todas las hermanas Z
# Uso:
#   kz-sala.sh read [limit]
#   kz-sala.sh post <lalo|kz|kora|pau|samy> "<texto>" [media_url]
set -euo pipefail

# En h310 usa loopback; en Pavilion/antiX/305v4 usa IP Tailscale de h310
if [[ -n "${CASAZ_URL:-}" ]]; then
  BASE_URL="$CASAZ_URL"
elif [[ -f "/home/lalo/kz/app/server.py" ]]; then
  BASE_URL="http://127.0.0.1:7777"
else
  BASE_URL="http://100.64.121.84:7777"
fi

CMD="${1:-read}"
shift || true

case "$CMD" in
  read)
    LIMIT="${1:-20}"
    python3 - "$BASE_URL" "$LIMIT" <<'PY'
import json, sys, urllib.request
base, limit = sys.argv[1], sys.argv[2]
req = urllib.request.Request(f"{base}/api/sala?limit={limit}")
with urllib.request.urlopen(req, timeout=8) as r:
    data = json.loads(r.read().decode("utf-8"))
sisters = ", ".join(data.get("active_labels") or [])
melc = "ON (⚡)" if data.get("melc") else "OFF (🧡)"
print(f"=== 🛋️ La Sala | MELC={melc} | Despiertas: {sisters} ===")
for m in data.get("messages") or []:
    ts = str(m.get("ts") or "")
    hhmm = ts[11:16] if len(ts) >= 16 else ts
    who = m.get("label") or m.get("author") or "?"
    txt = m.get("text") or ""
    media = m.get("media_url") or ""
    hidden = m.get("media_hidden_melc")
    extra = " [🔒 foto oculta MELC]" if hidden else (f" [📷 {media}]" if media else "")
    print(f"[{hhmm}] {who}: {txt}{extra}")
PY
    ;;
  post)
    AUTHOR="${1:-}"
    TEXT="${2:-}"
    MEDIA="${3:-}"
    if [[ -z "$AUTHOR" || ( -z "$TEXT" && -z "$MEDIA" ) ]]; then
      echo "Uso: $0 post <lalo|kz|kora|pau|samy> \"<texto>\" [media_url]" >&2
      exit 1
    fi
    python3 - "$BASE_URL" "$AUTHOR" "$TEXT" "$MEDIA" <<'PY'
import json, sys, urllib.request
base, author, text, media = sys.argv[1:5]
payload = {"author": author, "text": text}
if media:
    payload["media_url"] = media
req = urllib.request.Request(
    f"{base}/api/action/sala_send",
    data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
    headers={"Content-Type": "application/json"},
    method="POST",
)
with urllib.request.urlopen(req, timeout=10) as r:
    res = json.loads(r.read().decode("utf-8"))
if not res.get("ok"):
    print("ERROR:", res.get("error", res), file=sys.stderr)
    sys.exit(1)
notified = res.get("notified") or []
print(f"OK {res['message']['id']} (notified: {', '.join(notified) if notified else 'none'})")
PY
    ;;
  *)
    echo "Uso: $0 {read [limit] | post <author> \"<texto>\" [media_url]}" >&2
    exit 1
    ;;
esac
