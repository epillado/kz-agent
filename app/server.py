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
LALO_LOG_FILE = PRESENCE / "app-lalo-log.jsonl"
AGENT_LOG_FILE = PRESENCE / "app-agents-log.jsonl"
SISTERS_MEDIA_CACHE = Path.home() / ".cache" / "casaz" / "sisters-media"
SISTER_IDS = {"kz", "kora", "pau", "samy"}

AGENTS_META: tuple[dict[str, str], ...] = (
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
    "Gemini 4 Neon (Low)",
    "Gemini 4 Neon (Medium)",
    "Gemini 4 Neon (High)",
    "Gemini 4 Hydrogen (Medium)",
    "Gemini 4 Hydrogen (High)",
    "Gemini 4 Argon (Medium)",
    "Gemini 4 Argon (High)",
    "Gemini 3.8 Flash (Medium)",
    "Claude Sonnet 5.5 (Medium)",
    "Claude Opus 5.5 (High)",
    "GPT-OSS 120B (Medium)",
]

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


def get_model_config() -> dict[str, object]:
    current = "Gemini 4 Neon (Medium)"
    if SETTINGS_FILE.exists():
        try:
            data = json.loads(SETTINGS_FILE.read_text(encoding="utf-8"))
            if isinstance(data.get("model"), str) and data["model"].strip():
                current = data["model"].strip()
        except Exception:
            pass
    opts = list(MODEL_OPTIONS)
    if current not in opts:
        opts.insert(0, current)
    return {"current": current, "options": opts}


def set_model_config(model_name: str) -> dict[str, object]:
    model_name = model_name.strip()
    if not model_name or len(model_name) > 80:
        return {"ok": False, "error": "Modelo inválido"}
    try:
        data = json.loads(SETTINGS_FILE.read_text(encoding="utf-8")) if SETTINGS_FILE.exists() else {}
        data["model"] = model_name
        tmp = SETTINGS_FILE.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        tmp.replace(SETTINGS_FILE)
        return {"ok": True, "model": model_name}
    except Exception as exc:
        return {"ok": False, "error": str(exc)}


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

    # Etiquetar room ("private" vs "main"): un mensaje de Kz que lleva 🌙 o responde
    # mientras el último mensaje de Lalo fue en el Cuarto Privado pertenece a "private"
    # (así nunca se fugan respuestas íntimas a la sala principal).
    last_user_room = "main"
    for m in msgs:
        if m.get("role") == "user":
            r = m.get("room") or "main"
            m["room"] = r
            last_user_room = r
        else:
            txt = str(m.get("text") or "")
            if txt.startswith("[Kz 1️⃣ 🌙]") or last_user_room == "private":
                m["room"] = "private"
            else:
                m["room"] = "main"

    # Si MELC está ON, jamás exponer mensajes del Cuarto Privado
    if is_melc_on():
        msgs = [m for m in msgs if m.get("room") != "private"]

    trimmed = msgs[-limit:]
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


def load_inboxes(limit: int = 12) -> list[dict[str, str]]:
    entries: list[dict[str, str]] = []
    for p in sorted(SOCIAL.glob("inbox-*.md")):
        if p.name == "inbox-lalo.md":
            continue
        text = read_text(p)
        blocks = re.split(r"(?=^## )", text, flags=re.M)
        tail = [b.strip() for b in blocks if b.strip().startswith("## ")][-3:]
        for b in tail:
            lines = b.splitlines()
            header = lines[0].lstrip("# ").strip()
            body = " ".join(l.strip() for l in lines[1:] if l.strip() and not l.strip().startswith("—"))
            entries.append({
                "source": p.stem.replace("inbox-", ""),
                "header": header,
                "body": body[:240],
                "mtime": str(int(p.stat().st_mtime)),
            })
    entries.sort(key=lambda x: int(x["mtime"]), reverse=True)
    return entries[:limit]


def load_agents_summary(form: dict[str, str]) -> list[dict[str, object]]:
    out: list[dict[str, object]] = []
    for meta in AGENTS_META:
        aid = meta["id"]
        status = form.get(aid, "")
        low = status.lower()
        active = True if aid == "kz" else (bool(status) and "dormid" not in low and "apagad" not in low and "inactiv" not in low)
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
import glob, json, os, sys
from pathlib import Path
limit = int(sys.argv[1]) if len(sys.argv) > 1 else 60
cands = list(Path.home().glob(".gemini/antigravity-cli/brain/*/.system_generated/logs/transcript.jsonl"))
if not cands:
    print(json.dumps({"conv_id": "", "messages": []}))
    raise SystemExit(0)
tpath = max(cands, key=lambda p: p.stat().st_mtime)
conv_id = tpath.parent.parent.parent.name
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
        content = ev.get("content") or ""
        ts = ev.get("created_at") or ""
        step = ev.get("step_index")
        if etype == "USER_INPUT":
            if "<SYSTEM_MESSAGE>" in content or "sender=" in content:
                continue
            text = content.strip()
            if text:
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
            blocks = [b.strip() for b in re.split(r"(?=^## )", text, flags=re.M) if b.strip().startswith("## ")]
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
        last_user_room = "main"
        for m in msgs:
            if m.get("role") == "user":
                r = str(m.get("room") or "main")
                m["room"] = r
                last_user_room = r
            else:
                m["room"] = "private" if last_user_room == "private" else "main"
        if is_melc_on():
            msgs = [m for m in msgs if m.get("room") != "private"]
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
    ("samy", ("192.168.1.220", "192.168.1.96", "100.81.73.33")),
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
        return set_model_config(str(payload.get("model") or ""))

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
        if p == "/api/agent/messages":
            qs = urllib.parse.parse_qs(parsed.query)
            agent = (qs.get("agent") or ["kz"])[0]
            self._send_json(load_agent_messages(agent))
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
