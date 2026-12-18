#!/usr/bin/env python3
"""kz-screen-diff-watch.py — Captura pantalla en Wayland (spectacle) solo cuando cambia.

Uso:
  kz-screen-diff-watch.py --out-dir /ruta/capturas [--interval 5] [--threshold 2.5] [--pidfile /ruta/pid]
"""
from __future__ import annotations

import argparse
import datetime as dt
import os
import signal
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import numpy as np
from PIL import Image

RUNNING = True


def _handle_signal(_signum, _frame):
    global RUNNING
    RUNNING = False


def frame_signature(img_path: Path) -> np.ndarray:
    with Image.open(img_path) as im:
        small = im.convert("L").resize((160, 90), Image.Resampling.BILINEAR)
        return np.asarray(small, dtype=np.float32)


def save_jpeg(src_png: Path, dst_jpg: Path, quality: int = 85) -> None:
    with Image.open(src_png) as im:
        rgb = im.convert("RGB")
        rgb.save(dst_jpg, format="JPEG", quality=quality, optimize=True)


def capture_once(tmp_png: Path) -> bool:
    try:
        res = subprocess.run(
            ["spectacle", "-b", "-n", "-o", str(tmp_png)],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=10,
            check=False,
        )
        return res.returncode == 0 and tmp_png.exists() and tmp_png.stat().st_size > 0
    except Exception:
        return False


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out-dir", required=True)
    ap.add_argument("--interval", type=float, default=5.0)
    ap.add_argument("--threshold", type=float, default=2.5, help="MAD threshold (0-255) on 160x90 gray")
    ap.add_argument("--max-idle", type=float, default=180.0, help="Force snapshot every N sec even if static (0=off)")
    ap.add_argument("--pidfile", default="")
    args = ap.parse_args()

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    signal.signal(signal.SIGTERM, _handle_signal)
    signal.signal(signal.SIGINT, _handle_signal)

    pidfile = Path(args.pidfile) if args.pidfile else None
    if pidfile:
        pidfile.parent.mkdir(parents=True, exist_ok=True)
        pidfile.write_text(f"{os.getpid()}\n", encoding="utf-8")

    last_sig: np.ndarray | None = None
    last_saved_ts = 0.0
    saved_count = 0

    with tempfile.TemporaryDirectory(prefix="kz-cap-") as td:
        tmp_png = Path(td) / "frame.png"
        try:
            while RUNNING:
                t0 = time.monotonic()
                if capture_once(tmp_png):
                    try:
                        sig = frame_signature(tmp_png)
                        now_m = time.monotonic()
                        diff = float(np.abs(sig - last_sig).mean()) if last_sig is not None else 999.0
                        idle_force = args.max_idle > 0 and (now_m - last_saved_ts) >= args.max_idle
                        if last_sig is None or diff >= args.threshold or idle_force:
                            stamp = dt.datetime.now().strftime("%Y%m%d_%H%M%S")
                            dst = out_dir / f"cap_{stamp}.jpg"
                            save_jpeg(tmp_png, dst, quality=85)
                            last_sig = sig
                            last_saved_ts = now_m
                            saved_count += 1
                    except Exception as e:
                        print(f"[kz-screen-diff] error procesando frame: {e}", file=sys.stderr, flush=True)
                    finally:
                        try:
                            tmp_png.unlink(missing_ok=True)
                        except Exception:
                            pass

                elapsed = time.monotonic() - t0
                sleep_s = max(0.5, args.interval - elapsed)
                # Dormir en tramos cortos para responder rápido a SIGTERM
                end_sleep = time.monotonic() + sleep_s
                while RUNNING and time.monotonic() < end_sleep:
                    time.sleep(min(0.25, max(0.0, end_sleep - time.monotonic())))
        finally:
            if pidfile:
                try:
                    pidfile.unlink(missing_ok=True)
                except Exception:
                    pass
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
