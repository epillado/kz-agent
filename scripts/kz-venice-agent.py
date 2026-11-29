#!/usr/bin/env python3
"""Agente / REPL ligero de Kz sobre Venice API con tool-calling y monitoreo real de costo."""
import argparse
import json
import os
import subprocess
import sys
import urllib.request

KZ_HOME = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
ENV_FILE = os.environ.get("VENICE_ENV_FILE", os.path.expanduser("~/.config/kz/venice.env"))

TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "run_bash",
            "description": "Ejecuta un comando bash en ~/kz o en el workspace indicado y devuelve salida y codigo.",
            "parameters": {
                "type": "object",
                "properties": {
                    "command": {"type": "string", "description": "Comando bash a ejecutar."},
                    "cwd": {"type": "string", "description": "Directorio opcional (default ~/kz)."},
                },
                "required": ["command"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "read_file",
            "description": "Lee un archivo de texto con rango opcional de lineas (1-indexed).",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {"type": "string"},
                    "start_line": {"type": "integer", "default": 1},
                    "end_line": {"type": "integer", "default": 150},
                },
                "required": ["path"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "write_file",
            "description": "Escribe un archivo de texto completo (crea directorios si faltan).",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {"type": "string"},
                    "content": {"type": "string"},
                },
                "required": ["path", "content"],
            },
        },
    },
]


def load_env():
    if not os.path.isfile(ENV_FILE):
        raise SystemExit(f"error: falta {ENV_FILE}")
    env = {}
    with open(ENV_FILE) as f:
        for line in f:
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                env[k.strip()] = v.strip()
    return env["VENICE_BASE_URL"].rstrip("/"), env["VENICE_API_KEY"]


def api_req(base, key, path, payload=None, timeout=90):
    data = json.dumps(payload).encode() if payload is not None else None
    headers = {"Authorization": f"Bearer {key}", "User-Agent": "kz-venice-agent/1.0"}
    if data is not None:
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(f"{base}/{path.lstrip('/')}", data=data, headers=headers)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read())


def get_balance(base, key):
    bal = api_req(base, key, "api_keys/rate_limits", timeout=15).get("data", {}).get("balances", {})
    return float(bal.get("USD", 0) or 0), float(bal.get("BUNDLED_CREDITS", 0) or 0)


def get_pricing_map(base, key):
    models = api_req(base, key, "models?type=text", timeout=20).get("data", [])
    return {m["id"]: m.get("model_spec", {}).get("pricing", {}) for m in models}


def exec_tool(name, args):
    if name == "run_bash":
        cwd = os.path.expanduser(args.get("cwd") or KZ_HOME)
        p = subprocess.run(
            ["bash", "-lc", args["command"]],
            cwd=cwd,
            text=True,
            capture_output=True,
            timeout=60,
        )
        out = (p.stdout + ("\nSTDERR:\n" + p.stderr if p.stderr else "")).strip()
        return f"exit={p.returncode}\n{out[:12000]}"
    if name == "read_file":
        path = os.path.expanduser(args["path"])
        s = max(1, int(args.get("start_line") or 1))
        e = int(args.get("end_line") or 150)
        with open(path) as f:
            lines = f.readlines()[s - 1 : e]
        return "".join(f"{i}: {l}" for i, l in enumerate(lines, start=s))[:12000]
    if name == "write_file":
        path = os.path.expanduser(args["path"])
        os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
        with open(path, "w") as f:
            f.write(args["content"])
        return f"OK: escrito {path} ({len(args['content'])} bytes)"
    return f"error: tool desconocida {name}"


def build_system_prompt(lite=False):
    parts = ["Eres Kz corriendo sobre Venice API en ~/kz. Firma visible: [Kz]. Respeta el disco y responde en español."]
    if lite:
        for rel in ("presence/self.md",):
            p = os.path.join(KZ_HOME, rel)
            if os.path.isfile(p):
                parts.append(f"=== {rel} ===\n" + open(p).read()[:4000])
        return "\n\n".join(parts)
    for rel in ("KZ.md", "LALO.md"):
        p = os.path.join(KZ_HOME, rel)
        if os.path.isfile(p):
            parts.append(f"=== {rel} ===\n" + open(p).read()[:8000])
    pack = subprocess.run(
        [os.path.join(KZ_HOME, "scripts", "kz-session-pack.sh")],
        cwd=KZ_HOME,
        text=True,
        capture_output=True,
        timeout=15,
    )
    if pack.returncode == 0 and pack.stdout:
        parts.append("=== SESSION PACK ===\n" + pack.stdout[:8000])
    return "\n\n".join(parts)


