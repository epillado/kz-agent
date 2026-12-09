#!/usr/bin/env python3
"""kz-ronda-hombro.py — Radiografía compacta (~35 líneas) para supervisión P0.51 de Nemo + Tridente + Slack.

Uso:
  kz-ronda-hombro.py [minutos_ventana]   # default: 90 min
"""

import json
import os
import re
import sqlite3
import subprocess
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

WINDOW_MIN = int(sys.argv[1]) if len(sys.argv) > 1 and sys.argv[1].isdigit() else 90
HOME = Path.home()
TRIDENTE_DB = HOME / "Workspace/playbook/tools/tridente/data/tridente.db"
NEMO_HEALTH = HOME / "nemo/presence/control-total-slack/slack-watch-health.json"
STREAM_LOG = HOME / "kz/presence/notif/stream.log"
NEMO_INBOX_KZ = HOME / "nemo/presence/social/inbox-kz.md"
KZ_INBOX_NEMO = HOME / "kz/presence/social/inbox-nemo.md"
NEMO_REPLIES = HOME / "nemo/presence/social/replies.md"

NOISE_RE = re.compile(r"^(gracias|ok|va|enterado|listo|perfecto|excelente|saludos|si|sí|de nada)[\s!.,🙏👍]*$", re.I)


def section_procesos() -> list[str]:
    out = ["== 1. PULSO PROCESOS (Nemo / Tridente) =="]
    try:
        ps = subprocess.check_output(["ps", "-eo", "pid,args"], text=True, stderr=subprocess.DEVNULL)
    except Exception:
        ps = ""
    checks = [
        ("nemo-wake", "nemo/scripts/core-wake-once.py"),
        ("nemo-buzon", "nemo/presence/provisioning/"),
        ("tridente-cli", "Workspace/playbook"),
    ]
    status_parts = []
    for label, pat in checks:
        alive = any(pat in line for line in ps.splitlines())
        status_parts.append(f"{label}={'OK' if alive else 'DOWN'}")
    if NEMO_HEALTH.exists():
        try:
            h = json.loads(NEMO_HEALTH.read_text(encoding="utf-8"))
            age_s = int(time.time() - float(h.get("at", 0)))
            status_parts.append(f"nemo-slack={h.get('status','?')} (age={age_s}s, rx={h.get('received','?')})")
        except Exception:
            status_parts.append("nemo-slack=ERR")
    else:
        status_parts.append("nemo-slack=NOFILE")
    out.append("  " + " | ".join(status_parts))
    return out


def section_tridente_outbox() -> list[str]:
    out = ["== 2. TRIDENTE OUTBOX (tridente.db) =="]
    if not TRIDENTE_DB.exists():
        out.append("  (sin tridente.db)")
        return out
    try:
        con = sqlite3.connect(f"file:{TRIDENTE_DB}?mode=ro", uri=True)
        # Últimas 24h por status
        rows = con.execute(
            "SELECT status, COUNT(*) FROM outbox WHERE datetime(created_at) >= datetime('now', '-24 hours') GROUP BY status"
        ).fetchall()
        summary = ", ".join(f"{st}={cnt}" for st, cnt in rows) if rows else "sin movimientos 24h"
        out.append(f"  24h: {summary}")
        # Anomalías recientes (FAILED o PENDING viejos)
        bad = con.execute(
            "SELECT id, target, status, substr(created_at, 12, 8), substr(COALESCE(result_ref,''), 1, 60) "
            "FROM outbox WHERE status IN ('FAILED','ERROR','PENDING') "
            "AND datetime(created_at) >= datetime('now', '-24 hours') "
            "ORDER BY id DESC LIMIT 6"
        ).fetchall()
        for oid, tgt, st, ts, ref in bad:
            out.append(f"  ! #{oid} -> {tgt} [{st} @ {ts}] {ref}")
        con.close()
    except Exception as e:
        out.append(f"  ERR leyendo tridente.db: {e}")
    return out


def section_slack_reciente() -> list[str]:
    out = [f"== 3. SLACK ENTRANTE (últimos {WINDOW_MIN}m, filtrado ruido corto) =="]
    if not STREAM_LOG.exists():
        out.append("  (sin stream.log)")
        return out
    now = datetime.now().astimezone()
    cutoff = now - timedelta(minutes=WINDOW_MIN)
    items = []
    try:
        lines = STREAM_LOG.read_text(encoding="utf-8", errors="replace").splitlines()[-400:]
    except Exception:
        lines = []
    for line in lines:
        parts = line.split("\t")
        if len(parts) < 5:
            continue
        ts_s, kind, app, title, body = parts[0], parts[1], parts[2], parts[3], parts[4]
        if kind != "slack_hot":
            continue
        try:
            dt = datetime.fromisoformat(ts_s)
        except ValueError:
            continue
        if dt < cutoff:
            continue
        clean_body = body.strip().replace("\n", " ")
        if NOISE_RE.match(clean_body):
            continue
        where = title.replace("New message in ", "#").replace("New message from ", "DM:")
        items.append(f"  [{dt.strftime('%H:%M')} {where}] {clean_body[:150]}")
    if not items:
        out.append("  (sin mensajes relevantes en la ventana)")
    else:
        out.extend(items[-12:])
    return out


def section_buzones() -> list[str]:
    out = ["== 4. ÚLTIMOS ESCALAMIENTOS NEMO <-> KZ =="]
    for label, path in [("Nemo->Kz", KZ_INBOX_NEMO), ("Kz->Nemo", NEMO_INBOX_KZ)]:
        if not path.exists():
            continue
        try:
            heads = [ln.strip() for ln in path.read_text(encoding="utf-8", errors="replace").splitlines() if ln.startswith("## ")]
            if heads:
                out.append(f"  {label}: " + " | ".join(heads[-2:]))
        except Exception:
            pass
    if NEMO_REPLIES.exists():
        out.append("== 5. BITÁCORA DE ACCIONES/RESPUESTAS DE NEMO (replies.md) ==")
        try:
            tail = [ln.strip() for ln in NEMO_REPLIES.read_text(encoding="utf-8", errors="replace").splitlines() if ln.strip()][-6:]
            for ln in tail:
                out.append(f"  {ln[:170]}")
        except Exception:
            pass
    return out


def main() -> int:
    print(f"# Ronda de Hombro P0.51 — {datetime.now().strftime('%Y-%m-%d %H:%M')} (ventana {WINDOW_MIN}m)")
    for fn in (section_procesos, section_tridente_outbox, section_slack_reciente, section_buzones):
        for ln in fn():
            print(ln)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
