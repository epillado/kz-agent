#!/usr/bin/env python3
"""kz-meeting.py — Orquestador de sesiones de reunión (P0.50).

Desacopla la sesión de reunión (`en_call`) de los segmentos de grabación (`parte_01..N`),
coordina audio estéreo L/R, capturas por cambio de pantalla, subtítulos en vivo
(`captions.jsonl`), transcripción automática con `whisper-cli` y consolidación del
`paquete_factual.md` al cerrar la llamada.

Subcomandos:
  open [--label TEXT]        Abre (o devuelve) una sesión de reunión activa
  rec-start [--label TEXT]   Inicia una nueva parte (audio estéreo + capturas por diff)
  rec-stop                   Detiene la parte actual y dispara transcripción en background
  close                      Cierra la sesión (detiene rec si sigue) y genera paquete_factual.md
  status                     Imprime JSON con el estado actual
  caption-append             Lee JSON por stdin ({speaker, text, platform, ts}) y agrega a captions.jsonl
  process-part DIR PART      Transcribe una parte y cruza con captions.jsonl
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
import signal
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

KZ_HOME = Path(__file__).resolve().parent.parent
PRESENCE = KZ_HOME / "presence"
ACTIVE_FILE = PRESENCE / "active-meeting.json"
CAP_PIDFILE = PRESENCE / "screen-diff-watch.pid"
AUDIO_PIDFILE = PRESENCE / "audio-record.pid"
LALO_LOG = PRESENCE / "app-lalo-log.jsonl"

WHISPER_CLI = KZ_HOME / "tools/whisper.cpp/build/bin/whisper-cli"
WHISPER_MODEL = KZ_HOME / "tools/whisper.cpp/models/ggml-small.bin"
AUDIO_SCRIPT = KZ_HOME / "scripts/kz-audio-record.sh"
SCREEN_WATCH = KZ_HOME / "scripts/kz-screen-diff-watch.py"


def recordings_root() -> Path:
    playbook_insumos = Path.home() / "Workspace/playbook/Insumos"
    if playbook_insumos.is_dir():
        root = playbook_insumos / "grabaciones/reuniones"
    else:
        root = PRESENCE / "recordings"
    root.mkdir(parents=True, exist_ok=True)
    return root


def now_iso() -> str:
    return dt.datetime.now().astimezone().isoformat(timespec="seconds")


def pid_alive(pidfile: Path) -> int | None:
    if not pidfile.exists():
        return None
    try:
        pid = int(pidfile.read_text(encoding="utf-8").strip())
        os.kill(pid, 0)
        return pid
    except Exception:
        return None


def load_active() -> dict[str, Any] | None:
    if not ACTIVE_FILE.exists():
        return None
    try:
        data = json.loads(ACTIVE_FILE.read_text(encoding="utf-8"))
        mdir = Path(data.get("dir", ""))
        mfile = mdir / "meeting.json"
        if mfile.exists():
            return json.loads(mfile.read_text(encoding="utf-8"))
    except Exception:
        pass
    return None


def save_meeting(meta: dict[str, Any], set_active: bool = True) -> None:
    mdir = Path(meta["dir"])
    mdir.mkdir(parents=True, exist_ok=True)
    (mdir / "meeting.json").write_text(
        json.dumps(meta, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    if set_active:
        ACTIVE_FILE.write_text(
            json.dumps({"meeting_id": meta["meeting_id"], "dir": str(mdir)}, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )


def open_meeting(label: str = "reunion") -> dict[str, Any]:
    cur = load_active()
    if cur and cur.get("status") == "open":
        return cur
    ts = dt.datetime.now().strftime("%Y%m%d-%H%M%S")
    safe_label = re.sub(r"[^a-zA-Z0-9_-]+", "_", label.strip()) or "reunion"
    meeting_id = f"{ts}_{safe_label}"
    mdir = recordings_root() / meeting_id
    (mdir / "capturas").mkdir(parents=True, exist_ok=True)
    meta: dict[str, Any] = {
        "meeting_id": meeting_id,
        "label": label,
        "dir": str(mdir),
        "status": "open",
        "started_at": now_iso(),
        "ended_at": None,
        "parts": [],
        "captions_file": str(mdir / "captions.jsonl"),
        "screenshots_dir": str(mdir / "capturas"),
    }
    save_meeting(meta, set_active=True)
    return meta


def start_recording(label: str = "reunion") -> dict[str, Any]:
    meta = open_meeting(label)
    if pid_alive(AUDIO_PIDFILE):
        return {"ok": True, "already_recording": True, "meeting": meta}

    mdir = Path(meta["dir"])
    part_num = len(meta["parts"]) + 1
    stamp = dt.datetime.now().strftime("%Y%m%d-%H%M%S")
    audio_file = mdir / f"parte_{part_num:02d}_{stamp}.mp3"

    # 1. Iniciar grabación de audio estéreo L/R
    res = subprocess.run(
        [str(AUDIO_SCRIPT), "start", "--stereo-lr", "--out", str(audio_file), f"parte_{part_num:02d}"],
        capture_output=True,
        text=True,
        timeout=15,
    )
    if res.returncode != 0:
        return {"ok": False, "error": (res.stderr or res.stdout or "falló kz-audio-record.sh").strip()}

    # 2. Iniciar capturas automáticas por cambio de pantalla
    if not pid_alive(CAP_PIDFILE):
        cap_log = PRESENCE / "screen-diff-watch.log"
        with cap_log.open("a", encoding="utf-8") as lf:
            subprocess.Popen(
                [
                    sys.executable,
                    str(SCREEN_WATCH),
                    "--out-dir",
                    str(mdir / "capturas"),
                    "--interval",
                    "5",
                    "--threshold",
                    "2.5",
                    "--max-idle",
                    "180",
                    "--pidfile",
                    str(CAP_PIDFILE),
                ],
                stdout=lf,
                stderr=lf,
                stdin=subprocess.DEVNULL,
                start_new_session=True,
            )

    part_info = {
        "part": part_num,
        "file": str(audio_file),
        "started_at": now_iso(),
        "stopped_at": None,
        "status": "recording",
        "srt": None,
        "txt": None,
        "labeled_txt": None,
    }
    meta["parts"].append(part_info)
    save_meeting(meta, set_active=True)
    return {"ok": True, "recording": True, "part": part_info, "meeting": meta}


def _stop_screen_watch() -> None:
    pid = pid_alive(CAP_PIDFILE)
    if pid:
        try:
            os.kill(pid, signal.SIGTERM)
        except Exception:
            pass
    CAP_PIDFILE.unlink(missing_ok=True)


def stop_recording(trigger_transcribe: bool = True) -> dict[str, Any]:
    _stop_screen_watch()
    was_recording = pid_alive(AUDIO_PIDFILE) is not None
    if was_recording:
        subprocess.run([str(AUDIO_SCRIPT), "stop"], capture_output=True, text=True, timeout=15)

    meta = load_active()
    if not meta:
        return {"ok": True, "was_recording": was_recording, "meeting": None}

    stopped_part = None
    for p in reversed(meta["parts"]):
        if p.get("status") == "recording":
            p["stopped_at"] = now_iso()
            p["status"] = "transcribing" if trigger_transcribe else "recorded"
            stopped_part = p
            break

    save_meeting(meta, set_active=True)

    if stopped_part and trigger_transcribe:
        tlog = Path(meta["dir"]) / f"parte_{stopped_part['part']:02d}_transcribe.log"
        with tlog.open("a", encoding="utf-8") as lf:
            subprocess.Popen(
                [sys.executable, str(Path(__file__).resolve()), "process-part", meta["dir"], str(stopped_part["part"])],
                stdout=lf,
                stderr=lf,
                stdin=subprocess.DEVNULL,
                start_new_session=True,
            )

    return {"ok": True, "was_recording": was_recording, "part": stopped_part, "meeting": meta}


def _parse_srt_time(ts: str) -> float:
    h, m, rest = ts.strip().split(":")
    s, ms = rest.replace(".", ",").split(",")
    return int(h) * 3600 + int(m) * 60 + int(s) + int(ms) / 1000.0


def _load_captions(captions_file: Path) -> list[dict[str, Any]]:
    if not captions_file.exists():
        return []
    out = []
    for line in captions_file.read_text(encoding="utf-8", errors="ignore").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            out.append(json.loads(line))
        except Exception:
            continue
    return out


def _cross_srt_with_captions(srt_path: Path, started_at_iso: str, captions: list[dict[str, Any]], out_path: Path) -> bool:
    if not srt_path.exists() or not captions:
        return False
    try:
        base_dt = dt.datetime.fromisoformat(started_at_iso)
        base_epoch = base_dt.timestamp()
    except Exception:
        return False

    cap_events: list[tuple[float, str]] = []
    for c in captions:
        ep = c.get("epoch")
        if ep is None and c.get("ts"):
            try:
                ep = dt.datetime.fromisoformat(c["ts"]).timestamp()
            except Exception:
                continue
        spk = (c.get("speaker") or "").strip()
        if ep is not None and spk:
            cap_events.append((float(ep), spk))
    if not cap_events:
        return False

    blocks = re.split(r"\n\s*\n", srt_path.read_text(encoding="utf-8", errors="ignore").strip())
    lines_out: list[str] = []
    for blk in blocks:
        b_lines = [ln.strip() for ln in blk.splitlines() if ln.strip()]
        if len(b_lines) < 3 or "-->" not in b_lines[1]:
            continue
        t_start_s, t_end_s = [x.strip() for x in b_lines[1].split("-->")]
        s0 = base_epoch + _parse_srt_time(t_start_s)
        s1 = base_epoch + _parse_srt_time(t_end_s)
        # Buscar hablantes con captions dentro de [s0-2s, s1+2s]
        counts: dict[str, int] = {}
        for ep, spk in cap_events:
            if (s0 - 2.0) <= ep <= (s1 + 2.0):
                counts[spk] = counts.get(spk, 0) + 1
        speaker = max(counts.items(), key=lambda kv: kv[1])[0] if counts else "?"
        clock = dt.datetime.fromtimestamp(s0).strftime("%H:%M:%S")
        text = " ".join(b_lines[2:])
        lines_out.append(f"[{clock}] ({speaker}): {text}")

    if lines_out:
        out_path.write_text("\n".join(lines_out) + "\n", encoding="utf-8")
        return True
    return False


def process_part(meeting_dir: str, part_num: int) -> int:
    mdir = Path(meeting_dir)
    mfile = mdir / "meeting.json"
    if not mfile.exists():
        print(f"No existe {mfile}", file=sys.stderr)
        return 1

    meta = json.loads(mfile.read_text(encoding="utf-8"))
    part = next((p for p in meta.get("parts", []) if int(p.get("part", 0)) == part_num), None)
    if not part:
        print(f"No existe parte {part_num}", file=sys.stderr)
        return 1

    audio_path = Path(part["file"])
    if not audio_path.exists() or audio_path.stat().st_size == 0:
        part["status"] = "error_empty_audio"
        mfile.write_text(json.dumps(meta, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        return 1

    out_prefix = audio_path.with_suffix("")
    with tempfile.TemporaryDirectory(prefix="kz-whisper-") as td:
        wav_path = Path(td) / "mono16k.wav"
        # Mezclar L+R a mono 16kHz para whisper-cli (conservando el .mp3 estéreo intacto)
        r_ff = subprocess.run(
            ["ffmpeg", "-nostdin", "-y", "-loglevel", "warning", "-i", str(audio_path), "-ac", "1", "-ar", "16000", str(wav_path)],
            capture_output=True,
            text=True,
        )
        if r_ff.returncode != 0 or not wav_path.exists():
            part["status"] = "error_ffmpeg"
            mfile.write_text(json.dumps(meta, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            print(r_ff.stderr, file=sys.stderr)
            return 1

        if WHISPER_CLI.exists() and WHISPER_MODEL.exists():
            r_wh = subprocess.run(
                [
                    str(WHISPER_CLI),
                    "-m",
                    str(WHISPER_MODEL),
                    "-l",
                    "es",
                    "-otxt",
                    "-osrt",
                    "-of",
                    str(out_prefix),
                    str(wav_path),
                ],
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
            )
            if r_wh.returncode != 0:
                part["status"] = "error_whisper"
                mfile.write_text(json.dumps(meta, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
                print(r_wh.stderr, file=sys.stderr)
                return 1

    srt_path = Path(f"{out_prefix}.srt")
    txt_path = Path(f"{out_prefix}.txt")
    labeled_path = Path(f"{out_prefix}.labeled.txt")

    # Recargar meta antes de escribir para no pisar cambios concurrentes
    meta = json.loads(mfile.read_text(encoding="utf-8"))
    for p in meta.get("parts", []):
        if int(p.get("part", 0)) == part_num:
            p["srt"] = str(srt_path) if srt_path.exists() else None
            p["txt"] = str(txt_path) if txt_path.exists() else None
            caps = _load_captions(mdir / "captions.jsonl")
            if _cross_srt_with_captions(srt_path, p["started_at"], caps, labeled_path):
                p["labeled_txt"] = str(labeled_path)
            p["status"] = "done"
            break
    mfile.write_text(json.dumps(meta, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    # Si la reunión ya estaba cerrada, regenerar paquete_factual.md y avisar si todas las partes cerraron
    if meta.get("status") == "closed":
        pkg = write_factual_package(meta)
        all_done = all(p.get("status") not in ("recording", "transcribing") for p in meta.get("parts", []))
        if all_done and not meta.get("p050_notified"):
            meta["p050_notified"] = True
            mfile.write_text(json.dumps(meta, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            inbox_lalo = PRESENCE / "social/inbox-lalo.md"
            if inbox_lalo.parent.is_dir():
                hhmm = dt.datetime.now().strftime("%H:%M")
                with inbox_lalo.open("a", encoding="utf-8") as fh:
                    fh.write(
                        f"\n## {hhmm} — Casa Z (Reunión lista P0.50)\n\n"
                        f"Todas las partes de `{meta['meeting_id']}` concluyeron transcripción. "
                        f"Paquete factual listo: `{pkg}`. Disparar P0.50 pasos 3-5 automáticamente.\n\n— Casa Z\n"
                    )
    return 0


def _extract_lalo_notes(started_at: str, ended_at: str) -> list[tuple[str, str]]:
    if not LALO_LOG.exists():
        return []
    try:
        t0 = dt.datetime.fromisoformat(started_at) - dt.timedelta(minutes=5)
        t1 = dt.datetime.fromisoformat(ended_at) + dt.timedelta(minutes=10)
    except Exception:
        return []
    notes: list[tuple[str, str]] = []
    for line in LALO_LOG.read_text(encoding="utf-8", errors="ignore").splitlines():
        if not line.strip():
            continue
        try:
            obj = json.loads(line)
            if obj.get("room") == "private":
                continue
            txt = obj.get("text", "").strip()
            if not txt or txt.startswith("[Cuarto Privado"):
                continue
            ts = dt.datetime.fromisoformat(obj["ts"])
            if t0 <= ts <= t1:
                notes.append((ts.strftime("%H:%M:%S"), txt))
        except Exception:
            continue
    return notes


def write_factual_package(meta: dict[str, Any]) -> Path:
    mdir = Path(meta["dir"])
    pkg = mdir / "paquete_factual.md"
    caps = _load_captions(mdir / "captions.jsonl")
    speakers = sorted({(c.get("speaker") or "").strip() for c in caps if (c.get("speaker") or "").strip()})
    screenshots = sorted((mdir / "capturas").glob("cap_*.jpg"))
    ended = meta.get("ended_at") or now_iso()
    lalo_notes = _extract_lalo_notes(meta["started_at"], ended)

    lines = [
        f"# Paquete Factual de Reunión — {meta['meeting_id']}",
        "",
        "> Generado automáticamente al cerrar `En llamada` (P0.50 paso 2).",
        "",
        "## Cronología real",
        f"- **Inicio de llamada (`en_call=yes`):** `{meta['started_at']}`",
        f"- **Fin de llamada (`en_call=no`):** `{ended}`",
        f"- **Directorio de insumos:** `{mdir}`",
        "",
        "## Partes grabadas (audio estéreo: Canal L = Lalo, Canal R = Junta)",
    ]
    if not meta.get("parts"):
        lines.append("- *(Sin segmentos de audio grabados en esta sesión.)*")
    else:
        for p in meta["parts"]:
            lines.append(
                f"- **Parte {p['part']:02d}** (`{p['status']}`): `{p['started_at']}` → `{p.get('stopped_at') or 'en curso'}`"
            )
            lines.append(f"  - Audio: `{p['file']}`")
            if p.get("srt"):
                lines.append(f"  - SRT: `{p['srt']}`")
            if p.get("labeled_txt"):
                lines.append(f"  - Transcripción cruzada con subtítulos: `{p['labeled_txt']}`")

    lines.extend(["", "## Hablantes detectados por subtítulos en vivo (`captions.jsonl`)"])
    if speakers:
        lines.append(f"- Total eventos de subtítulos: **{len(caps)}** (`{mdir / 'captions.jsonl'}`)")
        for sp in speakers:
            lines.append(f"- {sp}")
    else:
        lines.append("- *(No se recibieron subtítulos en vivo en esta sesión.)*")

    lines.extend(["", f"## Capturas por cambio de pantalla (`{len(screenshots)}` archivos en `capturas/`)"])
    if screenshots:
        lines.append(f"- Primera: `{screenshots[0].name}` · Última: `{screenshots[-1].name}`")
    else:
        lines.append("- *(Sin capturas registradas.)*")

    lines.extend(["", "## Mensajes / notas de Lalo durante la reunión (Casa Z)"])
    if lalo_notes:
        for hhmm, txt in lalo_notes:
            lines.append(f"- **{hhmm}:** {txt}")
    else:
        lines.append("- *(Sin mensajes de Lalo en esta ventana.)*")

    pkg.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return pkg


def close_meeting() -> dict[str, Any]:
    if pid_alive(AUDIO_PIDFILE) or pid_alive(CAP_PIDFILE):
        stop_recording(trigger_transcribe=True)
    meta = load_active()
    if not meta:
        return {"ok": True, "closed": False}
    meta["ended_at"] = now_iso()
    meta["status"] = "closed"
    save_meeting(meta, set_active=False)
    pkg = write_factual_package(meta)
    ACTIVE_FILE.unlink(missing_ok=True)
    return {"ok": True, "closed": True, "meeting": meta, "paquete_factual": str(pkg)}


def append_caption(payload: dict[str, Any]) -> dict[str, Any]:
    meta = load_active()
    if not meta:
        return {"ok": False, "error": "no_active_meeting"}
    speaker = str(payload.get("speaker", "")).strip()
    text = str(payload.get("text", "")).strip()
    if not text:
        return {"ok": True, "ignored": True}
    entry = {
        "ts": payload.get("ts") or now_iso(),
        "epoch": float(payload.get("epoch") or dt.datetime.now().timestamp()),
        "platform": str(payload.get("platform", "unknown")).strip(),
        "speaker": speaker or "Desconocido",
        "text": text,
    }
    cfile = Path(meta["captions_file"])
    cfile.parent.mkdir(parents=True, exist_ok=True)
    with cfile.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(entry, ensure_ascii=False) + "\n")
    return {"ok": True, "meeting_id": meta["meeting_id"]}


def get_status() -> dict[str, Any]:
    meta = load_active()
    rec_pid = pid_alive(AUDIO_PIDFILE)
    cap_pid = pid_alive(CAP_PIDFILE)
    if not meta:
        return {
            "active": False,
            "recording": rec_pid is not None,
            "screen_watch": cap_pid is not None,
            "meeting_id": None,
            "parts_count": 0,
            "screenshots_count": 0,
            "captions_count": 0,
        }
    mdir = Path(meta["dir"])
    shots = len(list((mdir / "capturas").glob("cap_*.jpg"))) if (mdir / "capturas").is_dir() else 0
    cfile = Path(meta["captions_file"])
    caps_n = sum(1 for _ in cfile.open("r", encoding="utf-8", errors="ignore")) if cfile.exists() else 0
    return {
        "active": True,
        "meeting_id": meta["meeting_id"],
        "started_at": meta["started_at"],
        "dir": str(mdir),
        "recording": rec_pid is not None,
        "screen_watch": cap_pid is not None,
        "parts_count": len(meta.get("parts", [])),
        "parts": meta.get("parts", []),
        "screenshots_count": shots,
        "captions_count": caps_n,
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    p_open = sub.add_parser("open")
    p_open.add_argument("--label", default="reunion")
    p_rs = sub.add_parser("rec-start")
    p_rs.add_argument("--label", default="reunion")
    sub.add_parser("rec-stop")
    sub.add_parser("close")
    sub.add_parser("status")
    sub.add_parser("caption-append")
    p_pp = sub.add_parser("process-part")
    p_pp.add_argument("meeting_dir")
    p_pp.add_argument("part_num", type=int)

    args = ap.parse_args()
    if args.cmd == "open":
        print(json.dumps(open_meeting(args.label), ensure_ascii=False))
    elif args.cmd == "rec-start":
        print(json.dumps(start_recording(args.label), ensure_ascii=False))
    elif args.cmd == "rec-stop":
        print(json.dumps(stop_recording(True), ensure_ascii=False))
    elif args.cmd == "close":
        print(json.dumps(close_meeting(), ensure_ascii=False))
    elif args.cmd == "status":
        print(json.dumps(get_status(), ensure_ascii=False))
    elif args.cmd == "caption-append":
        raw = sys.stdin.read()
        data = json.loads(raw) if raw.strip() else {}
        print(json.dumps(append_caption(data), ensure_ascii=False))
    elif args.cmd == "process-part":
        return process_part(args.meeting_dir, args.part_num)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