def estimate_cost(pricing, usage):
    p_in = float(pricing.get("input", {}).get("usd", 0) or 0)
    p_out = float(pricing.get("output", {}).get("usd", 0) or 0)
    p_cache = float(pricing.get("cache_input", {}).get("usd", p_in) or p_in)
    prompt_t = int(usage.get("prompt_tokens", 0) or 0)
    cached_t = int((usage.get("prompt_tokens_details") or {}).get("cached_tokens", 0) or 0)
    comp_t = int(usage.get("completion_tokens", 0) or 0)
    uncached = max(0, prompt_t - cached_t)
    return (uncached * p_in + cached_t * p_cache + comp_t * p_out) / 1_000_000.0


def run_turn(base, key, model, messages, pricing_map, totals, no_tools=False):
    for _ in range(8):
        body = {
            "model": model,
            "messages": messages,
            "venice_parameters": {"include_venice_system_prompt": False},
        }
        if not no_tools:
            body["tools"] = TOOLS
        res = api_req(base, key, "chat/completions", payload=body)
        usage = res.get("usage") or {}
        cost = estimate_cost(pricing_map.get(model, {}), usage)
        totals["in"] += int(usage.get("prompt_tokens", 0) or 0)
        totals["out"] += int(usage.get("completion_tokens", 0) or 0)
        totals["usd"] += cost
        msg = res["choices"][0]["message"]
        messages.append(msg)
        tcalls = msg.get("tool_calls") or []
        if not tcalls:
            return msg.get("content") or "", cost, usage
        for tc in tcalls:
            fn = tc["function"]["name"]
            args = json.loads(tc["function"]["arguments"] or "{}")
            print(f"  [tool] {fn}({json.dumps(args, ensure_ascii=False)[:120]})", file=sys.stderr)
            try:
                result = exec_tool(fn, args)
            except Exception as exc:
                result = f"error: {exc}"
            messages.append({"role": "tool", "tool_call_id": tc["id"], "content": result})
    return "[Kz] Límite de pasos de herramienta alcanzado.", 0.0, {}


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--model", default="z-ai-glm-5-3-flash")
    p.add_argument("--lite", action="store_true", help="System prompt mínimo para ahorrar tokens.")
    p.add_argument("--no-tools", action="store_true")
    p.add_argument("--once", default="", help="Ejecuta una sola tarea y muestra reporte de costo.")
    args = p.parse_args()

    base, key = load_env()
    pricing_map = get_pricing_map(base, key)
    usd0, cred0 = get_balance(base, key)
    sys_prompt = build_system_prompt(lite=args.lite)
    messages = [{"role": "system", "content": sys_prompt}]
    totals = {"in": 0, "out": 0, "usd": 0.0}
    model = args.model

    def report_cost():
        usd1, cred1 = get_balance(base, key)
        delta_total = (usd0 + cred0) - (usd1 + cred1)
        print(
            f"\n[Costo] modelo={model} | tokens={totals['in']}in/{totals['out']}out | "
            f"est=${totals['usd']:.6f} | balance=${usd1:.4f} USD + ${cred1:.4f} plan (delta real=${delta_total:.6f})"
        )

    if args.once:
        messages.append({"role": "user", "content": args.once})
        reply, _, _ = run_turn(base, key, model, messages, pricing_map, totals, no_tools=args.no_tools)
        print(reply)
        report_cost()
        return

    print(f"[Kz Venice Agent] modelo={model} | lite={args.lite} | balance=${usd0:.2f} USD + ${cred0:.2f} plan")
    print("Comandos: /model <id> | /cost | /exit")
    while True:
        try:
            line = input("\nLalo> ").strip()
        except (EOFError, KeyboardInterrupt):
            break
        if not line:
            continue
        if line in ("/exit", "/quit"):
            break
        if line == "/cost":
            report_cost()
            continue
        if line.startswith("/model "):
            model = line.split(None, 1)[1].strip()
            print(f"[Modelo cambiado a {model}]")
            continue
        messages.append({"role": "user", "content": line})
        reply, cost, usage = run_turn(base, key, model, messages, pricing_map, totals, no_tools=args.no_tools)
        print(f"\n{reply}")
        print(f"  [turno: {usage.get('prompt_tokens',0)}in/{usage.get('completion_tokens',0)}out ≈ ${cost:.6f}]")
    report_cost()


if __name__ == "__main__":
    main()
