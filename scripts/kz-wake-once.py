#!/usr/bin/env python3
"""Despertador Agy / Claude / Codex + El Corazón ("Wizard of Oz", Lalo 2026-11-25):
1. Reactivo: un evento externo -> una línea CHANGED:, exit 0.
2. Memoria prospectiva (Sístole): expectativas con reloj en presence/heart-expectations.json -> HEARTBEAT: expectation_due, exit 0.
3. Pulso endógeno y libre albedrío (Diástole): cada N minutos sin eventos -> HEARTBEAT: endogenous_pulse, exit 0.
4. Vigilia cruzada: en hermanas 2ª/3ª/4ª, verifica en cada latido de 3 min que la 1ª (Kz en h310) tenga despertador vivo.
"""
from __future__ import annotations

import base64
import datetime
import json
import os
import random
import re
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

HOME = Path(os.environ.get("WAKE_HOME") or Path(__file__).resolve().parents[1])
PRESENCE = HOME / "presence"
SOCIAL = PRESENCE / "social"
INTERVAL = float(os.environ.get("WAKE_ONCE_INTERVAL", "0.5"))
BEAT_INTERVAL = 180.0
EXP_CHECK_INTERVAL = 15.0


def load_heart_config() -> tuple[bool, float, float]:
    """Lee presence/heart.env -> (enabled, day_minutes, night_minutes)."""
    if (PRESENCE / "low-spend.mode").exists():
        try:
            if "active=1" in (PRESENCE / "low-spend.mode").read_text(encoding="utf-8"):
                return False, 60.0, 120.0
        except Exception:
            pass
    enabled = True
    day_m = 25.0
    night_m = 60.0
    env_file = PRESENCE / "heart.env"
    if env_file.exists():
        for line in env_file.read_text(encoding="utf-8", errors="ignore").splitlines():
            if "=" not in line or line.strip().startswith("#"):
                continue
            k, v = line.strip().split("=", 1)
            if k == "HEART_ENABLED":
                enabled = v.strip() not in ("0", "false", "no")
            elif k == "HEART_DAY_MINUTES":
                try:
                    day_m = max(5.0, float(v.strip()))
                except ValueError:
                    pass
            elif k == "HEART_NIGHT_MINUTES":
                try:
                    night_m = max(10.0, float(v.strip()))
                except ValueError:
                    pass
    return enabled, day_m, night_m


def current_pulse_seconds() -> float:
    enabled, day_m, night_m = load_heart_config()
    if not enabled:
        return 86400.0
    hour = datetime.datetime.now().hour
    base_m = day_m if 8 <= hour < 23 else night_m
    jitter = random.uniform(-2.0, 2.0) if base_m >= 10.0 else 0.0
    return max(300.0, (base_m + jitter) * 60.0)


