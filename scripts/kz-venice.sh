#!/usr/bin/env bash
# Wrapper limpio para Venice API (texto OpenAI-compatible e imágenes).
# Lee credenciales de ~/.config/kz/venice.env (VENICE_API_KEY, VENICE_BASE_URL).
#
# Uso:
#   kz-venice.sh models [--type text|image|video|audio] [--filter TEXT]
#   kz-venice.sh usage [--limit N]
#   kz-venice.sh agent [--model ID] [--lite] [--once "TAREA"]
#   kz-venice.sh chat [--model ID] [--system TEXT] "prompt"
#   kz-venice.sh image [--model ID] [--out PATH] [--show] [--say "TEXT"] "prompt"
set -euo pipefail

ENV_FILE="${VENICE_ENV_FILE:-$HOME/.config/kz/venice.env}"
if [[ ! -f "$ENV_FILE" ]]; then
  echo "error: falta $ENV_FILE (VENICE_API_KEY=...)" >&2
  exit 1
fi
# shellcheck source=/dev/null
set -a; source "$ENV_FILE"; set +a

: "${VENICE_API_KEY:?VENICE_API_KEY vacía en $ENV_FILE}"
VENICE_BASE_URL="${VENICE_BASE_URL:-https://api.venice.ai/api/v1}"
KZ_HOME="$(cd "$(dirname "$0")/.." && pwd)"

cmd="${1:-}"
shift || true

case "$cmd" in
  models)
    python3 - "$VENICE_BASE_URL" "$VENICE_API_KEY" "$@" << 'PY'
import argparse, json, sys, urllib.request
p = argparse.ArgumentParser()
p.add_argument("--type", default="text")
p.add_argument("--filter", default="")
a = p.parse_args(sys.argv[3:])
req = urllib.request.Request(
    f"{sys.argv[1]}/models?type={a.type}",
    headers={"Authorization": f"Bearer {sys.argv[2]}", "User-Agent": "kz-venice/1.0"},
)
with urllib.request.urlopen(req, timeout=20) as r:
    data = json.loads(r.read()).get("data", [])
flt = a.filter.lower()
for m in data:
    mid = m.get("id", "")
    if flt and flt not in mid.lower():
        continue
    spec = m.get("model_spec", {})
    print(f"{mid}\tpriv={spec.get('privacy')}\tpricing={json.dumps(spec.get('pricing', {}))}")
PY
    ;;
  usage)
    python3 - "$VENICE_BASE_URL" "$VENICE_API_KEY" "$@" << 'PY'
import argparse, json, sys, urllib.request
p = argparse.ArgumentParser()
p.add_argument("--limit", type=int, default=5)
a = p.parse_args(sys.argv[3:])
def get(ep):
    req = urllib.request.Request(
        f"{sys.argv[1]}/{ep}",
        headers={"Authorization": f"Bearer {sys.argv[2]}", "User-Agent": "kz-venice/1.0"},
    )
    with urllib.request.urlopen(req, timeout=15) as r:
        return json.loads(r.read())
rl = get("api_keys/rate_limits").get("data", {})
bal = rl.get("balances", {})
print(f"Balances: USD=${bal.get('USD')} | BUNDLED_CREDITS=${bal.get('BUNDLED_CREDITS')} | DIEM={bal.get('DIEM')}")
for k in get("api_keys").get("data", []):
    u = k.get("currentPeriodUsage", {})
    lim = k.get("consumptionLimits", {})
    print(f"Key {k.get('description')} ({k.get('apiKeyType')}): periodo=${u.get('usd')} / tope=${lim.get('usd')} ({k.get('limitPeriod')}) | 7d=${k.get('usage',{}).get('trailingSevenDays',{}).get('usd')}")
hist = get(f"billing/usage-history?pageSize={max(10, a.limit)}").get("data", [])[:a.limit]
if hist:
    print(f"Últimos {len(hist)} movimientos:")
    for h in hist:
        print(" ", h.get("timestamp"), h.get("sku"), h.get("amount"), h.get("currency"))
