#!/usr/bin/env python3
"""kz-venice-mid — piso intermedio del Modo Tronco (Venice, Haiku 5.5 por defecto).

Entre el Tronco local (Radeon, filtra) y la corteza (Opus, decide). Para lo que el 4B no hace bien
pero no merece Opus: resumir hilos largos, acuses con estado, borradores de radar, dudas operativas.

Uso:
  kz-venice-mid.py resumir  [archivo|-]          # resumen operativo (qué pasó / qué pide / quién)
  kz-venice-mid.py acuse    "contexto"           # borrador de acuse breve, firma la pone Kz
  kz-venice-mid.py radar    [archivo|-]          # línea para PKM radar
  kz-venice-mid.py libre    "instrucción" [archivo|-]
  kz-venice-mid.py gasto                         # gasto de hoy vs tope

Tope diario: VENICE_MID_CAP_USD (default 0.25). Al llegar, se niega (exit 3) y todo vuelve a la corteza.
Gasto en presence/venice-mid-spend.json. Credenciales: ~/.config/kz/venice.env.
"""
import json, os, sys, time, urllib.request
from pathlib import Path

KZ = Path.home() / "kz"
SPEND = KZ / "presence" / "venice-mid-spend.json"
CAP = float(os.environ.get("VENICE_MID_CAP_USD", "0.25"))
MODEL = os.environ.get("VENICE_MID_MODEL", "claude-haiku-5-5")
PRICE = {"claude-haiku-5-5": (0.10, 0.50), "qwen-4-35b-a3b": (0.04, 0.30), "openai-gpt-oss-120b": (0.07, 0.30)}

PROMPTS = {
    "resumir": "Resume en español, máximo 5 viñetas cortas: qué pasó, qué se pide y a quién, bloqueos, fechas/horas. Sin relleno.",
    "acuse": "Redacta un acuse breve (1-3 frases) en español, directo y cálido, sin servilismo ni «con gusto». No firmes.",
    "radar": "Escribe UNA línea para un radar de seguimiento: `HH:MM · fuente · qué · acción/estado`. Español, ≤30 palabras.",
    "libre": "Responde en español, conciso y preciso.",
}


def env():
    e = {}
    for l in open(Path.home() / ".config/kz/venice.env"):
        if "=" in l and not l.lstrip().startswith("#"):
            k, v = l.strip().split("=", 1)
            e[k] = v.strip("\"'")
    return e.get("VENICE_BASE_URL", "https://api.venice.ai/api/v1").rstrip("/"), e["VENICE_API_KEY"]


def spend_today():
    today = time.strftime("%Y-%m-%d")
    try:
        d = json.loads(SPEND.read_text())
    except Exception:
        d = {}
    return d, today, float(d.get(today, {}).get("usd", 0.0))


def add_spend(usd, calls=1):
    d, today, cur = spend_today()
    day = d.setdefault(today, {"usd": 0.0, "calls": 0})
    day["usd"] = round(cur + usd, 6)
    day["calls"] = day.get("calls", 0) + calls
    for k in sorted(d)[:-14]:
        d.pop(k)
    SPEND.write_text(json.dumps(d, indent=1))


def run(task, instruction, text):
    _, _, cur = spend_today()
    if cur >= CAP:
        print(f"TOPE: gasto de hoy ${cur:.4f} >= ${CAP:.2f}; pasa a la corteza.", file=sys.stderr)
        return 3
    base, key = env()
    sys_prompt = PROMPTS[task] + (f"\nInstrucción: {instruction}" if instruction else "")
    body = {"model": MODEL, "temperature": 0.2, "max_tokens": 3000,
            "messages": [{"role": "system", "content": sys_prompt},
                         {"role": "user", "content": text[-12000:] or instruction}],
            "reasoning_effort": "low", "venice_parameters": {"include_venice_system_prompt": False, "disable_thinking": True}}
    req = urllib.request.Request(f"{base}/chat/completions", data=json.dumps(body).encode(),
                                 headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=60) as r:
        out = json.load(r)
    u = out.get("usage", {})
    pin, pout = PRICE.get(MODEL, (1.0, 5.0))
    usd = (u.get("prompt_tokens", 0) * pin + u.get("completion_tokens", 0) * pout) / 1e6
    add_spend(usd)
    ch = out["choices"][0]
    print((ch["message"].get("content") or "").strip())
    if ch.get("finish_reason") != "stop":
        print(f"[aviso: finish_reason={ch.get('finish_reason')}, usage={u}]", file=sys.stderr)
    print(f"[venice-mid {MODEL} ${usd:.5f} | hoy ${cur + usd:.4f}/${CAP:.2f}]", file=sys.stderr)
    return 0


def read_src(arg):
    if not arg or arg == "-":
        return sys.stdin.read()
    p = Path(os.path.expanduser(arg))
    return p.read_text(encoding="utf-8", errors="replace") if p.exists() else arg


if __name__ == "__main__":
    a = sys.argv[1:]
    if not a or a[0] not in ("resumir", "acuse", "radar", "libre", "gasto"):
        print(__doc__); sys.exit(2)
    if a[0] == "gasto":
        d, today, cur = spend_today()
        print(f"hoy ${cur:.4f} / tope ${CAP:.2f} | llamadas {d.get(today, {}).get('calls', 0)} | modelo {MODEL}")
        sys.exit(0)
    if a[0] == "libre":
        sys.exit(run("libre", a[1] if len(a) > 1 else "", read_src(a[2] if len(a) > 2 else "-")))
    if a[0] == "acuse":
        sys.exit(run("acuse", "", " ".join(a[1:]) or sys.stdin.read()))
    sys.exit(run(a[0], "", read_src(a[1] if len(a) > 1 else "-")))
