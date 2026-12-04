#!/usr/bin/env python3
"""kz-local-triage — primer filtro de avisos con el LLM local (Radeon, llama-server :8081).

Uso:
  kz-local-triage.py "texto del aviso"          # clasifica un aviso
  echo "texto" | kz-local-triage.py -           # desde stdin
  kz-local-triage.py --test                     # barre los últimos bloques de los buzones

Salida: JSON {"nivel": "ruido|normal|gordo", "motivo": "...", "resumen": "..."}
Si el servidor no responde, sale con nivel=gordo (falla segura: despierta a Kz).
"""
import json, re, sys, time, glob, os, urllib.request

URL = os.environ.get("KZ_LOCAL_LLM", "http://127.0.0.1:8081/v1/chat/completions")

SYSTEM = """Eres el filtro de avisos de Kz (coordinadora del equipo de Lalo). Clasificas UN aviso.
Niveles:
- gordo: requiere decisión o atención de Lalo/Kz YA: pregunta directa o pedido de luz verde/VoBo, bloqueo,
  incidente o caída, reunión/call/Meet que empieza, mención a Lalo o Kz, mensaje de Josué (cliente/jefe),
  PR que NO se debe mergear o hallazgo bloqueante, entrega con hora, cuota agotada, P0.
- normal: avance de trabajo que conviene saber pero no pide nada (job lanzado, verde sin acción, acuse con estado).
- normal también: acuses entre roles (minuta-ex, tridente, kb-ex…) que dicen «sin acción pendiente», «verificado en disco», «no duplico», «sin commit»; una entrada de bitácora abierta NO es bloqueo.
- ruido: agradecimientos genéricos, «enterado», pausa de ojos, eco o copia de algo ya dicho, latidos, sin contenido.
Responde SOLO JSON: {"nivel":"...","motivo":"<=12 palabras","resumen":"<=25 palabras en español"}"""


def classify(text, timeout=60):
    body = {
        "messages": [{"role": "system", "content": SYSTEM},
                     {"role": "user", "content": text[:4000]}],
        "temperature": 0.1, "max_tokens": 120,
        "response_format": {"type": "json_object"},
    }
    req = urllib.request.Request(URL, data=json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json"})
    t0 = time.time()
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            out = json.load(r)
        content = out["choices"][0]["message"]["content"]
        res = json.loads(content)
        if res.get("nivel") not in ("ruido", "normal", "gordo"):
            res["nivel"] = "gordo"
    except Exception as e:  # falla segura
        res = {"nivel": "gordo", "motivo": f"filtro local caído: {e.__class__.__name__}", "resumen": text[:120]}
    res["seg"] = round(time.time() - t0, 1)
    return res


def last_blocks(path, n):
    txt = open(path, encoding="utf-8", errors="replace").read()
    parts = re.split(r"\n(?=## \d\d:\d\d)", txt)
    return [p.strip() for p in parts[-n:] if p.strip().startswith("## ")]


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--test":
        files = sorted(glob.glob(os.path.expanduser("~/kz/presence/social/inbox-*.md")),
                       key=os.path.getmtime, reverse=True)[:5]
        for f in files:
            for b in last_blocks(f, 3):
                r = classify(b)
                head = b.splitlines()[0]
                print(f"[{r['nivel']:6}] {r['seg']:>4}s {os.path.basename(f)} {head} | {r.get('motivo','')} | {r.get('resumen','')}")
        sys.exit(0)
    text = sys.stdin.read() if len(sys.argv) < 2 or sys.argv[1] == "-" else " ".join(sys.argv[1:])
    print(json.dumps(classify(text), ensure_ascii=False))