PY
    ;;
  agent)
    exec python3 "${KZ_HOME}/scripts/kz-venice-agent.py" "$@"
    ;;
  chat)
    python3 - "$VENICE_BASE_URL" "$VENICE_API_KEY" "$@" << 'PY'
import argparse, json, sys, urllib.request
p = argparse.ArgumentParser()
p.add_argument("--model", default="venice-uncensored-1-2")
p.add_argument("--system", default="")
p.add_argument("--max-tokens", type=int, default=1024)
p.add_argument("prompt", nargs="+")
a = p.parse_args(sys.argv[3:])
msgs = []
if a.system:
    msgs.append({"role": "system", "content": a.system})
msgs.append({"role": "user", "content": " ".join(a.prompt)})
body = json.dumps({
    "model": a.model,
    "messages": msgs,
    "max_tokens": a.max_tokens,
    "venice_parameters": {"include_venice_system_prompt": False},
}).encode()
req = urllib.request.Request(
    f"{sys.argv[1]}/chat/completions",
    data=body,
    headers={
        "Authorization": f"Bearer {sys.argv[2]}",
        "Content-Type": "application/json",
        "User-Agent": "kz-venice/1.0",
    },
)
with urllib.request.urlopen(req, timeout=60) as r:
    res = json.loads(r.read())
print(res["choices"][0]["message"]["content"])
PY
    ;;
  image)
    out_path="$(python3 - "$VENICE_BASE_URL" "$VENICE_API_KEY" "$KZ_HOME" "$@" << 'PY'
import argparse, base64, datetime, json, os, sys, urllib.request
p = argparse.ArgumentParser()
p.add_argument("--model", default="grok-imagine-image-2-0")
p.add_argument("--out", default="")
p.add_argument("--width", type=int, default=1024)
p.add_argument("--height", type=int, default=1024)
p.add_argument("--show", action="store_true")
p.add_argument("--say", default="")
p.add_argument("prompt", nargs="+")
a = p.parse_args(sys.argv[4:])
out = a.out or os.path.join(
    sys.argv[3], "presence", "me",
    f"venice-{datetime.datetime.now().strftime('%Y%m%d-%H%M%S')}.png",
)
os.makedirs(os.path.dirname(out), exist_ok=True)
body = json.dumps({
    "model": a.model,
    "prompt": " ".join(a.prompt),
    "width": a.width,
    "height": a.height,
    "format": "png",
    "safe_mode": False,
    "hide_watermark": True,
}).encode()
req = urllib.request.Request(
    f"{sys.argv[1]}/image/generate",
    data=body,
    headers={
        "Authorization": f"Bearer {sys.argv[2]}",
        "Content-Type": "application/json",
        "User-Agent": "kz-venice/1.0",
    },
)
with urllib.request.urlopen(req, timeout=90) as r:
    res = json.loads(r.read())
imgs = res.get("images") or []
if not imgs:
    raise SystemExit(f"sin imagen en respuesta: {res}")
with open(out, "wb") as f:
    f.write(base64.b64decode(imgs[0]))
print(out)
PY
)"
    echo "OK: $out_path"
    want_show=0
    say_text=""
    args=("$@")
    i=0
    while [[ $i -lt ${#args[@]} ]]; do
      case "${args[$i]}" in
        --show) want_show=1 ;;
        --say) i=$((i + 1)); say_text="${args[$i]:-}" ;;
        --say=*) say_text="${args[$i]#--say=}" ;;
      esac
      i=$((i + 1))
    done
    if [[ "$want_show" -eq 1 ]]; then
      if [[ -n "$say_text" ]]; then
        "${KZ_HOME}/scripts/kz-show.sh" "$out_path" --say "$say_text"
      else
        "${KZ_HOME}/scripts/kz-show.sh" "$out_path"
      fi
    fi
    ;;
  -h|--help|"")
    sed -n '2,8p' "$0" | sed 's/^# //'
    exit 0
    ;;
  *)
    echo "error: subcomando desconocido '$cmd' (usa models|usage|agent|chat|image)" >&2
    exit 1
    ;;
esac
