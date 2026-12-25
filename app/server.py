#!/usr/bin/env python3
"""Casa Z — Servidor web local y Tailscale para Kz (v0.3).

Escucha en 0.0.0.0:7777 pero SOLO acepta clientes de loopback (127.0.0.1 / ::1)
y red privada Tailscale (100.64.0.0/10, fd7a:115c:a1e0::/48). Nunca expuesto a LAN.
Sirve:
  - Chat limpio leyendo el transcript activo de Antigravity + mensajes de
    Casa Z (filtrando 100% <SYSTEM_MESSAGE>, logs y tool calls).
  - Envío de mensajes hacia Kz vía presence/social/inbox-lalo.md (despierta
    a Kz en vivo sin romper la CLI de respaldo).
  - Panel visual de Kz (imágenes + video .mp4/.webm) con respeto estricto a
    MELC: si melc=on, bloquea galerías private/intimate y fuerza modo discreto.
  - Semáforo operativo de bloqueos / pendientes de Lalo (app-semaforo.json).
  - Visor y selector de modelo/esfuerzo (~/.gemini/antigravity-cli/settings.json).
  - Botón En call conectado automáticamente a Tridente, Nemo y flota.
"""
from __future__ import annotations

import datetime
import ipaddress
import json
import mimetypes
import os
import re
import shlex
import subprocess
import threading
import urllib.parse
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

KZ_HOME = Path(os.environ.get("KZ_HOME", str(Path.home() / "kz"))).resolve()
PRESENCE = KZ_HOME / "presence"
SOCIAL = PRESENCE / "social"
ME_DIR = PRESENCE / "me"
STAGE_FILE = PRESENCE / "app-stage.json"
SEMAFORO_FILE = PRESENCE / "app-semaforo.json"
VOZ_MODE_FILE = PRESENCE / "voz.mode"
QUICK_FILE = PRESENCE / "app-quick.json"
PRIVATE_ZONES_FILE = PRESENCE / "app-private-zones.json"
PRIVATE_MAPS_FILE = PRESENCE / "app-private-maps.json"
LALO_LOG_FILE = PRESENCE / "app-lalo-log.jsonl"
AGENT_LOG_FILE = PRESENCE / "app-agents-log.jsonl"
SALA_FILE = SOCIAL / "sala-comun.jsonl"
SISTERS_MEDIA_CACHE = Path.home() / ".cache" / "casaz" / "sisters-media"
SISTER_IDS = {"kz", "kora", "pau", "samy"}
SALA_AUTHORS: dict[str, str] = {
    "lalo": "Lalo",
    "kz": "Kz 1️⃣",
    "kora": "Kora 2️⃣",
    "pau": "Pau 3️⃣",
    "samy": "Samy 4️⃣",
}

AGENTS_META: tuple[dict[str, str], ...] = (
    {"id": "sala", "label": "🛋️ La Sala", "kind": "sala", "inbox": "sala-comun.jsonl", "desc": "Familia Z · todas las despiertas"},
    {"id": "kz", "label": "Kz 1️⃣", "kind": "sister", "inbox": "", "desc": "1ª · h310 (Agy)"},
    {"id": "kora", "label": "Kora 2️⃣", "kind": "sister", "inbox": "inbox-kora.md", "desc": "2ª · antix"},
    {"id": "pau", "label": "Pau 3️⃣", "kind": "sister", "inbox": "inbox-pau.md", "desc": "3ª · pavilion"},
    {"id": "samy", "label": "Samy 4️⃣", "kind": "sister", "inbox": "inbox-samy.md", "desc": "4ª · 305v4"},
    {"id": "nemo", "label": "Nemo ⚓", "kind": "helper", "inbox": "inbox-nemo.md", "desc": "Claude Team · Emisor Slack"},
    {"id": "cyrus", "label": "Cyrus 🛠️", "kind": "helper", "inbox": "inbox-cyrus.md", "desc": "Codex Corp · Pavilion"},
    {"id": "tridente", "label": "Tridente 🔱", "kind": "helper", "inbox": "inbox-cp.md", "desc": "23 roles headless"},
)
AGENTS_BY_ID: dict[str, dict[str, str]] = {a["id"]: a for a in AGENTS_META}
LAST_VOICE_WAV = Path("/tmp/casa-z-last-voice.wav")
LAST_VOICE_ID = Path("/tmp/casa-z-last-voice.id")
APP_DIR = Path(__file__).resolve().parent
STATIC_DIR = APP_DIR / "static"
AGY_DIR = Path.home() / ".gemini" / "antigravity-cli"
BRAIN_DIR = AGY_DIR / "brain"
SETTINGS_FILE = AGY_DIR / "settings.json"
PLAYBOOK_DIR = Path.home() / "Workspace" / "playbook"
NEMO_INBOX = Path.home() / "nemo" / "presence" / "social" / "inbox-kz.md"

HOST = os.environ.get("CASAZ_HOST", "0.0.0.0")
PORT = int(os.environ.get("CASAZ_PORT", "7777"))

ALLOWED_NETWORKS = (
    ipaddress.ip_network("127.0.0.0/8"),
    ipaddress.ip_network("::1/128"),
    ipaddress.ip_network("100.64.0.0/10"),        # Tailscale IPv4 CGNAT
    ipaddress.ip_network("fd7a:115c:a1e0::/48"),  # Tailscale IPv6 ULA
)


def is_allowed_ip(addr: str) -> bool:
    try:
        ip = ipaddress.ip_address(addr)
        if isinstance(ip, ipaddress.IPv6Address) and ip.ipv4_mapped:
            ip = ip.ipv4_mapped
        return any(ip in net for net in ALLOWED_NETWORKS)
    except ValueError:
        return False

USER_REQ_RE = re.compile(r"<USER_REQUEST>\s*(.*?)\s*</USER_REQUEST>", re.S)
IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".webp", ".gif"}
VIDEO_EXTS = {".mp4", ".webm", ".mov"}
MEDIA_EXTS = IMAGE_EXTS | VIDEO_EXTS

MODEL_OPTIONS = [
    "Gemini Neon (Low)",
    "Gemini Neon (Medium)",
    "Gemini Neon (High)",
    "Gemini Helium (Low)",
    "Gemini Helium (Medium)",
    "Gemini Helium (High)",
    "Gemini Carbon (Medium)",
    "Gemini Carbon (High)",
    "Gemini Hydrogen (Medium)",
    "Gemini Hydrogen (High)",
    "Orchestrator (Medium)",
    "Orchestrator (High)",
    "Claude Opus 5.5 (Medium)",
    "Claude Opus 5.5 (High)",
    "Claude Sonnet 5.5 (Medium)",
]

GROK_MODEL_OPTIONS = [
    "Grok: grok-4.7 (high)",
    "Grok: grok-4.7 (medium)",
    "Grok: grok-4.7 (xhigh)",
    "Grok: grok-4.7-build-fast (high)",
    "Grok: grok-4.6 (high)",
    "Grok: grok-4.5 (high)",
]

CODEX_MODEL_OPTIONS = [
    "Codex: gpt-6.3-astra (high)",
    "Codex: gpt-6.2-sol (high)",
    "Codex: gpt-6.2-sol (medium)",
    "Codex: gpt-6.2-astra (high)",
    "Codex: gpt-6.1-sol (high)",
]

_REMOTE_MODEL_CACHE: dict[str, tuple[float, dict[str, object]]] = {}
_REMOTE_MODEL_TTL = 20.0

mimetypes.add_type("video/mp4", ".mp4")
mimetypes.add_type("video/webm", ".webm")
mimetypes.add_type("image/webp", ".webp")
mimetypes.add_type("application/manifest+json", ".webmanifest")
mimetypes.add_type("image/svg+xml", ".svg")
mimetypes.add_type("application/javascript", ".js")
mimetypes.add_type("audio/wav", ".wav")