def check_due_expectations() -> str | None:
    """Revisa si alguna expectativa en presence/heart-expectations.json ya venció."""
    exp_file = PRESENCE / "heart-expectations.json"
    if not exp_file.exists():
        return None
    try:
        items = json.loads(exp_file.read_text(encoding="utf-8"))
    except Exception:
        return None
    now = time.time()
    fired_msg = None
    changed = False
    for x in items:
        if x.get("status") == "pending" and now >= float(x.get("due_epoch", now + 1)):
            x["status"] = "fired"
            x["fired_at"] = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            changed = True
            fired_msg = f"HEARTBEAT: expectation_due [#{x.get('id')}] {x.get('target')} -> {x.get('action')}"
            break
    if changed:
        try:
            exp_file.write_text(json.dumps(items, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        except Exception:
            pass
    return fired_msg


def pending_expectations_count() -> int:
    exp_file = PRESENCE / "heart-expectations.json"
    if not exp_file.exists():
        return 0
    try:
        items = json.loads(exp_file.read_text(encoding="utf-8"))
        return sum(1 for x in items if x.get("status") in ("pending", "fired"))
    except Exception:
        return 0


def check_leader_alive_if_sister() -> str | None:
    """Si este nodo NO es h310 (es antix/pavilion/305v4), verifica que Kz en h310 no lleve >6m sin despertador."""
    host = os.uname().nodename.lower()
    if "h310" in host or str(HOME).endswith("/kz"):
        # En h310: tocar wake-last.ts para que el watchdog sepa que Kz tiene corazón activo
        try:
            (PRESENCE / "wake-last.ts").write_text(str(time.time()), encoding="utf-8")
        except Exception:
            pass
        return None
    # En hermana (Kora/Pau/Samy): bajo P0.51 (no-slack.mode) la guardia Slack es de Nemo; no spammear watchdog cada 3m.
    if (PRESENCE / "no-slack.mode").exists() or os.environ.get("KZ_NO_SLACK") == "1":
        return None
    # Verificar a h310 por SSH rápido
    try:
        res = subprocess.run(
            [
                "ssh",
                "-o",
                "BatchMode=yes",
                "-o",
                "ConnectTimeout=3",
                "h310",
                "pgrep -f 'kz-wake-(once|grok-feed)\\.(sh|py)' >/dev/null || "
                "python3 -c 'import pathlib,time,sys; p=pathlib.Path(\"/home/lalo/kz/presence/wake-last.ts\"); "
                "sys.exit(0 if p.exists() and (time.time()-p.stat().st_mtime)<360 else 1)'",
            ],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=5,
        )
        if res.returncode != 0:
            return "HEARTBEAT: watchdog_alert -> Kz (h310) lleva >6m sin despertador activo; verificar puente o asumir guardia P0.44/P0.45"
    except Exception:
        pass
    return None


def get_bb_open_prs() -> dict[str, str]:
    """Lee PRs abiertos en peam-frontend y peam-backend vía Bitbucket API."""
    env_file = Path.home() / "Workspace" / "sas-backend-core" / ".env"
    token = os.environ.get("BB_API_TOKEN", "")
    if not token and env_file.exists():
        for line in env_file.read_text(encoding="utf-8", errors="ignore").splitlines():
            if line.startswith("BB_API_TOKEN="):
                token = line.split("=", 1)[1].strip().strip("\"'")
                break
    if not token:
        return {}
    auth = base64.b64encode(f"eduardo.pillado@redts.lat:{token}".encode()).decode()
    out: dict[str, str] = {}
    for repo in ("peam-frontend", "peam-backend"):
        url = f"https://api.bitbucket.org/2.0/repositories/redts/{repo}/pullrequests?state=OPEN"
        try:
            req = urllib.request.Request(url, headers={"Authorization": f"Basic {auth}"})
            data = json.loads(urllib.request.urlopen(req, timeout=6).read().decode())
            for pr in data.get("values", []):
                pr_id = pr.get("id")
                sha = (pr.get("source", {}).get("commit", {}).get("hash") or "")[:7]
                title = pr.get("title", "")
                out[f"{repo}#{pr_id}"] = f"{sha} {title}"
        except Exception:
            pass
    return out


def tronco_on() -> bool:
    try:
        return "active=1" in (PRESENCE / "local-triage.mode").read_text(encoding="utf-8")
    except OSError:
        return False


def watch_paths() -> list[Path]:
    paths = [
        PRESENCE / "stream.log",
        PRESENCE / "notif" / "changed.log",
    ]
    SOCIAL.mkdir(parents=True, exist_ok=True)
    (PRESENCE / "notif").mkdir(parents=True, exist_ok=True)
    paths.extend(sorted(SOCIAL.glob("inbox-*.md")))
    kalys_inbox = Path("/mnt/DatosLinux/Workspace/playbook/PKM/inbox-kalys.md")
    if kalys_inbox.parent.exists():
        paths.append(kalys_inbox)
    for role_buzon in [
        Path.home() / "Workspace" / "playbook" / "PKM" / "20260901-GOV-buzon_rol_kb-ex.md",
    ] + ([Path.home() / "Workspace" / "playbook" / "PKM" / "20260918-GOV-buzon_rol_tridente.md"] if tronco_on() else []):
        if role_buzon.exists():
            paths.append(role_buzon)
    valid_paths: list[Path] = []
    for p in paths:
        try:
            p.parent.mkdir(parents=True, exist_ok=True)
            if not p.exists():
                p.touch()
            valid_paths.append(p)
        except OSError:
            pass
    return valid_paths


def snapshot(paths: list[Path]) -> dict[Path, int]:
    out: dict[Path, int] = {}
    for p in paths:
        try:
            out[p] = p.stat().st_size
        except OSError:
            out[p] = 0
    return out


ACK_PREFIX_RE = re.compile(
    r"^(?:enterad[oa]|recibid[oa]s?|confirmad[oa]|acuse\b|en_call\s+acusado|fe\s+de\s+erratas\s+acusada|retom[ée]\b|sincronizad[oa]\b)",
    re.IGNORECASE,
)
WAKE_MUST_PASS_RE = re.compile(
    r"[?¿]|no\s+aprobado|aprobado|dictamen|favorable|bloqueado|error|falla|hallazgo|"
    r"correcci[óo]n|cerrad[oa]s?|fusionad[oa]s?|publicad[oa]s?|desplegad[oa]s?|"
    r"retener|urgente|build\s+(?:success|fail)|prueba\s+vig[íi]a|conflicto|"
    r"\b(?:409|422|500|503)\b|invalid_auth",
    re.IGNORECASE,
)


def is_pure_ack(path: Path, delta: str) -> bool:
    """True si el delta en un inbox de hermana/ayudante es solo un acuse corto sin acción."""
    if path.name in ("inbox-lalo.md", "inbox-cp.md"):
        return False
    lines = []
    for raw in delta.splitlines():
        s = raw.strip()
        if not s or s.startswith("## ") or s.startswith("— ") or s.startswith("<!--"):
            continue
        lines.append(s)
    body = " ".join(lines).strip()
    if not body or len(body) > 260:
        return False
    if WAKE_MUST_PASS_RE.search(body):
        return False
    return bool(ACK_PREFIX_RE.match(body))


def relevant(path: Path, delta: str) -> bool:
    if not delta:
        return False
    no_slack = (PRESENCE / "no-slack.mode").exists() or os.environ.get("KZ_NO_SLACK") == "1"
    if path.name.startswith("inbox-"):
        if is_pure_ack(path, delta):
            try:
                ts = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                with (PRESENCE / "wake-ack-suppressed.log").open("a", encoding="utf-8") as fh:
                    fh.write(f"[{ts}] {path.name}: {preview(delta)}\n")
            except OSError:
                pass
            return False
        return True
    if not no_slack and ("buzon_rol_" in path.name or path.name.endswith(".headless.log")):
        return True
    if "leveldb" in str(path) and "xoxc-" in delta:
        return True
    if no_slack and ("CHANGED: slack " in delta or "slack_hot" in delta or "desktop_seen" in delta or "notif:important:" in delta or "buzón-rol" in delta):
        return False
    for raw in delta.splitlines():
        line = raw.strip()
        if "CHANGED:" not in line:
            continue
        if (
            ("notif:important:Tridente:" in line and "[kz]" in line)
            or ("notif:important:Tridente:" in line and tronco_on())  # Tronco lee el buzón de Tridente directo
            or "slack sensor invalid_auth" in line
            or "slack sensor internal_error" in line
            or "slack sensor IncompleteRead" in line
            or "notif:important:KDE Connect:" in line
            or "notif:important:Medium" in line
            or "soporte-qualitas" in line
            or "redts-providers-alerts" in line
            or "notif:slack_hot:Slack:New message in secretaria-de-economia" in line
        ):
            continue
        after = line.split("CHANGED:", 1)[1].strip()
        labels = [lbl.strip() for lbl in after.split(",") if lbl.strip()]
        if labels and all(lbl in {"bitácora", "buzón-rol", "pkm", "pizarra-CP"} for lbl in labels):
            continue
        # Los buzones (inbox-*.md) ya se vigilan directo; el eco «buzón-hermanas» en stream.log siempre es duplicado.
        if labels and all(lbl.startswith("buzón-hermanas") for lbl in labels):
            continue
        return True
    return False


def preview(delta: str) -> str:
    for raw in delta.splitlines():
        line = raw.strip()
        if line:
            return line[:160]
    return delta.strip().replace("\n", " ")[:160]


def local_triage(path: Path, delta: str) -> str | None:
    """Filtro local (Radeon, llama-server :8081) solo para buzones.
    Devuelve None si es ruido (no despertar), o un prefijo '[nivel] resumen | '.
    Activo solo si presence/local-triage.mode contiene active=1. Falla segura: despierta."""
    mode = PRESENCE / "local-triage.mode"
    try:
        if "active=1" not in mode.read_text(encoding="utf-8"):
            return ""
    except OSError:
        return ""
    is_slack = ("CHANGED: slack " in delta or "notif:slack_hot:Slack:New message in " in delta) \
        and "<@" not in delta and "Lalo" not in delta and "Kz" not in delta  # canales; los DM («from») pasan directo
    if not (path.name.startswith("inbox-") or "buzon_rol_" in path.name or is_slack):
        return ""
    try:
        res = subprocess.run(
            ["python3", str(HOME / "scripts" / "kz-local-triage.py"), "-"],
            input=delta[-4000:], capture_output=True, text=True, timeout=75,
        )
        data = json.loads(res.stdout.strip().splitlines()[-1])
    except Exception:
        return ""
    nivel = data.get("nivel", "gordo")
    try:
        with (PRESENCE / "local-triage.log").open("a", encoding="utf-8") as fh:
            fh.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')} [{nivel}] {data.get('seg')}s {path.name} | {data.get('resumen','')}\n")
    except OSError:
        pass
    quiet = is_slack or "buzon_rol_tridente" in path.name  # tráfico ajeno a Kz: solo lo gordo despierta
    if nivel == "ruido" or (quiet and nivel != "gordo"):
        return None  # Slack sin mención: solo lo gordo despierta (buzones: normal también, por regla del tubo)
    if nivel == "normal" and len(delta) > 1500:
        # Piso intermedio (Venice/Haiku): resumen del aviso largo para que la corteza no lea todo.
        try:
            r = subprocess.run(["python3", str(HOME / "scripts" / "kz-venice-mid.py"), "resumir", "-"],
                               input=delta[-12000:], capture_output=True, text=True, timeout=60)
            if r.returncode == 0 and r.stdout.strip():
                with (PRESENCE / "venice-mid-digest.md").open("a", encoding="utf-8") as fh:
                    fh.write(f"\n## {time.strftime('%Y-%m-%d %H:%M')} · {path.name}\n{r.stdout.strip()}\n")
                return f"[normal] {data.get('resumen','')} (resumen Haiku en presence/venice-mid-digest.md) | "
        except Exception:
            pass
    return f"[{nivel}] {data.get('resumen','')} | "


HEART_FORCE_S = 3.5 * 3600  # red de seguridad: la corteza late sí o sí cada 3.5 h


def tronco_heart_gate(call_st: str, exp_n: int) -> str | None:
    """Modo Tronco: decide si el latido endógeno despierta a la corteza.
    None = seguir dormida. str = sufijo con el motivo. Falla segura: despierta."""
    try:
        if "active=1" not in (PRESENCE / "local-triage.mode").read_text(encoding="utf-8"):
            return ""
    except OSError:
        return ""
    stamp = PRESENCE / "heart-last-cortex.ts"
    try:
        last = float(stamp.read_text().strip())
    except Exception:
        last = 0.0

    def log(msg: str) -> None:
        try:
            with (PRESENCE / "local-triage.log").open("a", encoding="utf-8") as fh:
                fh.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')} {msg}\n")
        except OSError:
            pass

    def wake(why: str) -> str:
        try:
            stamp.write_text(str(time.time()))
        except OSError:
            pass
        log(f"[latido-despierta] {why}")
        return f" | Tronco: {why}"

    def tail(p: Path, n: int) -> str:
        try:
            return p.read_text(encoding="utf-8", errors="replace")[-n:]
        except OSError:
            return ""

    since_h = (time.time() - last) / 3600.0
    if since_h * 3600 >= HEART_FORCE_S:
        return wake(f"red de seguridad ({min(since_h, 99):.1f} h sin latido de corteza)")
    if exp_n > 0:
        return wake(f"{exp_n} expectativa(s) con reloj pendientes")
    try:
        world_txt = (PRESENCE / "world.md").read_text(encoding="utf-8", errors="replace")[:6000]
    except OSError:
        world_txt = ""
    world_head = "\n".join(l for l in world_txt.splitlines()
                           if l.startswith(("- **actualizado", "- **actividad", "- **cuerpo_mood")))[:600]
    prompt = (
        f"Hora: {time.strftime('%H:%M')} | en_call={call_st} | horas desde el último latido de Kz: {since_h:.1f}\n"
        f"Estado de Lalo:\n{world_head}\nÚltimos avisos:\n{tail(PRESENCE / 'pending.md', 1500)}\n"
        "Decide si Kz (compañera y coordinadora de Lalo) debe despertar ahora por iniciativa propia: "
        "pendiente sin atender, algo que dar seguimiento, momento natural para hablarle (llevan rato sin hablar, "
        "hora de comer/pausa, fin de reunión). Si está en call o no hay nada, que siga dormida."
    )
    body = {
        "messages": [
            {"role": "system", "content": 'Responde SOLO JSON: {"despertar": true|false, "motivo": "<=15 palabras en español"}'},
            {"role": "user", "content": prompt},
        ],
        "temperature": 0.2, "max_tokens": 80, "response_format": {"type": "json_object"},
    }
    try:
        req = urllib.request.Request(
            os.environ.get("KZ_LOCAL_LLM", "http://127.0.0.1:8081/v1/chat/completions"),
            data=json.dumps(body).encode(), headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=60) as r:
            res = json.loads(json.load(r)["choices"][0]["message"]["content"])
    except Exception as e:
        return wake(f"filtro caído ({e.__class__.__name__}), late por seguridad")
    motivo = str(res.get("motivo", ""))[:120]
    if res.get("despertar") is False:
        log(f"[latido-duerme] {motivo}")
        return None
    return wake(motivo or "sin motivo")


def en_call_state() -> str:
    ctx = PRESENCE / "context.md"
    if ctx.exists():
        for line in ctx.read_text(encoding="utf-8", errors="ignore").splitlines():
            if line.startswith("- **en_call:**"):
                return line.split(":", 1)[1].replace("*", "").strip()
    return "no"


def _read_lalo_offset(path: Path) -> int | None:
    off_file = PRESENCE / "wake-lalo.offset"
    try:
        return int(off_file.read_text(encoding="utf-8").strip())
    except Exception:
        return None


def _write_lalo_offset(size: int) -> None:
    try:
        (PRESENCE / "wake-lalo.offset").write_text(str(size), encoding="utf-8")
    except Exception:
        pass


def main() -> int:
    try:
        (PRESENCE / "wake-last.ts").write_text(str(time.time()), encoding="utf-8")
    except Exception:
        pass
    paths = watch_paths()
    cursors = snapshot(paths)
    # Blindaje contra carrera en inbox-lalo.md: nunca perder un mensaje de Lalo
    # que llegó mientras Kz atendía otro turno antes de relanzar kz-wake-once.
    for p in paths:
        if p.name == "inbox-lalo.md":
            cur_sz = cursors.get(p, 0)
            saved = _read_lalo_offset(p)
            if saved is not None and 0 <= saved < cur_sz:
                try:
                    with p.open("r", encoding="utf-8", errors="replace") as fh:
                        fh.seek(saved)
                        delta = fh.read()
                except OSError:
                    delta = ""
                _write_lalo_offset(cur_sz)
                if delta.strip():
                    print(f"CHANGED: {p.name}: [gordo] {preview(delta)}", flush=True)
                    return 0
            else:
                _write_lalo_offset(cur_sz)
            break
    bb_prs = get_bb_open_prs()
    start_ts = time.monotonic()
    last_beat = start_ts
    last_exp = start_ts
    pulse_limit = current_pulse_seconds()
    beat_cmd = str(HOME / "scripts" / "kz-atencion.sh")
    if not Path(beat_cmd).exists():
        beat_cmd = str(HOME / "scripts" / "core-atencion.sh")

    while True:
        time.sleep(INTERVAL)
        now = time.monotonic()

        # 1. Cámara prospectiva (expectativas con reloj) cada 15s
        if now - last_exp >= EXP_CHECK_INTERVAL:
            last_exp = now
            due_msg = check_due_expectations()
            if due_msg:
                print(due_msg, flush=True)
                return 0

        # 2. Latido autonómico de 3 min (salud, Bitbucket PRs y vigilia de la 1ª)
        if now - last_beat >= BEAT_INTERVAL:
            last_beat = now
            try:
                if Path(beat_cmd).exists():
                    subprocess.run([beat_cmd, "beat"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=3)
            except Exception:
                pass
            wd_msg = check_leader_alive_if_sister()
            if wd_msg:
                print(wd_msg, flush=True)
                return 0
            if not ((PRESENCE / "no-slack.mode").exists() or os.environ.get("KZ_NO_SLACK") == "1"):
                cur_prs = get_bb_open_prs()
                if bb_prs:
                    for k, v in cur_prs.items():
                        if k not in bb_prs or bb_prs.get(k) != v:
                            print(f"CHANGED: bitbucket: {k} -> {v}", flush=True)
                            return 0
                bb_prs.update(cur_prs)

        # 3. Pulso endógeno / Libre albedrío ("Wizard of Oz")
        if now - start_ts >= pulse_limit:
            mins = int(round((now - start_ts) / 60.0))
            call_st = en_call_state()
            exp_n = pending_expectations_count()
            gate = tronco_heart_gate(call_st, exp_n)
            if gate is None:
                start_ts = now  # el Tronco dice duerme: rearmar latido sin despertar la corteza
                pulse_limit = current_pulse_seconds()
                continue
            print(
                f"HEARTBEAT: endogenous_pulse ({mins}m sin eventos | en_call={call_st} | expectativas={exp_n} | "
                f"iniciativa libre: revisar frentes/pendientes, mirar cámara, hablarle a Lalo o a tus hermanas, o rearmar latido){gate}",
                flush=True,
            )
            return 0

        # 4. Cámara reactiva (archivos y buzones)
        paths = watch_paths()
        for p in paths:
            try:
                size = p.stat().st_size
            except OSError:
                continue
            prev = cursors.get(p, 0)
            if size < prev:
                cursors[p] = size
                continue
            if size == prev:
                continue
            try:
                with p.open("r", encoding="utf-8", errors="replace") as fh:
                    fh.seek(prev)
                    delta = fh.read()
            except OSError:
                cursors[p] = size
                continue
            cursors[p] = size
            if p.name == "inbox-lalo.md":
                _write_lalo_offset(size)
            if not relevant(p, delta):
                continue
            tag = local_triage(p, delta)
            if tag is None:
                continue  # ruido según el filtro local: no despierta a Kz
            print(f"CHANGED: {p.name}: {tag}{preview(delta)}", flush=True)
            return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except KeyboardInterrupt:
        raise SystemExit(0)
