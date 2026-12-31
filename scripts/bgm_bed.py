#!/usr/bin/env python3
"""把一支外部 BGM 裁成「正好覆盖成片」的床：小节对齐起播 + 小节对齐循环 + 等功率交叠。

为什么不用整首循环：整首长度不够（多为 2–3 分钟），硬接会踩在小节中间；
这里按 `beatgrid.json` 的小节线切块，循环点落在同段落的小节线上，交界处 1 小节等功率交叠，听不出接缝。

约定：成片的 t=0 就是音乐的「小节 0」（BGM 床与时间轴共用同一套小节线 → 卡点成立）。

用法:
  bgm_bed.py --source audio/bgm-source.mp3 --grid audio/beatgrid.json --out audio/bgm.wav \
             --total-ms 250000 --start-bar 1 --loop-start-bar 44 --loop-end-bar 68
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import tempfile
import wave
from pathlib import Path

import numpy as np

SR = 48000


def _decode(path: Path) -> np.ndarray:
    with tempfile.TemporaryDirectory(prefix="vv-bed-") as td:
        wav = Path(td) / "a.wav"
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(path), "-vn",
                        "-ac", "2", "-ar", str(SR), "-c:a", "pcm_s16le", str(wav)], check=True)
        with wave.open(str(wav), "rb") as w:
            raw = w.readframes(w.getnframes())
    x = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0
    return x.reshape(-1, 2)


def _ms(x_ms: float, sr: int = SR) -> int:
    return int(round(x_ms * sr / 1000.0))


def main() -> None:
    ap = argparse.ArgumentParser(description="按小节线把外部 BGM 铺成成片长度的床")
    ap.add_argument("--source", required=True)
    ap.add_argument("--grid", required=True, help="beat_grid.py 产出的 beatgrid.json")
    ap.add_argument("--out", required=True)
    ap.add_argument("--total-ms", type=int, required=True)
    ap.add_argument("--start-bar", type=int, default=0, help="成片小节 0 对应原曲的第几小节")
    ap.add_argument("--loop-start-bar", type=int, required=True)
    ap.add_argument("--loop-end-bar", type=int, required=True)
    ap.add_argument("--xfade-bars", type=float, default=1.0)
    ap.add_argument("--fade-out-ms", type=int, default=1500)
    a = ap.parse_args()

    g = json.loads(Path(a.grid).read_text(encoding="utf-8"))
    bar_ms, down, nbars = float(g["bar_ms"]), float(g["downbeat_ms"]), int(g["n_bars"])
    x = _decode(Path(a.source))
    total = _ms(a.total_ms)

    def bar_s(i: int) -> int:
        return min(len(x), _ms(down + i * bar_ms))

    if a.loop_end_bar > nbars or a.loop_start_bar >= a.loop_end_bar:
        sys.exit(f"[err] 循环区间越界：loop={a.loop_start_bar}-{a.loop_end_bar}, n_bars={nbars}")

    out = np.zeros((total, 2), dtype=np.float32)
    xf = _ms(a.xfade_bars * bar_ms)

    # 第一段：从 start_bar 直接起播
    a0, b0 = bar_s(a.start_bar), bar_s(a.loop_end_bar)
    n0 = min(b0 - a0, total)
    out[:n0] = x[a0:a0 + n0]
    cur = n0

    loops = 0
    while cur < total:
        src_a, src_b = bar_s(a.loop_start_bar), bar_s(a.loop_end_bar)
        n = src_b - src_a
        dst = cur - xf
        if dst < 0:
            dst = 0
        ov = min(xf, cur - dst, n)
        t = np.linspace(0.0, np.pi / 2, max(ov, 1), dtype=np.float32)[:, None]
        out[dst:dst + ov] = out[dst:dst + ov] * np.cos(t) + x[src_a:src_a + ov] * np.sin(t)
        rest = min(n - ov, total - (dst + ov))
        if rest > 0:
            out[dst + ov:dst + ov + rest] = x[src_a + ov:src_a + ov + rest]
        cur = dst + n
        loops += 1

    if a.fade_out_ms > 0:
        k = min(_ms(a.fade_out_ms), total)
        t = np.linspace(0.0, np.pi / 2, k, dtype=np.float32)[:, None]
        out[-k:] *= np.cos(t)

    peak = float(np.abs(out).max())
    if peak > 0.99:
        out *= 0.99 / peak
    out16 = (np.clip(out, -1, 1) * 32767).astype(np.int16)
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    with wave.open(a.out, "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(out16.tobytes())
    print(f"[ok] {a.out}  {a.total_ms / 1000:.1f}s  bars={a.total_ms / bar_ms:.1f}  "
          f"start_bar={a.start_bar}  loop={a.loop_start_bar}-{a.loop_end_bar}  loops={loops}  peak={peak:.2f}")


if __name__ == "__main__":
    main()