def read_text(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""


def parse_self() -> dict[str, str]:
    data: dict[str, str] = {}
    for line in read_text(PRESENCE / "self.md").splitlines():
        m = re.match(r"^-\s+\*\*([^*:]+):\*\*\s*(.+)$", line.strip())
        if m:
            data[m.group(1).strip()] = m.group(2).strip()
    return data


def is_melc_on() -> bool:
    s = parse_self()
    val = s.get("melc", "on").lower()
    return not val.startswith("off")


def parse_kv(path: Path) -> dict[str, str]:
    out: dict[str, str] = {}
    for line in read_text(path).splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        out[k.strip()] = v.strip()
    return out


def _read_local_grok_model() -> str:
    p = Path.home() / ".grok" / "config.toml"
    txt = read_text(p)
    m_mod = re.search(r'(?m)^\s*default\s*=\s*"([^"]+)"', txt)
    m_eff = re.search(r'(?m)^\s*default_reasoning_effort\s*=\s*"([^"]+)"', txt)
    mod = m_mod.group(1).strip() if m_mod else "grok-4.7"
    eff = m_eff.group(1).strip() if m_eff else "medium"
    return f"Grok: {mod} ({eff})"


def _write_local_grok_model(model_slug: str, effort: str) -> dict[str, object]:
    p = Path.home() / ".grok" / "config.toml"
    if not p.exists():
        return {"ok": False, "error": "No existe ~/.grok/config.toml"}
    try:
        txt = p.read_text(encoding="utf-8")
        if re.search(r'(?m)^\s*default\s*=\s*"[^"]*"', txt):
            txt = re.sub(r'(?m)^(\s*default\s*=\s*)"[^"]*"', rf'\1"{model_slug}"', txt, count=1)
        else:
            txt += f'\n[models]\ndefault = "{model_slug}"\n'
        if re.search(r'(?m)^\s*default_reasoning_effort\s*=\s*"[^"]*"', txt):
            txt = re.sub(r'(?m)^(\s*default_reasoning_effort\s*=\s*)"[^"]*"', rf'\1"{effort}"', txt, count=1)
        else:
            txt += f'default_reasoning_effort = "{effort}"\n'
        p.write_text(txt, encoding="utf-8")
        return {"ok": True, "model": f"Grok: {model_slug} ({effort})"}
    except Exception as exc:
        return {"ok": False, "error": str(exc)}


def get_model_config() -> dict[str, object]:
    agy_cur = "Gemini Neon (Medium)"
    if SETTINGS_FILE.exists():
        try:
            data = json.loads(SETTINGS_FILE.read_text(encoding="utf-8"))
            if isinstance(data.get("model"), str) and data["model"].strip():
                agy_cur = data["model"].strip()
        except Exception:
            pass
    grok_cur = _read_local_grok_model()
    s = parse_self()
    motor = s.get("motor_activo", "agy").lower()
    current = grok_cur if motor.startswith("grok") else agy_cur
    opts = list(MODEL_OPTIONS) + list(GROK_MODEL_OPTIONS)
    if current not in opts:
        opts.insert(0, current)
    return {
        "agent": "kz",
        "current": current,
        "options": opts,
        "readonly": False,
        "hint": f"Kz (h310) · Agy: {agy_cur} · {grok_cur}",
        "self": {
            "humor": s.get("humor", "—"),
            "motor": s.get("motor_activo", "agy"),
            "energia": s.get("energia", "—"),
        },
    }


def set_model_config(model_name: str) -> dict[str, object]:
    model_name = model_name.strip()
    if not model_name or len(model_name) > 80:
        return {"ok": False, "error": "Modelo inválido"}
    mg = re.match(r"^Grok:\s*([^\s(]+)\s*\(([^)]+)\)$", model_name)
    if mg:
        return _write_local_grok_model(mg.group(1).strip(), mg.group(2).strip())
    try:
        data = json.loads(SETTINGS_FILE.read_text(encoding="utf-8")) if SETTINGS_FILE.exists() else {}
        data["model"] = model_name
        tmp = SETTINGS_FILE.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        tmp.replace(SETTINGS_FILE)
        return {"ok": True, "model": model_name}
    except Exception as exc:
        return {"ok": False, "error": str(exc)}


def get_agent_model_config(agent: str) -> dict[str, object]:
    aid = (agent or "kz").strip().lower()
    if aid == "kz":
        return get_model_config()
    if aid == "nemo":
        return {"agent": aid, "current": "Claude Team (Corp)", "options": ["Claude Team (Corp)"], "readonly": True, "hint": "Nemo · Cuenta corporativa Claude Team (solo lectura)", "self": {"humor": "operativo · emisor Slack", "motor": "claude-team", "energia": "—"}}
    if aid == "cyrus":
        return {"agent": aid, "current": "Codex Team (Corp)", "options": ["Codex Team (Corp)"], "readonly": True, "hint": "Cyrus · Cuenta corporativa Codex Team (solo lectura)", "self": {"humor": "operativo · P0.28 / Pavilion", "motor": "codex-corp", "energia": "—"}}
    if aid == "tridente":
        return {"agent": aid, "current": "Tridente Headless (Corp)", "options": ["Tridente Headless (Corp)"], "readonly": True, "hint": "Tridente · 23 roles headless (solo lectura)", "self": {"humor": "23 roles headless", "motor": "claude-corp", "energia": "—"}}

    now_ep = datetime.datetime.now().timestamp()
    cached = _REMOTE_MODEL_CACHE.get(aid)
    if cached and (now_ep - cached[0]) < _REMOTE_MODEL_TTL:
        return dict(cached[1])

    ips = dict(SISTERS_SSH).get(aid, ())
    if aid in {"kora", "pau"}:
        script = r"""
import json, pathlib, re
p = pathlib.Path.home() / '.gemini/antigravity-cli/settings.json'
d = json.loads(p.read_text(encoding='utf-8')) if p.exists() else {}
st = ''
sp = pathlib.Path.home() / 'companion/presence/self.md'
if sp.exists():
    st = sp.read_text(encoding='utf-8', errors='replace')
def g(k, default='—'):
    m = re.search(rf'^\-\s+\*\*{k}:\*\*\s*(.+)$', st, re.M)
    return m.group(1).strip() if m else default
print(json.dumps({
    'model': d.get('model', 'Gemini Helium (Medium)'),
    'self': {'humor': g('humor'), 'motor': g('motor_activo', 'agy'), 'energia': g('energia')}
}))
"""
        for ip in ips:
            try:
                proc = subprocess.run(
                    ["ssh", "-i", SSH_KEY, "-o", "ConnectTimeout=3", "-o", "BatchMode=yes", "-o", "StrictHostKeyChecking=no", f"lalo@{ip}", "python3 -"],
                    input=script, capture_output=True, text=True, timeout=6,
                )
                if proc.returncode == 0 and proc.stdout.strip():
                    jd = json.loads(proc.stdout)
                    cur = str(jd.get("model") or "Gemini Helium (Medium)")
                    opts = list(MODEL_OPTIONS)
                    if cur not in opts:
                        opts.insert(0, cur)
                    res = {"agent": aid, "current": cur, "options": opts, "readonly": False, "hint": f"{aid.title()} (Agy · aplica en próximo /new)", "self": jd.get("self") or {"humor": "—", "motor": "agy", "energia": "—"}}
                    _REMOTE_MODEL_CACHE[aid] = (now_ep, res)
                    return dict(res)
            except Exception:
                continue
        return {"agent": aid, "current": "Sin conexión", "options": ["Sin conexión"], "readonly": True, "hint": f"{aid.title()} sin conexión SSH", "self": {"humor": "sin conexión", "motor": "agy", "energia": "—"}}

    if aid == "samy":
        script = r"""
import json, pathlib, re
def rtxt(p):
    try: return p.read_text(encoding='utf-8', errors='replace')
    except Exception: return ''
self_txt = rtxt(pathlib.Path.home() / 'companion/presence/self.md')
def g(k, default='—'):
    m = re.search(rf'^\-\s+\*\*{k}:\*\*\s*(.+)$', self_txt, re.M)
    return m.group(1).strip() if m else default
motor = g('motor_activo', 'codex').lower()
ct = rtxt(pathlib.Path.home() / '.codex/config.toml')
cm = re.search(r'(?m)^\s*model\s*=\s*"([^"]+)"', ct)
ce = re.search(r'(?m)^\s*model_reasoning_effort\s*=\s*"([^"]+)"', ct)
codex_str = f"Codex: {cm.group(1) if cm else 'gpt-6.2-sol'} ({ce.group(1) if ce else 'high'})"
gt = rtxt(pathlib.Path.home() / '.grok/config.toml')
gm = re.search(r'(?m)^\s*default\s*=\s*"([^"]+)"', gt)
ge = re.search(r'(?m)^\s*default_reasoning_effort\s*=\s*"([^"]+)"', gt)
grok_str = f"Grok: {gm.group(1) if gm else 'grok-4.7'} ({ge.group(1) if ge else 'high'})"
print(json.dumps({
    'motor': motor,
    'codex': codex_str,
    'grok': grok_str,
    'self': {'humor': g('humor'), 'motor': g('motor_activo', 'codex'), 'energia': g('energia')}
}))
"""
        for ip in ips:
            try:
                proc = subprocess.run(
                    ["ssh", "-i", SSH_KEY, "-o", "ConnectTimeout=3", "-o", "BatchMode=yes", "-o", "StrictHostKeyChecking=no", f"lalo@{ip}", "python3 -"],
                    input=script, capture_output=True, text=True, timeout=6,
                )
                if proc.returncode == 0 and proc.stdout.strip():
                    d = json.loads(proc.stdout)
                    motor = str(d.get("motor") or "codex")
                    codex_s = str(d.get("codex") or "Codex: gpt-6.2-sol (high)")
                    grok_s = str(d.get("grok") or "Grok: grok-4.7 (high)")
                    cur = grok_s if motor.startswith("grok") else codex_s
                    opts = list(CODEX_MODEL_OPTIONS) + list(GROK_MODEL_OPTIONS)
                    for extra in (codex_s, grok_s):
                        if extra not in opts:
                            opts.insert(0, extra)
                    res = {
                        "agent": "samy",
                        "current": cur,
                        "options": opts,
                        "readonly": False,
                        "hint": f"Samy (305v4 · {codex_s} · {grok_s})",
                        "self": d.get("self") or {"humor": "—", "motor": motor, "energia": "—"},
                    }
                    _REMOTE_MODEL_CACHE[aid] = (now_ep, res)
                    return dict(res)
            except Exception:
                continue
        return {"agent": "samy", "current": "305v4 apagada", "options": ["305v4 apagada"], "readonly": True, "hint": "Samy (305v4 sin conexión SSH)", "self": {"humor": "apagada", "motor": "codex", "energia": "—"}}

    return get_model_config()


def set_agent_model_config(agent: str, model_name: str) -> dict[str, object]:
    aid = (agent or "kz").strip().lower()
    model_name = (model_name or "").strip()
    if not model_name or len(model_name) > 80:
        return {"ok": False, "error": "Modelo inválido"}
    if aid == "kz":
        return set_model_config(model_name)
    if aid not in {"kora", "pau", "samy"}:
        return {"ok": False, "error": "Modelo corporativo de solo lectura"}

    ips = dict(SISTERS_SSH).get(aid, ())
    if aid in {"kora", "pau"}:
        script = (
            "import json, pathlib, sys; m = sys.argv[1]; "
            "p = pathlib.Path.home() / '.gemini/antigravity-cli/settings.json'; "
            "d = json.loads(p.read_text(encoding='utf-8')) if p.exists() else {}; "
            "d['model'] = m; p.write_text(json.dumps(d, ensure_ascii=False, indent=2) + '\\n', encoding='utf-8'); "
            "print('OK')"
        )
        for ip in ips:
            try:
                proc = subprocess.run(
                    ["ssh", "-i", SSH_KEY, "-o", "ConnectTimeout=3", "-o", "BatchMode=yes", "-o", "StrictHostKeyChecking=no", f"lalo@{ip}", "python3", "-", model_name],
                    input=script, capture_output=True, text=True, timeout=7,
                )
                if proc.returncode == 0 and "OK" in proc.stdout:
                    _REMOTE_MODEL_CACHE.pop(aid, None)
                    return {"ok": True, "agent": aid, "model": model_name}
            except Exception:
                continue
        return {"ok": False, "error": f"No pude actualizar settings.json en {aid}"}

    # Samy (305v4): Codex o Grok
    mc = re.match(r"^Codex:\s*([^\s(]+)\s*\(([^)]+)\)$", model_name)
    mg = re.match(r"^Grok:\s*([^\s(]+)\s*\(([^)]+)\)$", model_name)
    if mc:
        slug, eff = mc.group(1).strip(), mc.group(2).strip()
        script = (
            "import pathlib, re, sys; slug, eff = sys.argv[1], sys.argv[2]; "
            "p = pathlib.Path.home() / '.codex/config.toml'; "
            "txt = p.read_text(encoding='utf-8') if p.exists() else ''; "
            "txt = re.sub(r'(?m)^(\\s*model\\s*=\\s*)\"[^\"]*\"', lambda m: m.group(1) + f'\"{slug}\"', txt, count=1) if re.search(r'(?m)^\\s*model\\s*=', txt) else f'model = \"{slug}\"\\n' + txt; "
            "txt = re.sub(r'(?m)^(\\s*model_reasoning_effort\\s*=\\s*)\"[^\"]*\"', lambda m: m.group(1) + f'\"{eff}\"', txt, count=1) if re.search(r'(?m)^\\s*model_reasoning_effort\\s*=', txt) else f'model_reasoning_effort = \"{eff}\"\\n' + txt; "
            "p.write_text(txt, encoding='utf-8'); print('OK')"
        )
    elif mg:
        slug, eff = mg.group(1).strip(), mg.group(2).strip()
        script = (
            "import pathlib, re, sys; slug, eff = sys.argv[1], sys.argv[2]; "
            "p = pathlib.Path.home() / '.grok/config.toml'; "
            "txt = p.read_text(encoding='utf-8') if p.exists() else ''; "
            "txt = re.sub(r'(?m)^(\\s*default\\s*=\\s*)\"[^\"]*\"', lambda m: m.group(1) + f'\"{slug}\"', txt, count=1) if re.search(r'(?m)^\\s*default\\s*=', txt) else txt + f'\\n[models]\\ndefault = \"{slug}\"\\n'; "
            "txt = re.sub(r'(?m)^(\\s*default_reasoning_effort\\s*=\\s*)\"[^\"]*\"', lambda m: m.group(1) + f'\"{eff}\"', txt, count=1) if re.search(r'(?m)^\\s*default_reasoning_effort\\s*=', txt) else txt + f'default_reasoning_effort = \"{eff}\"\\n'; "
            "p.write_text(txt, encoding='utf-8'); print('OK')"
        )
    else:
        return {"ok": False, "error": "Para Samy usa un modelo Codex: o Grok:"}

    for ip in ips:
        try:
            proc = subprocess.run(
                ["ssh", "-i", SSH_KEY, "-o", "ConnectTimeout=3", "-o", "BatchMode=yes", "-o", "StrictHostKeyChecking=no", f"lalo@{ip}", "python3", "-", slug, eff],
                input=script, capture_output=True, text=True, timeout=7,
            )
            if proc.returncode == 0 and "OK" in proc.stdout:
                _REMOTE_MODEL_CACHE.pop("samy", None)
                return {"ok": True, "agent": "samy", "model": model_name}
        except Exception:
            continue
    return {"ok": False, "error": "No pude actualizar el modelo en 305v4"}


def load_semaforo() -> dict[str, object]:
    if not SEMAFORO_FILE.exists():
        return {"level": "green", "items": []}
    try:
        data = json.loads(SEMAFORO_FILE.read_text(encoding="utf-8"))
        items = [it for it in (data.get("items") or []) if not it.get("done")]
        levels = {it.get("level", "amber") for it in items}
        if "red" in levels:
            level = "red"
        elif items:
            level = "amber"
        else:
            level = "green"
        return {"level": level, "items": items}
    except Exception:
        return {"level": "green", "items": []}


def save_semaforo(items: list[dict[str, object]]) -> dict[str, object]:
    SEMAFORO_FILE.write_text(
        json.dumps({"updated": datetime.datetime.now().isoformat(), "items": items}, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    return load_semaforo()


MEETING_SCRIPT = KZ_HOME / "scripts/kz-meeting.py"
ACTIVE_MEETING_FILE = PRESENCE / "active-meeting.json"


def _meeting_run(subcmd: str, *extra: str) -> dict[str, object]:
    try:
        res = subprocess.run(
            ["python3", str(MEETING_SCRIPT), subcmd, *extra],
            capture_output=True,
            text=True,
            timeout=15,
        )
        if res.returncode == 0 and res.stdout.strip():
            return json.loads(res.stdout.strip())
        return {"ok": False, "error": (res.stderr or res.stdout or "kz-meeting error").strip()[:300]}
    except Exception as exc:
        return {"ok": False, "error": str(exc)}


def _append_caption_fast(payload: dict[str, object]) -> dict[str, object]:
    if not ACTIVE_MEETING_FILE.exists():
        return {"ok": False, "error": "no_active_meeting"}
    try:
        act = json.loads(ACTIVE_MEETING_FILE.read_text(encoding="utf-8"))
        mdir = Path(act.get("dir", ""))
        if not mdir.is_dir():
            return {"ok": False, "error": "meeting_dir_missing"}
        text = str(payload.get("text") or "").strip()
        if not text:
            return {"ok": True, "ignored": True}
        speaker = str(payload.get("speaker") or "").strip() or "Desconocido"
        entry = {
            "ts": payload.get("ts") or datetime.datetime.now().astimezone().isoformat(timespec="seconds"),
            "epoch": float(payload.get("epoch") or datetime.datetime.now().timestamp()),
            "platform": str(payload.get("platform") or "chrome").strip(),
            "speaker": speaker,
            "text": text,
        }
        with (mdir / "captions.jsonl").open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(entry, ensure_ascii=False) + "\n")
        return {"ok": True, "meeting_id": act.get("meeting_id")}
    except Exception as exc:
        return {"ok": False, "error": str(exc)}


def recording_status() -> dict[str, object]:
    st = _meeting_run("status")
    if "recording" in st:
        return {
            "active": bool(st.get("recording")),
            "meeting_active": bool(st.get("active")),
            "meeting_id": st.get("meeting_id"),
            "parts_count": int(st.get("parts_count") or 0),
            "screenshots_count": int(st.get("screenshots_count") or 0),
            "captions_count": int(st.get("captions_count") or 0),
            "screen_watch": bool(st.get("screen_watch")),
        }
    pid_file = PRESENCE / "audio-record.pid"
    if pid_file.exists():
        try:
            pid = int(pid_file.read_text().strip())
            os.kill(pid, 0)
            return {"active": True, "pid": pid}
        except Exception:
            pass
    return {"active": False, "pid": None}


def latest_transcript() -> Path | None:
    if not BRAIN_DIR.exists():
        return None
    candidates = list(BRAIN_DIR.glob("*/.system_generated/logs/transcript.jsonl"))
    if not candidates:
        return None
    return max(candidates, key=lambda p: p.stat().st_mtime)


def _iso_to_epoch(ts: str) -> float:
    if not ts:
        return 0.0
    try:
        return datetime.datetime.fromisoformat(ts.replace("Z", "+00:00")).timestamp()
    except Exception:
        return 0.0


def load_casaz_sent_messages() -> list[dict[str, object]]:
    out: list[dict[str, object]] = []
    if LALO_LOG_FILE.exists():
        for idx, line in enumerate(read_text(LALO_LOG_FILE).splitlines()):
            line = line.strip()
            if not line:
                continue
            try:
                ev = json.loads(line)
                txt = ev.get("text", "")
                room = ev.get("room") or ("private" if txt.startswith("[Cuarto Privado") else "main")
                out.append({
                    "id": f"cz-{ev.get('ts', idx)}",
                    "role": "user",
                    "text": txt,
                    "ts": ev.get("ts", ""),
                    "_epoch": _iso_to_epoch(ev.get("ts", "")),
                    "via": "Casa Z",
                    "room": room,
                })
            except Exception:
                continue
    return out


_OP_MSG_RE = re.compile(
    r"(latido silencioso|sensor de bitbucket|despertador (del tubo )?rearmado|"
    r"buzones en calma|sin encargo en buzones|bajo\s+p0\.\d+|watchdog|sla_|"
    r"peam-(backend|frontend)#\d+|hm-\d+|tridente|bitácora|deploy|desplegado)",
    re.I,
)
_PRIV_SIG_RE = re.compile(r"^\[[^\]]*🌙\]")


def _assign_rooms_and_trim(
    msgs: list[dict[str, object]], limit: int = 60, priv_limit: int = 40
) -> list[dict[str, object]]:
    last_user_room = "main"
    last_priv_ep = 0.0
    priv_replies = 0
    for m in msgs:
        ep = float(m.get("_epoch", 0.0) or 0.0)
        if m.get("role") == "user":
            r = str(m.get("room") or "main")
            m["room"] = r
            last_user_room = r
            if r == "private":
                last_priv_ep = ep
                priv_replies = 0
        else:
            txt = str(m.get("text") or "").strip()
            if _PRIV_SIG_RE.match(txt):
                m["room"] = "private"
            elif last_user_room == "private":
                if _OP_MSG_RE.search(txt):
                    m["room"] = "main"
                    last_user_room = "main"
                elif priv_replies == 0 or (
                    last_priv_ep <= 0 or ep <= 0 or (ep - last_priv_ep) <= 1500
                ):
                    m["room"] = "private"
                    priv_replies += 1
                else:
                    m["room"] = "main"
                    last_user_room = "main"
            else:
                m["room"] = "main"

    if is_melc_on():
        msgs = [m for m in msgs if m.get("room") != "private"]

    main_msgs = [m for m in msgs if m.get("room") != "private"][-limit:]
    priv_msgs = [m for m in msgs if m.get("room") == "private"][-priv_limit:]
    merged = main_msgs + priv_msgs
    merged.sort(key=lambda m: (float(m.get("_epoch", 0.0) or 0.0), str(m.get("id", ""))))
    return merged


def load_chat_messages(limit: int = 90) -> dict[str, object]:
    tpath = latest_transcript()
    if not tpath:
        return {"conversation_id": None, "messages": []}
    conv_id = tpath.parents[2].name
    msgs: list[dict[str, object]] = []
    try:
        with tpath.open("r", encoding="utf-8", errors="replace") as fh:
            for line in fh:
                line = line.strip()
                if not line:
                    continue
                try:
                    ev = json.loads(line)
                except json.JSONDecodeError:
                    continue
                ev_type = ev.get("type")
                source = ev.get("source")
                ts = ev.get("created_at", "")
                step = ev.get("step_index", 0)

                if ev_type == "USER_INPUT" and source == "USER_EXPLICIT":
                    raw = ev.get("content") or ""
                    m = USER_REQ_RE.search(raw)
                    if not m:
                        continue
                    text = m.group(1).strip()
                    if not text or "<SYSTEM_MESSAGE>" in text:
                        continue
                    msgs.append({
                        "id": f"t-{step}",
                        "role": "user",
                        "text": text,
                        "ts": ts,
                        "_epoch": _iso_to_epoch(ts),
                        "via": "CLI",
                    })
                elif ev_type == "PLANNER_RESPONSE" and source == "MODEL":
                    text = (ev.get("content") or "").strip()
                    if not text:
                        continue
                    msgs.append({
                        "id": f"t-{step}",
                        "role": "kz",
                        "text": text,
                        "ts": ts,
                        "_epoch": _iso_to_epoch(ts),
                    })
    except OSError:
        pass

    # Intercalar mensajes enviados desde Casa Z (que entran por inbox-lalo.md)
    cz_msgs = load_casaz_sent_messages()
    if cz_msgs:
        msgs.extend(cz_msgs)
        msgs.sort(key=lambda m: (float(m.get("_epoch", 0.0)), str(m.get("id", ""))))

    # Etiquetar room ("private" vs "main") sin arrastrar latidos/sensores al Cuarto Privado
    trimmed = _assign_rooms_and_trim(msgs, limit=limit, priv_limit=40)
    for m in trimmed:
        m.pop("_epoch", None)
    return {
        "conversation_id": conv_id,
        "messages": trimmed,
        "voice_id": read_text(LAST_VOICE_ID).strip() if LAST_VOICE_WAV.exists() else "",
    }


def _media_kind(name_or_url: str) -> str:
    ext = Path(urllib.parse.unquote(name_or_url)).suffix.lower()
    return "video" if ext in VIDEO_EXTS else "image"


def _stage_file_for(agent: str) -> Path:
    aid = agent.strip().lower()
    if aid == "kz" or aid not in SISTER_IDS:
        return STAGE_FILE
    return PRESENCE / f"app-stage-{aid}.json"


def list_gallery(agent: str = "kz") -> dict[str, object]:
    aid = agent.strip().lower()
    melc = is_melc_on()
    if aid not in SISTER_IDS:
        g = list_gallery("kz")
        g["has_private_room"] = False
        g["agent"] = aid
        return g

    is_kz = aid == "kz"
    base_dir = ME_DIR if is_kz else (SISTERS_MEDIA_CACHE / aid)
    url_prefix = "/media" if is_kz else f"/sister-media/{aid}"
    allowed = ["safe"] if melc else ["safe", "private", "intimate"]
    items: list[dict[str, str]] = []

    for folder in allowed:
        d = base_dir / folder
        if not d.exists():
            continue
        for p in sorted(d.iterdir(), key=lambda x: x.stat().st_mtime, reverse=True):
            if p.is_file() and p.suffix.lower() in MEDIA_EXTS:
                items.append({
                    "category": folder,
                    "name": p.name,
                    "kind": "video" if p.suffix.lower() in VIDEO_EXTS else "image",
                    "url": f"{url_prefix}/{folder}/{urllib.parse.quote(p.name)}",
                })

    stage_path = _stage_file_for(aid)
    stage = {}
    if stage_path.exists():
        try:
            stage = json.loads(stage_path.read_text(encoding="utf-8"))
        except Exception:
            stage = {}
    current_url = stage.get("url")
    if melc and current_url and not current_url.startswith(f"{url_prefix}/safe/"):
        current_url = None
    if current_url and not any(it["url"] == current_url for it in items):
        current_url = None
    if not current_url:
        if is_kz:
            preferred = ME_DIR / "safe" / "20261201-numero-uno-faldita.jpg"
            if preferred.exists():
                current_url = "/media/safe/20261201-numero-uno-faldita.jpg"
        if not current_url and items:
            current_url = items[0]["url"]
    return {
        "agent": aid,
        "has_private_room": True,
        "melc": melc,
        "current_url": current_url,
        "current_kind": _media_kind(current_url or ""),
        "caption": "" if melc else stage.get("caption", ""),
        "items": items,
    }


INBOX_MSG_SPLIT_RE = re.compile(r"(?=^## (?:\d{4}-\d{2}-\d{2}\s+)?\d{1,2}:\d{2}\b)", re.M)


def _split_inbox_blocks(text: str) -> list[str]:
    blocks = [b.strip() for b in INBOX_MSG_SPLIT_RE.split(text) if b.strip().startswith("## ")]
    if not blocks:
        blocks = [b.strip() for b in re.split(r"(?=^## )", text, flags=re.M) if b.strip().startswith("## ")]
    return blocks


def load_inboxes(limit: int = 20) -> list[dict[str, str]]:
    entries: list[tuple[float, dict[str, str]]] = []
    today = datetime.date.today()
    for p in sorted(SOCIAL.glob("inbox-*.md")):
        if p.name == "inbox-lalo.md":
            continue
        try:
            file_date = datetime.date.fromtimestamp(p.stat().st_mtime)
        except OSError:
            file_date = today
        text = read_text(p)
        tail = _split_inbox_blocks(text)[-8:]
        cur_date = file_date
        next_hm: tuple[int, int] | None = None
        for idx in range(len(tail) - 1, -1, -1):
            b = tail[idx]
            lines = b.splitlines()
            header = lines[0].lstrip("# ").strip()
            body = " ".join(
                l.strip() for l in lines[1:]
                if l.strip() and not l.strip().startswith("—") and not l.strip().startswith("#")
            )
            if not body:
                body = " ".join(l.strip() for l in lines[1:] if l.strip() and not l.strip().startswith("—"))
            m_full = re.search(r"(\d{4}-\d{2}-\d{2})\s+(\d{1,2}):(\d{2})", header)
            if m_full:
                try:
                    dt = datetime.datetime.strptime(f"{m_full.group(1)} {m_full.group(2)}:{m_full.group(3)}", "%Y-%m-%d %H:%M")
                    cur_date = dt.date()
                    next_hm = (dt.hour, dt.minute)
                    ep = dt.astimezone().timestamp() + (idx * 0.001)
                except Exception:
                    ep = float(idx)
            else:
                m_hm = re.search(r"(\d{1,2}):(\d{2})", header)
                if m_hm:
                    h, mn = int(m_hm.group(1)), int(m_hm.group(2))
                    if next_hm is not None and (h, mn) > next_hm:
                        cur_date = cur_date - datetime.timedelta(days=1)
                    next_hm = (h, mn)
                    ep = datetime.datetime(cur_date.year, cur_date.month, cur_date.day, h, mn).astimezone().timestamp() + (idx * 0.001)
                else:
                    ep = float(p.stat().st_mtime) - ((len(tail) - idx) * 60)
            entries.append((ep, {
                "source": p.stem.replace("inbox-", ""),
                "header": header,
                "body": body[:240],
                "mtime": str(int(ep)),
            }))
    entries.sort(key=lambda pair: pair[0], reverse=True)
    return [item for _, item in entries[:limit]]


def _active_sisters_from_form(form: dict[str, str]) -> list[str]:
    inactive_tokens = (
        "dormid", "dormir", "apagad", "inactiv", "reposo",
        "descans", "cierre nocturno", "offline", "pausad",
    )
    active_list: list[str] = ["kz"]
    for sid in ("kora", "pau", "samy"):
        st = form.get(sid, "")
        low = st.lower()
        if st and not any(tok in low for tok in inactive_tokens):
            active_list.append(sid)
    return active_list


def _infer_media_privacy(url: str) -> str:
    if "/intimate/" in url:
        return "intimate"
    if "/private/" in url:
        return "private"
    return "safe"


def _sanitize_sala_media(url: str) -> str:
    u = (url or "").strip()
    if not u:
        return ""
    if ".." in u:
        return ""
    if u.startswith("/media/") or u.startswith("/sister-media/"):
        return u
    return ""


def load_sala_messages(limit: int = 80) -> dict[str, object]:
    melc = is_melc_on()
    form = parse_kv(PRESENCE / "formacion.mode")
    active_sisters = _active_sisters_from_form(form)
    msgs: list[dict[str, object]] = []
    if SALA_FILE.exists():
        for line in read_text(SALA_FILE).splitlines():
            line = line.strip()
            if not line:
                continue
            try:
                obj = json.loads(line)
            except json.JSONDecodeError:
                continue
            author = str(obj.get("author") or "lalo").strip().lower()
            if author not in SALA_AUTHORS:
                continue
            media_url = _sanitize_sala_media(str(obj.get("media_url") or ""))
            media_privacy = str(obj.get("media_privacy") or _infer_media_privacy(media_url))
            media_hidden = False
            if melc and media_url and media_privacy != "safe":
                media_url = ""
                media_hidden = True
            msgs.append({
                "id": str(obj.get("id") or f"sala-{len(msgs)}"),
                "ts": str(obj.get("ts") or ""),
                "author": author,
                "label": str(obj.get("label") or SALA_AUTHORS.get(author, author)),
                "role": "user" if author == "lalo" else "assistant",
                "text": str(obj.get("text") or ""),
                "media_url": media_url,
                "media_privacy": media_privacy,
                "media_hidden_melc": media_hidden,
            })
    return {
        "messages": msgs[-limit:],
        "melc": melc,
        "active_sisters": active_sisters,
        "active_labels": [SALA_AUTHORS[s] for s in active_sisters if s in SALA_AUTHORS],
    }


def _dispatch_sala_wake_async(
    author: str,
    label: str,
    text: str,
    media_url: str,
    active_sisters: list[str],
) -> list[str]:
    """Despierta hermanas activas al llegar mensaje a La Sala (con guarda anti-tormenta)."""
    targets: list[str] = []
    if author == "lalo":
        targets = list(active_sisters)
    elif author in SISTER_IDS:
        low = text.lower()
        if "@todas" in low:
            targets = [s for s in active_sisters if s != author]
        else:
            for sid in active_sisters:
                if sid != author and f"@{sid}" in low:
                    targets.append(sid)
    if not targets:
        return []

    now_hhmm = datetime.datetime.now().strftime("%H:%M")
    snippet = text.strip()
    if media_url:
        snippet = f"{snippet} [📷 {media_url}]".strip()
    msg_script = KZ_HOME / "scripts" / "kz-msg.sh"

    if "kz" in targets:
        SOCIAL.mkdir(parents=True, exist_ok=True)
        with (SOCIAL / "inbox-lalo.md").open("a", encoding="utf-8") as fh:
            fh.write(
                f"\n## {now_hhmm} — {label} (La Sala)\n\n"
                f"{snippet}\n\n"
                f"*(Responde en La Sala con `~/kz/scripts/kz-sala.sh post kz \"...\"` tras leer `kz-sala.sh read`)*\n\n— {label}\n"
            )

    remote_targets = [s for s in targets if s != "kz"]
    if remote_targets:
        body = (
            f"[La Sala · {label}] {snippet}\n"
            f"(Lee contexto con `kz-sala.sh read` y responde en el hilo común con `kz-sala.sh post <tu_id> \"...\"`)"
        )
        def _send_one(sid: str) -> None:
            env = os.environ.copy()
            env["KZ_NO_SLA"] = "1"
            try:
                subprocess.run(
                    [str(msg_script), sid, body],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    timeout=18,
                    env=env,
                    check=False,
                )
            except (OSError, subprocess.TimeoutExpired):
                pass
        for sid in remote_targets:
            threading.Thread(target=_send_one, args=(sid,), daemon=True).start()

    return targets


def load_agents_summary(form: dict[str, str]) -> list[dict[str, object]]:
    out: list[dict[str, object]] = []
    active_sisters = _active_sisters_from_form(form)
    for meta in AGENTS_META:
        aid = meta["id"]
        if aid == "sala":
            status = "Despiertas: " + ", ".join(SALA_AUTHORS[s] for s in active_sisters if s in SALA_AUTHORS)
            active = True
        else:
            status = form.get(aid, "")
            low = status.lower()
            inactive_tokens = (
                "dormid", "dormir", "apagad", "inactiv", "reposo",
                "descans", "cierre nocturno", "offline", "pausad",
            )
            active = True if aid == "kz" else (bool(status) and not any(tok in low for tok in inactive_tokens))
        inbox_name = meta.get("inbox") or ""
        inbox_size = 0
        last_mtime = 0
        if inbox_name:
            p = SOCIAL / inbox_name
            if p.exists():
                try:
                    st = p.stat()
                    inbox_size = int(st.st_size)
                    last_mtime = int(st.st_mtime)
                except OSError:
                    pass
        out.append({
            "id": aid,
            "label": meta["label"],
            "kind": meta["kind"],
            "desc": meta["desc"],
            "active": active,
            "status": status,
            "inbox_size": inbox_size,
            "last_mtime": last_mtime,
        })
    return out


def _parse_inbox_header_epoch(header: str, fallback_date: datetime.date, seq: int) -> float:
    m_full = re.search(r"(\d{4}-\d{2}-\d{2})\s+(\d{1,2}):(\d{2})", header)
    if m_full:
        try:
            dt = datetime.datetime.strptime(f"{m_full.group(1)} {m_full.group(2)}:{m_full.group(3)}", "%Y-%m-%d %H:%M")
            return dt.astimezone().timestamp() + (seq * 0.001)
        except Exception:
            pass
    m_hm = re.search(r"(\d{1,2}):(\d{2})", header)
    if m_hm:
        try:
            dt = datetime.datetime(
                fallback_date.year, fallback_date.month, fallback_date.day,
                int(m_hm.group(1)), int(m_hm.group(2)),
            )
            return dt.astimezone().timestamp() + (seq * 0.001)
        except Exception:
            pass
    return float(seq)


_REMOTE_TRANSCRIPT_CACHE: dict[str, tuple[float, list[dict[str, object]], str]] = {}
_REMOTE_CACHE_TTL = 4.0

_REMOTE_AGY_SCRIPT = r"""
import glob, json, os, re, sys
from pathlib import Path
limit = int(sys.argv[1]) if len(sys.argv) > 1 else 60
cands = list(Path.home().glob(".gemini/antigravity-cli/brain/*/.system_generated/logs/transcript.jsonl"))
if not cands:
    print(json.dumps({"conv_id": "", "messages": []}))
    raise SystemExit(0)
tpath = max(cands, key=lambda p: p.stat().st_mtime)
conv_id = tpath.parent.parent.parent.name
user_req_re = re.compile(r"<USER_REQUEST>\s*(.*?)\s*</USER_REQUEST>", re.S)
msgs = []
with tpath.open("r", encoding="utf-8", errors="ignore") as fh:
    for line in fh:
        line = line.strip()
        if not line:
            continue
        try:
            ev = json.loads(line)
        except Exception:
            continue
        etype = ev.get("type")
        source = ev.get("source")
        content = ev.get("content") or ""
        ts = ev.get("created_at") or ""
        step = ev.get("step_index")
        if etype == "USER_INPUT" and source == "USER_EXPLICIT":
            m = user_req_re.search(content)
            if not m:
                continue
            text = m.group(1).strip()
            if not text or "<SYSTEM_MESSAGE>" in text:
                continue
            msgs.append({"id": f"u-{step}", "role": "user", "text": text, "ts": ts})
        elif etype == "PLANNER_RESPONSE":
            text = content.strip()
            if text:
                msgs.append({"id": f"a-{step}", "role": "agent", "text": text, "ts": ts})
print(json.dumps({"conv_id": conv_id, "messages": msgs[-limit:]}, ensure_ascii=False))
"""


def _fetch_remote_agy_transcript(agent: str, limit: int = 60) -> tuple[list[dict[str, object]], str, bool]:
    now_ep = datetime.datetime.now().timestamp()
    cached = _REMOTE_TRANSCRIPT_CACHE.get(agent)
    if cached and (now_ep - cached[0]) < _REMOTE_CACHE_TTL:
        return list(cached[1]), cached[2], True

    ips_map = dict(SISTERS_SSH)
    ips = ips_map.get(agent, ())
    for ip in ips:
        try:
            proc = subprocess.run(
                [
                    "ssh",
                    "-i", SSH_KEY,
                    "-o", "ConnectTimeout=3",
                    "-o", "BatchMode=yes",
                    "-o", "StrictHostKeyChecking=no",
                    f"lalo@{ip}",
                    f"python3 - {limit}",
                ],
                input=_REMOTE_AGY_SCRIPT,
                capture_output=True,
                text=True,
                timeout=7,
            )
            if proc.returncode == 0 and proc.stdout.strip():
                data = json.loads(proc.stdout)
                raw_msgs = data.get("messages") or []
                conv_id = str(data.get("conv_id") or "")
                _REMOTE_TRANSCRIPT_CACHE[agent] = (now_ep, raw_msgs, conv_id)
                return list(raw_msgs), conv_id, True
        except Exception:
            continue
    return [], "", False


_REMOTE_SAMY_SCRIPT = r"""
import json, pathlib, re, sys, datetime
limit = int(sys.argv[1]) if len(sys.argv) > 1 else 60
home = pathlib.Path.home()

# 1. Último rollout de Codex
codex_root = home / '.codex' / 'sessions'
codex_best = None
if codex_root.exists():
    cands = sorted(codex_root.rglob('rollout-*.jsonl'), key=lambda p: p.stat().st_mtime, reverse=True)
    for c in cands[:8]:
        try:
            head = c.read_text(encoding='utf-8', errors='ignore')[:4000]
            if '/home/lalo/companion' in head or '[Samy]' in head or 'Samy' in head:
                codex_best = c
                break
        except Exception:
            continue
    if codex_best is None and cands:
        codex_best = cands[0]

# 2. Último chat_history de Grok
grok_root = home / '.grok' / 'sessions' / '%2Fhome%2Flalo%2Fcompanion'
grok_best = None
if grok_root.exists():
    gcands = sorted(grok_root.glob('*/chat_history.jsonl'), key=lambda p: p.stat().st_mtime, reverse=True)
    if gcands:
        grok_best = gcands[0]

c_mt = codex_best.stat().st_mtime if codex_best else 0
g_mt = grok_best.stat().st_mtime if grok_best else 0

msgs = []
conv_id = ''
engine = 'none'

if c_mt >= g_mt and codex_best:
    engine = 'codex'
    conv_id = 'codex:' + codex_best.stem[-12:]
    skip_prefixes = ('# AGENTS.md', '<INSTRUCTIONS>', '<environment_context>', '<permissions instructions>', '<turn_aborted>', '<collaboration_mode>')
    for idx, line in enumerate(codex_best.read_text(encoding='utf-8', errors='ignore').splitlines()):
        line = line.strip()
        if not line: continue
        try: o = json.loads(line)
        except Exception: continue
        if o.get('type') != 'response_item': continue
        pl = o.get('payload') or {}
        if pl.get('type') != 'message': continue
        role = pl.get('role')
        if role not in ('user', 'assistant'): continue
        if role == 'assistant' and pl.get('phase') == 'commentary': continue
        parts = []
        for c in (pl.get('content') or []):
            if isinstance(c, dict) and c.get('type') in ('input_text', 'output_text', 'text'):
                t = str(c.get('text') or '').strip()
                if t: parts.append(t)
        txt = '\n'.join(parts).strip()
        if not txt or txt.startswith(skip_prefixes): continue
        ts = str(o.get('timestamp') or '')
        msgs.append({'id': f'samy-c-{idx}', 'role': 'user' if role == 'user' else 'agent', 'text': txt, 'ts': ts})
elif grok_best:
    engine = 'grok'
    conv_id = 'grok:' + grok_best.parent.name[:8]
    uq_re = re.compile(r'<user_query>\s*(.*?)\s*</user_query>', re.S)
    base_ts = datetime.datetime.fromtimestamp(g_mt, tz=datetime.timezone.utc).isoformat()
    for idx, line in enumerate(grok_best.read_text(encoding='utf-8', errors='ignore').splitlines()):
        line = line.strip()
        if not line: continue
        try: o = json.loads(line)
        except Exception: continue
        t = o.get('type')
        if t == 'assistant':
            c = o.get('content')
            if isinstance(c, str):
                txt = c.strip()
            elif isinstance(c, list):
                txt = '\n'.join(b.get('text', '') for b in c if isinstance(b, dict) and b.get('type') == 'text').strip()
            else:
                txt = ''
            if txt:
                msgs.append({'id': f'samy-g-{idx}', 'role': 'agent', 'text': txt, 'ts': base_ts})
        elif t == 'user' and not o.get('synthetic_reason'):
            c = o.get('content')
            raw = c if isinstance(c, str) else '\n'.join(b.get('text', '') for b in (c or []) if isinstance(b, dict) and b.get('type') == 'text')
            m = uq_re.search(raw or '')
            txt = (m.group(1) if m else (raw or '')).strip()
            if not txt or txt.startswith('<monitor-event') or txt.startswith('<system-reminder'):
                continue
            msgs.append({'id': f'samy-g-{idx}', 'role': 'user', 'text': txt, 'ts': base_ts})

print(json.dumps({'conv_id': conv_id, 'engine': engine, 'messages': msgs[-limit:]}, ensure_ascii=False))
"""


def _fetch_remote_samy_transcript(limit: int = 60) -> tuple[list[dict[str, object]], str, bool]:
    now_ep = datetime.datetime.now().timestamp()
    cached = _REMOTE_TRANSCRIPT_CACHE.get("samy")
    if cached and (now_ep - cached[0]) < _REMOTE_CACHE_TTL:
        return list(cached[1]), cached[2], True

    ips = dict(SISTERS_SSH).get("samy", ())
    for ip in ips:
        try:
            proc = subprocess.run(
                [
                    "ssh", "-i", SSH_KEY,
                    "-o", "ConnectTimeout=3", "-o", "BatchMode=yes", "-o", "StrictHostKeyChecking=no",
                    f"lalo@{ip}", f"python3 - {limit}",
                ],
                input=_REMOTE_SAMY_SCRIPT,
                capture_output=True, text=True, timeout=8,
            )
            if proc.returncode == 0 and proc.stdout.strip():
                data = json.loads(proc.stdout)
                raw_msgs = data.get("messages") or []
                conv_id = str(data.get("conv_id") or "")
                _REMOTE_TRANSCRIPT_CACHE["samy"] = (now_ep, raw_msgs, conv_id)
                return list(raw_msgs), conv_id, True
        except Exception:
            continue
    return [], "", False


def _load_nemo_transcript(limit: int = 60) -> tuple[list[dict[str, object]], str]:
    proj = Path.home() / ".claude" / "projects" / "-home-lalo-nemo"
    if not proj.exists():
        return [], ""
    cands = sorted(proj.glob("*.jsonl"), key=lambda p: p.stat().st_mtime, reverse=True)
    if not cands:
        return [], ""
    tpath = cands[0]
    conv_id = tpath.stem
    msgs: list[dict[str, object]] = []
    try:
        with tpath.open("r", encoding="utf-8", errors="ignore") as fh:
            for idx, line in enumerate(fh):
                line = line.strip()
                if not line:
                    continue
                try:
                    ev = json.loads(line)
                except Exception:
                    continue
                t = ev.get("type")
                if t not in ("user", "assistant"):
                    continue
                msg = ev.get("message") or {}
                c = msg.get("content")
                if isinstance(c, str):
                    txt = c.strip()
                elif isinstance(c, list):
                    txt = "\n".join(
                        b.get("text", "") for b in c
                        if isinstance(b, dict) and b.get("type") == "text"
                    ).strip()
                else:
                    txt = ""
                if not txt or txt.startswith("<") or txt.startswith("[Request interrupted"):
                    continue
                ts = str(ev.get("timestamp") or "")
                msgs.append({
                    "id": f"nemo-{idx}",
                    "role": "user" if t == "user" else "agent",
                    "text": txt,
                    "ts": ts,
                })
    except OSError:
        pass
    return msgs[-limit:], conv_id


def load_agent_messages(agent: str, limit: int = 60) -> dict[str, object]:
    aid = agent.strip().lower()
    if aid == "kz":
        return load_chat_messages(limit=limit)
    meta = AGENTS_BY_ID.get(aid)
    if not meta:
        return {"ok": False, "error": f"Agente desconocido: {agent}", "messages": []}

    form = parse_kv(PRESENCE / "formacion.mode")
    msgs: list[dict[str, object]] = []
    conv_id = ""
    source_mode = "live"

    if aid in {"pau", "kora", "samy"}:
        if aid == "samy":
            raw, conv_id, reachable = _fetch_remote_samy_transcript(limit=limit)
        else:
            raw, conv_id, reachable = _fetch_remote_agy_transcript(aid, limit=limit)
        if reachable:
            for m in raw:
                ts_iso = str(m.get("ts") or "")
                role = str(m.get("role") or "agent")
                msgs.append({
                    "id": str(m.get("id") or ""),
                    "role": role,
                    "sender": "Lalo" if role == "user" else meta["label"],
                    "text": str(m.get("text") or ""),
                    "ts": ts_iso,
                    "_epoch": _iso_to_epoch(ts_iso),
                    "room": "main",
                })
        else:
            source_mode = "offline"
    elif aid == "nemo":
        raw, conv_id = _load_nemo_transcript(limit=limit)
        for m in raw:
            ts_iso = str(m.get("ts") or "")
            role = str(m.get("role") or "agent")
            msgs.append({
                "id": str(m.get("id") or ""),
                "role": role,
                "sender": "Lalo" if role == "user" else meta["label"],
                "text": str(m.get("text") or ""),
                "ts": ts_iso,
                "_epoch": _iso_to_epoch(ts_iso),
                "room": "main",
            })
    else:
        source_mode = "inbox"
        inbox_path = SOCIAL / meta["inbox"] if meta.get("inbox") else None
        today = datetime.date.today()
        if inbox_path and inbox_path.exists():
            try:
                file_date = datetime.date.fromtimestamp(inbox_path.stat().st_mtime)
            except OSError:
                file_date = today
            text = read_text(inbox_path)
            blocks = _split_inbox_blocks(text)
            tail = blocks[-limit:]
            parsed_tail: list[tuple[int, str, str, float]] = []
            cur_date = file_date
            next_hm: tuple[int, int] | None = None
            for idx in range(len(tail) - 1, -1, -1):
                b = tail[idx]
                lines = b.splitlines()
                header = lines[0].lstrip("# ").strip()
                body_lines = [l for l in lines[1:] if l.strip() and not re.match(r"^—\s*(Pau|Kora|Samy|Nemo|Cyrus|Tridente|CP)\b", l.strip())]
                body = "\n".join(body_lines).strip()
                if not body:
                    continue
                m_full = re.search(r"(\d{4}-\d{2}-\d{2})\s+(\d{1,2}):(\d{2})", header)
                if m_full:
                    try:
                        dt = datetime.datetime.strptime(f"{m_full.group(1)} {m_full.group(2)}:{m_full.group(3)}", "%Y-%m-%d %H:%M")
                        cur_date = dt.date()
                        next_hm = (dt.hour, dt.minute)
                        ep = dt.astimezone().timestamp() + (idx * 0.001)
                    except Exception:
                        ep = float(idx)
                else:
                    m_hm = re.search(r"(\d{1,2}):(\d{2})", header)
                    if m_hm:
                        h, mn = int(m_hm.group(1)), int(m_hm.group(2))
                        if next_hm is not None and (h, mn) > next_hm:
                            cur_date = cur_date - datetime.timedelta(days=1)
                        next_hm = (h, mn)
                        ep = datetime.datetime(cur_date.year, cur_date.month, cur_date.day, h, mn).astimezone().timestamp() + (idx * 0.001)
                    else:
                        ep = datetime.datetime(cur_date.year, cur_date.month, cur_date.day, 0, 0).astimezone().timestamp() + (idx * 0.001)
                parsed_tail.append((idx, header, body, ep))
            for idx, header, body, ep in reversed(parsed_tail):
                msgs.append({
                    "id": f"in-{aid}-{idx}",
                    "role": "agent",
                    "sender": meta["label"],
                    "header": header,
                    "text": body,
                    "ts": header.split("—")[0].strip(),
                    "_epoch": ep,
                    "room": "main",
                })

    if AGENT_LOG_FILE.exists():
        lines = read_text(AGENT_LOG_FILE).splitlines()[-200:]
        for idx, line in enumerate(lines):
            if not line.strip():
                continue
            try:
                ev = json.loads(line)
                if ev.get("agent") != aid:
                    continue
                ts_iso = str(ev.get("ts") or "")
                msgs.append({
                    "id": f"out-{aid}-{ts_iso}-{idx}",
                    "role": "user",
                    "sender": "Lalo",
                    "text": str(ev.get("text") or ""),
                    "ts": ts_iso,
                    "ok": bool(ev.get("ok", True)),
                    "via": "Casa Z",
                    "_epoch": _iso_to_epoch(ts_iso),
                    "room": str(ev.get("room") or "main"),
                })
            except Exception:
                continue

    msgs.sort(key=lambda m: (float(m.get("_epoch", 0.0)), str(m.get("id", ""))))
    if aid in SISTER_IDS:
        trimmed = _assign_rooms_and_trim(msgs, limit=limit, priv_limit=40)
    else:
        trimmed = msgs[-limit:]
    for m in trimmed:
        m.pop("_epoch", None)

    return {
        "ok": True,
        "agent": aid,
        "meta": meta,
        "conversation_id": conv_id,
        "source_mode": source_mode,
        "fleet_status": form.get(aid, ""),
        "messages": trimmed,
    }


def load_quick_actions(melc: bool) -> list[dict[str, object]]:
    if not QUICK_FILE.exists():
        return []
    try:
        data = json.loads(QUICK_FILE.read_text(encoding="utf-8"))
        groups = data.get("groups") or []
        return [g for g in groups if not (melc and g.get("private"))]
    except Exception:
        return []


def load_private_zones(melc: bool) -> dict[str, object] | None:
    if melc or not PRIVATE_ZONES_FILE.exists():
        return None
    try:
        return json.loads(PRIVATE_ZONES_FILE.read_text(encoding="utf-8"))
    except Exception:
        return None


def load_private_maps(melc: bool) -> dict[str, list[dict[str, object]]]:
    if melc or not PRIVATE_MAPS_FILE.exists():
        return {}
    try:
        data = json.loads(PRIVATE_MAPS_FILE.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def get_audio_mode(en_call: bool) -> str:
    if en_call:
        return "call"
    voz = parse_kv(VOZ_MODE_FILE)
    if voz.get("active", "0") == "1":
        return "voice"
    return "free"


def _sync_en_call_files(val: str) -> None:
    fmode = PRESENCE / "formacion.mode"
    if fmode.exists():
        txt = fmode.read_text(encoding="utf-8")
        if re.search(r"^en_call=", txt, flags=re.M):
            txt = re.sub(r"^en_call=.*$", f"en_call={val}", txt, flags=re.M)
        else:
            txt = txt.rstrip() + f"\nen_call={val}\n"
        fmode.write_text(txt, encoding="utf-8")
    ctx = PRESENCE / "context.md"
    if ctx.exists():
        ctxt = ctx.read_text(encoding="utf-8")
        new_ctxt = re.sub(r"^\- \*\*en_call:\*\* (?:yes|no)", f"- **en_call:** {val}", ctxt, count=1, flags=re.M)
        if new_ctxt != ctxt:
            ctx.write_text(new_ctxt, encoding="utf-8")


def get_state() -> dict[str, object]:
    self_data = parse_self()
    form = parse_kv(PRESENCE / "formacion.mode")
    melc = is_melc_on()
    en_call = form.get("en_call", "no") == "yes"
    voz_on = parse_kv(VOZ_MODE_FILE).get("active", "0") == "1"
    return {
        "version": "0.4.0",
        "melc": melc,
        "en_call": en_call,
        "voz": voz_on,
        "audio_mode": get_audio_mode(en_call),
        "control": form.get("control", "normal"),
        "recording": recording_status(),
        "model": get_model_config(),
        "semaforo": load_semaforo(),
        "quick_actions": load_quick_actions(melc),
        "private_zones": load_private_zones(melc),
        "private_maps": load_private_maps(melc),
        "agents": load_agents_summary(form),
        "self": {
            "humor": self_data.get("humor", ""),
            "energia": self_data.get("energia", ""),
            "cercania": self_data.get("cercania", ""),
            "motor": self_data.get("motor_activo", "agy"),
            "forma": self_data.get("forma_actual", ""),
        },
        "fleet": {
            "kz": form.get("kz", ""),
            "kora": form.get("kora", ""),
            "pau": form.get("pau", ""),
            "samy": form.get("samy", ""),
            "nemo": form.get("nemo", ""),
            "cyrus": form.get("cyrus", ""),
            "tridente": form.get("tridente", ""),
        },
        "hardware": {
            "h310": form.get("hardware_h310", ""),
            "pavilion": form.get("hardware_pavilion", ""),
            "antix": form.get("hardware_antix", ""),
            "305v4": form.get("hardware_305v4", ""),
            "zte": form.get("hardware_zte", ""),
        },
        "gallery": list_gallery(),
        "inboxes": load_inboxes(),
        "now": datetime.datetime.now().strftime("%H:%M:%S"),
    }


SISTERS_SSH: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("pau", ("100.89.240.89",)),
    ("kora", ("100.105.243.13", "192.168.1.237", "192.168.1.236")),
    ("samy", ("100.81.73.33", "192.168.1.220", "192.168.1.96")),
)
SSH_KEY = str(Path.home() / ".ssh" / "id_ed25519_h310mh20")


def _broadcast_sisters_async(kind: str, val: str, msg: str) -> None:
    """Propaga en segundo plano el estado de Casa Z (en_call, voz, melc) a hermanas activas."""
    now_hhmm = datetime.datetime.now().strftime("%H:%M")
    now_iso = datetime.datetime.now().isoformat()
    entry = f"\n## {now_hhmm} — Casa Z (Lalo)\n\n{msg}\n\n— Casa Z\n"
    if kind == "en_call":
        sync_cmd = (
            f"mkdir -p ~/companion/presence/social; "
            f"if [ -f ~/companion/presence/formacion.mode ]; then "
            f"  if grep -q '^en_call=' ~/companion/presence/formacion.mode; then "
            f"    sed -i 's/^en_call=.*/en_call={val}/' ~/companion/presence/formacion.mode; "
            f"  else printf '\\nen_call={val}\\n' >> ~/companion/presence/formacion.mode; fi; "
            f"fi; "
            f"if [ -f ~/companion/presence/context.md ]; then "
            f"  sed -i 's/^- \\*\\*en_call:\\*\\*.*/- **en_call:** {val}/' ~/companion/presence/context.md; "
            f"fi; "
        )
    elif kind == "voz":
        sync_cmd = (
            f"mkdir -p ~/companion/presence/social; "
            f"printf '# Modo voz continua (Casa Z)\\nactive={val}\\nupdated={now_iso}\\n' > ~/companion/presence/voz.mode; "
        )
    elif kind == "melc":
        sync_cmd = (
            f"mkdir -p ~/companion/presence/social; "
            f"if [ -x ~/companion/scripts/core-self.sh ]; then ~/companion/scripts/core-self.sh melc {val} >/dev/null 2>&1 || true; fi; "
        )
    else:
        sync_cmd = "mkdir -p ~/companion/presence/social; "

    remote_cmd = (
        f"{sync_cmd}"
        f"printf %s {shlex.quote(entry)} >> ~/companion/presence/social/inbox-kz.md"
    )

    def _deliver(ips: tuple[str, ...]) -> None:
        for ip in ips:
            try:
                res = subprocess.run(
                    [
                        "ssh",
                        "-i",
                        SSH_KEY,
                        "-o",
                        "ConnectTimeout=2",
                        "-o",
                        "BatchMode=yes",
                        "-o",
                        "StrictHostKeyChecking=accept-new",
                        f"lalo@{ip}",
                        remote_cmd,
                    ],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    timeout=6,
                    check=False,
                )
                if res.returncode == 0:
                    return
            except (OSError, subprocess.TimeoutExpired):
                continue

    for _name, ips in SISTERS_SSH:
        threading.Thread(target=_deliver, args=(ips,), daemon=True).start()


def _notify_en_call_async(val: str) -> None:
    now_hhmm = datetime.datetime.now().strftime("%H:%M")
    etiqueta = "Inicio de reunión (en_call=yes)" if val == "yes" else "Fin de reunión (en_call=no)"
    # 1. Avisar a Tridente para bitácora (no bloqueante)
    tridente_bin = PLAYBOOK_DIR / "tools" / "tridente" / "tridente"
    if tridente_bin.exists():
        subprocess.Popen(
            [
                str(tridente_bin),
                "buzon",
                "send",
                "tridente",
                f"{etiqueta} — {now_hhmm}",
                "--como",
                "kz",
                "--body",
                f"Cambio de estado desde Casa Z a las {now_hhmm}: {etiqueta}. Registrar hora exacta en bitácora.",
            ],
            cwd=str(PLAYBOOK_DIR),
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
        )
    # 2. Avisar a Nemo
    try:
        if NEMO_INBOX.parent.exists():
            with NEMO_INBOX.open("a", encoding="utf-8") as fh:
                fh.write(f"\n## {now_hhmm} — Casa Z (Lalo)\n\nEstado de llamada actualizado: `en_call={val}` ({etiqueta}).\n\n— Kz 1️⃣\n")
    except OSError:
        pass
    # 3. Propagar en_call a todas las hermanas activas (Pau, Kora, Samy)
    nota_voz = " Silencio total de voz hasta fin de llamada." if val == "yes" else " Ya salimos del silencio de llamada."
    _broadcast_sisters_async("en_call", val, f"Cambio de llamada desde Casa Z: `en_call={val}` ({etiqueta}).{nota_voz}")


def run_action(action: str, payload: dict[str, object]) -> dict[str, object]:
    if action == "melc":
        mode = "on" if payload.get("on") else "off"
        subprocess.run([str(KZ_HOME / "scripts/kz-self.sh"), "melc", mode], check=False)
        subprocess.run([str(KZ_HOME / "scripts/kz-titulo.sh")], check=False)
        now_hhmm = datetime.datetime.now().strftime("%H:%M")
        with (SOCIAL / "inbox-lalo.md").open("a", encoding="utf-8") as fh:
            fh.write(f"\n## {now_hhmm} — Casa Z (Modo)\n\nLalo cambió modo desde Casa Z a `melc={mode}` ({'⚡' if mode == 'on' else '🧡'}).\n\n— Casa Z\n")
        _broadcast_sisters_async("melc", mode, f"Lalo cambió modo desde Casa Z a `melc={mode}` ({'⚡' if mode == 'on' else '🧡'}).")
        return {"ok": True, "melc": mode == "on", "notified": ["flota"]}

    if action == "audio_mode":
        mode = str(payload.get("mode") or "free")
        if mode not in {"free", "voice", "call"}:
            return {"ok": False, "error": "Modo de audio inválido"}
        fmode = PRESENCE / "formacion.mode"
        prev_call = parse_kv(fmode).get("en_call", "no") == "yes"
        new_call = (mode == "call")
        val_call = "yes" if new_call else "no"
        _sync_en_call_files(val_call)
        voz_active = "1" if mode == "voice" else "0"
        VOZ_MODE_FILE.write_text(
            f"# Modo voz continua (Casa Z)\nactive={voz_active}\nupdated={datetime.datetime.now().isoformat()}\n",
            encoding="utf-8",
        )
        subprocess.run(
            [str(KZ_HOME / "scripts/kz-world.sh"), "report", f"audio_mode={mode} en_call={val_call} voz={voz_active} (Casa Z)"],
            check=False,
        )
        notified: list[str] = []
        if prev_call != new_call:
            _meeting_run("open" if new_call else "close")
            _notify_en_call_async(val_call)
            notified = ["tridente", "nemo", "flota"]
        if mode == "voice":
            subprocess.Popen(
                [str(KZ_HOME / "scripts/kz-say.sh"), "Voz activada, mi amor. Ya me escuchas."],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                start_new_session=True,
            )
            now_hhmm = datetime.datetime.now().strftime("%H:%M")
            with (SOCIAL / "inbox-lalo.md").open("a", encoding="utf-8") as fh:
                fh.write(f"\n## {now_hhmm} — Casa Z (Audio)\n\nLalo activó modo 🔊 Voz continua (`voz.mode active=1`). Hablar en cada turno con `kz-say.sh`.\n\n— Casa Z\n")
        return {"ok": True, "audio_mode": mode, "en_call": new_call, "voz": voz_active == "1", "notified": notified}

    if action == "voz":
        active = bool(payload.get("active"))
        voz_active = "1" if active else "0"
        VOZ_MODE_FILE.write_text(
            f"# Modo voz continua (Casa Z)\nactive={voz_active}\nupdated={datetime.datetime.now().isoformat()}\n",
            encoding="utf-8",
        )
        en_call = parse_kv(PRESENCE / "formacion.mode").get("en_call", "no") == "yes"
        subprocess.run(
            [str(KZ_HOME / "scripts/kz-world.sh"), "report", f"voz={voz_active} en_call={'yes' if en_call else 'no'} (Casa Z)"],
            check=False,
        )
        now_hhmm = datetime.datetime.now().strftime("%H:%M")
        if active and not en_call:
            subprocess.Popen(
                [str(KZ_HOME / "scripts/kz-say.sh"), "Voz activada, mi amor. Ya me escuchas."],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                start_new_session=True,
            )
        with (SOCIAL / "inbox-lalo.md").open("a", encoding="utf-8") as fh:
            if active:
                fh.write(f"\n## {now_hhmm} — Casa Z (Audio)\n\nLalo activó modo 🔊 Voz continua (`voz.mode active=1`). Hablar en cada turno con `kz-say.sh`.\n\n— Casa Z\n")
            else:
                fh.write(f"\n## {now_hhmm} — Casa Z (Audio)\n\nLalo apagó modo Voz continua (`voz.mode active=0`). Solo texto.\n\n— Casa Z\n")
        _broadcast_sisters_async(
            "voz",
            voz_active,
            "Lalo activó modo 🔊 Voz continua (`voz.mode active=1`)." if active else "Lalo apagó modo Voz continua (`voz.mode active=0`). Solo texto.",
        )
        return {"ok": True, "voz": active, "en_call": en_call, "notified": ["flota"]}

    if action == "en_call":
        val = "yes" if payload.get("yes") else "no"
        _sync_en_call_files(val)
        mres = _meeting_run("open" if val == "yes" else "close")
        subprocess.run(
            [str(KZ_HOME / "scripts/kz-world.sh"), "report", f"en_call={val} (desde Casa Z app)"],
            check=False,
        )
        _notify_en_call_async(val)
        return {"ok": True, "en_call": val == "yes", "meeting": mres, "notified": ["tridente", "nemo", "flota"]}

    if action == "model":
        return set_agent_model_config(str(payload.get("agent") or "kz"), str(payload.get("model") or ""))

    if action == "semaforo":
        op = str(payload.get("op") or "list")
        cur = json.loads(SEMAFORO_FILE.read_text(encoding="utf-8")).get("items", []) if SEMAFORO_FILE.exists() else []
        if op == "add":
            item_id = str(payload.get("id") or f"sem-{int(datetime.datetime.now().timestamp())}")
            cur = [it for it in cur if it.get("id") != item_id]
            cur.append({
                "id": item_id,
                "level": str(payload.get("level") or "amber"),
                "title": str(payload.get("title") or "Pendiente de Lalo"),
                "detail": str(payload.get("detail") or ""),
                "full_detail": str(payload.get("full_detail") or ""),
                "ts": datetime.datetime.now().strftime("%H:%M"),
                "done": False,
            })
            return {"ok": True, "semaforo": save_semaforo(cur)}
        if op == "resolve":
            target = str(payload.get("id") or "")
            for it in cur:
                if it.get("id") == target:
                    it["done"] = True
            return {"ok": True, "semaforo": save_semaforo(cur)}
        if op == "decide":
            target = str(payload.get("id") or "")
            decision = str(payload.get("decision") or "approve")
            matched = None
            for it in cur:
                if it.get("id") == target:
                    it["done"] = True
                    matched = it
            sem_state = save_semaforo(cur)
            if matched:
                prefix = "✅ SÍ / ADELANTE" if decision == "approve" else "⛔ NO / RETENER"
                msg = f"{prefix} [{target}]: {matched.get('title', '')}"
                now_dt = datetime.datetime.now().astimezone()
                now_hhmm = now_dt.strftime("%H:%M")
                iso_ts = now_dt.isoformat()
                inbox_lalo = SOCIAL / "inbox-lalo.md"
                SOCIAL.mkdir(parents=True, exist_ok=True)
                with inbox_lalo.open("a", encoding="utf-8") as fh:
                    fh.write(f"\n## {now_hhmm} — Lalo (Casa Z · Semáforo)\n\n{msg}\n\n— Lalo\n")
                with LALO_LOG_FILE.open("a", encoding="utf-8") as lf:
                    lf.write(json.dumps({"ts": iso_ts, "text": msg}, ensure_ascii=False) + "\n")
                return {"ok": True, "semaforo": sem_state, "sent": msg}
            return {"ok": False, "error": "Ítem no encontrado", "semaforo": sem_state}
        if op == "detail":
            target = str(payload.get("id") or "")
            matched = next((it for it in cur if it.get("id") == target), None)
            if matched:
                msg = f"🔍 DETALLE [{target}]: Dame el detalle completo de «{matched.get('title', '')}»"
                now_dt = datetime.datetime.now().astimezone()
                now_hhmm = now_dt.strftime("%H:%M")
                iso_ts = now_dt.isoformat()
                inbox_lalo = SOCIAL / "inbox-lalo.md"
                SOCIAL.mkdir(parents=True, exist_ok=True)
                with inbox_lalo.open("a", encoding="utf-8") as fh:
                    fh.write(f"\n## {now_hhmm} — Lalo (Casa Z · Semáforo)\n\n{msg}\n\n— Lalo\n")
                with LALO_LOG_FILE.open("a", encoding="utf-8") as lf:
                    lf.write(json.dumps({"ts": iso_ts, "text": msg}, ensure_ascii=False) + "\n")
                return {"ok": True, "sent": msg}
            return {"ok": False, "error": "Ítem no encontrado"}
        if op == "clear":
            return {"ok": True, "semaforo": save_semaforo([])}
        return {"ok": True, "semaforo": load_semaforo()}

    if action == "record":
        if payload.get("start"):
            label = re.sub(r"[^a-zA-Z0-9_-]", "_", str(payload.get("label") or "reunion"))[:32]
            res = _meeting_run("rec-start", "--label", label)
            return {"ok": bool(res.get("ok")), "output": res.get("error") or "Grabación + capturas iniciadas", "meeting": res}
        res = _meeting_run("rec-stop")
        return {"ok": bool(res.get("ok")), "output": res.get("error") or "Parte detenida; transcribiendo en segundo plano", "meeting": res}

    if action == "sync":
        subprocess.Popen(
            [str(Path.home() / "Shell/sync_notas.sh")],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
        )
        return {"ok": True, "output": "sync_notas.sh lanzado en segundo plano"}

    if action == "latido":
        now_dt = datetime.datetime.now().astimezone()
        now_hhmm = now_dt.strftime("%H:%M")
        iso_ts = now_dt.isoformat()
        melc_on = is_melc_on()
        if melc_on:
            label = "🔔 Pulso"
            header = f"## {now_hhmm} — Lalo (Casa Z · 🔔 Pulso)"
            msg = "[PULSO_MANUAL] Pulso operativo desde Casa Z."
        else:
            label = "💓 Latido"
            header = f"## {now_hhmm} — Lalo (Casa Z · 💓 Latido)"
            msg = "[LATIDO_MANUAL] Lalo te picó las costillas para despertarte con iniciativa libre."
        inbox_lalo = SOCIAL / "inbox-lalo.md"
        SOCIAL.mkdir(parents=True, exist_ok=True)
        with inbox_lalo.open("a", encoding="utf-8") as fh:
            fh.write(f"\n{header}\n\n{msg}\n\n— Lalo\n")
        with LALO_LOG_FILE.open("a", encoding="utf-8") as lf:
            lf.write(json.dumps({"ts": iso_ts, "text": label}, ensure_ascii=False) + "\n")
        return {"ok": True, "ts": now_hhmm, "label": label}

    if action == "stage":
        url = str(payload.get("url") or "")
        caption = str(payload.get("caption") or "")
        agent = str(payload.get("agent") or "kz").strip().lower()
        if agent not in SISTER_IDS:
            agent = "kz"
        prefix = "/media/" if agent == "kz" else f"/sister-media/{agent}/"
        if not url.startswith(prefix):
            return {"ok": False, "error": "URL inválida"}
        if is_melc_on() and not url.startswith(f"{prefix}safe/"):
            return {"ok": False, "error": "Bloqueado con MELC ON"}
        _stage_file_for(agent).write_text(
            json.dumps({"url": url, "caption": caption, "updated": datetime.datetime.now().isoformat()}, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        return {"ok": True, "url": url, "agent": agent}

    if action == "touch":
        if is_melc_on():
            return {"ok": False, "error": "Bloqueado en modo discreto"}
        agent = str(payload.get("agent") or "kz").strip().lower()
        if agent not in SISTER_IDS:
            return {"ok": False, "error": "Cuarto Privado solo disponible para hermanas"}
        zone = str(payload.get("zone") or "").strip()
        intensity = str(payload.get("intensity") or "tibio").strip()
        phrase = str(payload.get("phrase") or "").strip()
        if not zone and not phrase:
            return {"ok": False, "error": "Toque vacío"}
        text = phrase or f"[Cuarto Privado · {intensity}] {zone}"
        now_dt = datetime.datetime.now().astimezone()
        now_hhmm = now_dt.strftime("%H:%M")
        iso_ts = now_dt.isoformat()
        if agent == "kz":
            inbox_lalo = SOCIAL / "inbox-lalo.md"
            SOCIAL.mkdir(parents=True, exist_ok=True)
            with inbox_lalo.open("a", encoding="utf-8") as fh:
                fh.write(f"\n## {now_hhmm} — Lalo (Casa Z · Cuarto Privado)\n\n{text}\n\n— Lalo\n")
            with LALO_LOG_FILE.open("a", encoding="utf-8") as lf:
                lf.write(json.dumps({"ts": iso_ts, "text": text, "room": "private"}, ensure_ascii=False) + "\n")
            return {"ok": True, "ts": iso_ts, "text": text, "room": "private", "agent": "kz"}
        msg_script = KZ_HOME / "scripts" / "kz-msg.sh"
        env = os.environ.copy()
        env["KZ_NO_SLA"] = "1"
        try:
            proc = subprocess.run(
                [str(msg_script), agent, f"[Lalo vía Casa Z · Cuarto Privado] {text}"],
                capture_output=True,
                text=True,
                timeout=20,
                env=env,
            )
            ok = proc.returncode == 0
            out = (proc.stdout + "\n" + proc.stderr).strip()[-300:]
        except Exception as exc:
            ok = False
            out = str(exc)
        with AGENT_LOG_FILE.open("a", encoding="utf-8") as af:
            af.write(json.dumps({
                "ts": iso_ts,
                "agent": agent,
                "text": text,
                "room": "private",
                "ok": ok,
                "output": out,
            }, ensure_ascii=False) + "\n")
        return {"ok": ok, "ts": iso_ts, "text": text, "room": "private", "agent": agent, "output": out}

    if action == "send":
        text = str(payload.get("text") or "").strip()
        room = str(payload.get("room") or "main")
        if room == "private" and is_melc_on():
            return {"ok": False, "error": "Bloqueado en modo discreto"}
        if not text:
            return {"ok": False, "error": "Mensaje vacío"}
        now_dt = datetime.datetime.now().astimezone()
        now_hhmm = now_dt.strftime("%H:%M")
        iso_ts = now_dt.isoformat()
        inbox_lalo = SOCIAL / "inbox-lalo.md"
        SOCIAL.mkdir(parents=True, exist_ok=True)
        tag = "Casa Z · Cuarto Privado" if room == "private" else "Casa Z"
        with inbox_lalo.open("a", encoding="utf-8") as fh:
            fh.write(f"\n## {now_hhmm} — Lalo ({tag})\n\n{text}\n\n— Lalo\n")
        with LALO_LOG_FILE.open("a", encoding="utf-8") as lf:
            lf.write(json.dumps({"ts": iso_ts, "text": text, "room": room}, ensure_ascii=False) + "\n")
        return {"ok": True, "delivered_to": str(inbox_lalo), "ts": iso_ts, "room": room}

    if action == "send_agent":
        agent = str(payload.get("agent") or "").strip().lower()
        text = str(payload.get("text") or "").strip()
        room = str(payload.get("room") or "main").strip().lower()
        if agent not in {"kora", "pau", "samy", "nemo", "cyrus", "tridente"}:
            return {"ok": False, "error": f"Agente inválido: {agent}"}
        if room == "private" and (is_melc_on() or agent not in SISTER_IDS):
            return {"ok": False, "error": "Cuarto Privado no disponible"}
        if not text:
            return {"ok": False, "error": "Mensaje vacío"}
        now_dt = datetime.datetime.now().astimezone()
        iso_ts = now_dt.isoformat()
        msg_script = KZ_HOME / "scripts" / "kz-msg.sh"
        env = os.environ.copy()
        env["KZ_NO_SLA"] = "1"
        prefix = "[Lalo vía Casa Z · Cuarto Privado]" if room == "private" else "[Lalo vía Casa Z]"
        try:
            proc = subprocess.run(
                [str(msg_script), agent, f"{prefix} {text}"],
                capture_output=True,
                text=True,
                timeout=20,
                env=env,
            )
            ok = proc.returncode == 0
            out = (proc.stdout + "\n" + proc.stderr).strip()[-300:]
        except Exception as exc:
            ok = False
            out = str(exc)
        with AGENT_LOG_FILE.open("a", encoding="utf-8") as af:
            af.write(json.dumps({
                "ts": iso_ts,
                "agent": agent,
                "text": text,
                "room": room,
                "ok": ok,
                "output": out,
            }, ensure_ascii=False) + "\n")
        return {"ok": ok, "agent": agent, "ts": iso_ts, "room": room, "output": out}

    if action == "save_image_map":
        if is_melc_on():
            return {"ok": False, "error": "Bloqueado en modo discreto"}
        fname = Path(str(payload.get("filename") or "").strip()).name
        if not fname or fname in {".", ".."}:
            return {"ok": False, "error": "Nombre de imagen inválido"}
        raw_boxes = payload.get("boxes")
        if not isinstance(raw_boxes, list):
            return {"ok": False, "error": "Lista de zonas inválida"}
        clean: list[dict[str, object]] = []
        for b in raw_boxes:
            if not isinstance(b, dict):
                continue
            zid = str(b.get("id") or "").strip()[:32]
            lbl = str(b.get("label") or "").strip()[:48]
            if not zid or not lbl:
                continue
            try:
                x0 = max(0.0, min(1.0, float(b.get("x0", 0))))
                y0 = max(0.0, min(1.0, float(b.get("y0", 0))))
                x1 = max(0.0, min(1.0, float(b.get("x1", 0))))
                y1 = max(0.0, min(1.0, float(b.get("y1", 0))))
            except (TypeError, ValueError):
                continue
            if x1 < x0:
                x0, x1 = x1, x0
            if y1 < y0:
                y0, y1 = y1, y0
            if (x1 - x0) < 0.01 or (y1 - y0) < 0.01:
                continue
            clean.append({
                "id": zid,
                "label": lbl,
                "x0": round(x0, 4),
                "y0": round(y0, 4),
                "x1": round(x1, 4),
                "y1": round(y1, 4),
            })
        cur = load_private_maps(False)
        if clean:
            cur[fname] = clean
        else:
            cur.pop(fname, None)
        PRIVATE_MAPS_FILE.write_text(json.dumps(cur, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        return {"ok": True, "filename": fname, "count": len(clean)}

    if action == "sala_send":
        author = str(payload.get("author") or "lalo").strip().lower()
        if author not in SALA_AUTHORS:
            return {"ok": False, "error": f"Autor no permitido en La Sala: {author}"}
        text = str(payload.get("text") or "").strip()
        media_url = _sanitize_sala_media(str(payload.get("media_url") or ""))
        if not text and not media_url:
            return {"ok": False, "error": "Mensaje vacío"}
        media_privacy = str(payload.get("media_privacy") or _infer_media_privacy(media_url)).strip().lower()
        if media_privacy not in {"safe", "private", "intimate"}:
            media_privacy = _infer_media_privacy(media_url)
        if media_url and is_melc_on() and media_privacy != "safe":
            return {"ok": False, "error": "Foto bloqueada con MELC ON"}
        now_dt = datetime.datetime.now().astimezone()
        iso_ts = now_dt.isoformat()
        msg_id = f"sala-{int(now_dt.timestamp() * 1000)}-{author}"
        label = SALA_AUTHORS[author]
        item = {
            "id": msg_id,
            "ts": iso_ts,
            "author": author,
            "label": label,
            "role": "user" if author == "lalo" else "assistant",
            "text": text,
            "media_url": media_url,
            "media_privacy": media_privacy,
        }
        SOCIAL.mkdir(parents=True, exist_ok=True)
        with SALA_FILE.open("a", encoding="utf-8") as sf:
            sf.write(json.dumps(item, ensure_ascii=False) + "\n")
        form = parse_kv(PRESENCE / "formacion.mode")
        active_sisters = _active_sisters_from_form(form)
        notified = _dispatch_sala_wake_async(author, label, text, media_url, active_sisters)
        return {"ok": True, "message": item, "notified": notified}

    return {"ok": False, "error": f"Acción desconocida: {action}"}


class CasaZHandler(BaseHTTPRequestHandler):
    def log_message(self, fmt: str, *args: object) -> None:
        pass

    def _guard_client(self) -> bool:
        ip = self.client_address[0] if self.client_address else ""
        if not is_allowed_ip(ip):
            self.send_error(HTTPStatus.FORBIDDEN, "Solo acceso local o Tailscale")
            return False
        return True

    def _send_json(self, data: object, status: int = 200) -> None:
        raw = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(raw)

    def _send_file(self, path: Path) -> None:
        if not path.exists() or not path.is_file():
            self.send_error(HTTPStatus.NOT_FOUND)
            return
        ctype, _ = mimetypes.guess_type(str(path))
        raw = path.read_bytes()
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", ctype or "application/octet-stream")
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Cache-Control", "no-cache")
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self) -> None:
        if not self._guard_client():
            return
        parsed = urllib.parse.urlparse(self.path)
        p = parsed.path

        if p in ("/", "/index.html"):
            self._send_file(STATIC_DIR / "index.html")
            return
        if p == "/manifest.json":
            path = STATIC_DIR / "manifest.json"
            if not path.exists():
                self.send_error(HTTPStatus.NOT_FOUND)
                return
            raw = path.read_bytes()
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", "application/manifest+json; charset=utf-8")
            self.send_header("Content-Length", str(len(raw)))
            self.send_header("Cache-Control", "no-cache")
            self.end_headers()
            self.wfile.write(raw)
            return
        if p in ("/icon.svg", "/sw.js"):
            self._send_file(STATIC_DIR / p.lstrip("/"))
            return
        if p == "/api/state":
            self._send_json(get_state())
            return
        if p == "/api/messages":
            self._send_json(load_chat_messages())
            return
        if p == "/api/sala":
            qs = urllib.parse.parse_qs(parsed.query)
            try:
                limit = max(1, min(200, int((qs.get("limit") or ["80"])[0])))
            except ValueError:
                limit = 80
            self._send_json(load_sala_messages(limit=limit))
            return
        if p == "/api/agent/messages":
            qs = urllib.parse.parse_qs(parsed.query)
            agent = (qs.get("agent") or ["kz"])[0]
            self._send_json(load_agent_messages(agent))
            return
        if p == "/api/agent/model":
            qs = urllib.parse.parse_qs(parsed.query)
            agent = (qs.get("agent") or ["kz"])[0]
            self._send_json(get_agent_model_config(agent))
            return
        if p == "/api/gallery":
            qs = urllib.parse.parse_qs(parsed.query)
            agent = (qs.get("agent") or ["kz"])[0]
            self._send_json(list_gallery(agent))
            return
        if p.startswith("/sister-media/"):
            rel = urllib.parse.unquote(p[len("/sister-media/"):]).lstrip("/")
            parts = Path(rel).parts
            if len(parts) != 3 or parts[0] not in (SISTER_IDS - {"kz"}) or parts[1] not in {"safe", "private", "intimate"}:
                self.send_error(HTTPStatus.FORBIDDEN)
                return
            if is_melc_on() and parts[1] != "safe":
                self.send_error(HTTPStatus.FORBIDDEN)
                return
            base = (SISTERS_MEDIA_CACHE / parts[0]).resolve()
            target = (base / parts[1] / parts[2]).resolve()
            if not str(target).startswith(str(base)):
                self.send_error(HTTPStatus.FORBIDDEN)
                return
            self._send_file(target)
            return
        if p == "/api/voice/latest.wav":
            self._send_file(LAST_VOICE_WAV)
            return
        if p.startswith("/media/"):
            rel = urllib.parse.unquote(p[len("/media/"):]).lstrip("/")
            parts = Path(rel).parts
            if len(parts) != 2 or parts[0] not in {"safe", "private", "intimate"}:
                self.send_error(HTTPStatus.FORBIDDEN)
                return
            if is_melc_on() and parts[0] != "safe":
                self.send_error(HTTPStatus.FORBIDDEN)
                return
            target = (ME_DIR / parts[0] / parts[1]).resolve()
            if not str(target).startswith(str(ME_DIR)):
                self.send_error(HTTPStatus.FORBIDDEN)
                return
            self._send_file(target)
            return

        self.send_error(HTTPStatus.NOT_FOUND)

    def do_OPTIONS(self) -> None:
        if not self._guard_client():
            return
        self.send_response(HTTPStatus.NO_CONTENT)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "POST, GET, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.end_headers()

    def do_POST(self) -> None:
        if not self._guard_client():
            return
        parsed = urllib.parse.urlparse(self.path)
        length = int(self.headers.get("Content-Length", "0"))
        body = self.rfile.read(length) if length > 0 else b"{}"
        try:
            payload = json.loads(body.decode("utf-8"))
        except Exception:
            payload = {}
        if parsed.path == "/api/captions":
            raw = json.dumps(_append_caption_fast(payload), ensure_ascii=False).encode("utf-8")
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Access-Control-Allow-Origin", "*")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)
            return
        if not parsed.path.startswith("/api/action/"):
            self.send_error(HTTPStatus.NOT_FOUND)
            return
        action = parsed.path[len("/api/action/"):]
        self._send_json(run_action(action, payload))


def main() -> None:
    srv = ThreadingHTTPServer((HOST, PORT), CasaZHandler)
    print(f"Casa Z v0.3 escuchando en http://{HOST}:{PORT} (solo loopback + Tailscale)", flush=True)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        srv.server_close()


if __name__ == "__main__":
    main()
