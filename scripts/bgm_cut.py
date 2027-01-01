#!/usr/bin/env python3
"""bgm_cut.py —— 把外部 BGM 按小节「重排 + 卡点」成静默片的床（可叠 SFX）。

与 skill 里 bgm_bed.py 的分工：bgm_bed 只会「从头顺序铺 + 循环补齐」；
本脚本解决「音乐段落必须配合画面叙事」的剪辑问题——用 --map 指定
「成片小节 → 原曲小节」的映射，按小节线把曲子剪成新结构
（例：引子重复 1 小节延长悬念 → drop 落在成片第 8 小节 → 尾音收束落版）。

接缝处理：相邻且原曲连续的小节不加任何淡化（本来就是连续的）；
跳剪处前后各 4ms 零长度淡出/淡入（只压掉咔哒声，不改变小节长度、不漂移）。

用法:
  python3 bgm_cut.py --source audio/bgm-source.mp3 --grid audio/beatgrid.json \
      --map "0-6:0-6,7:6,8-21:7-20,22:73" --out out/ban_bgm.wav \
      --sfx "0.12:ding,2.05:whoosh" --sfx-scale 1.01853 --sfx-gain 0.5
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

SR = 44100


def decode(path: Path) -> np.ndarray:
    """解码为 stereo float32，shape (n, 2)。"""
    with tempfile.TemporaryDirectory(prefix="vv-cut-") as td:
        wav = Path(td) / "a.wav"
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(path), "-vn",
                        "-ac", "2", "-ar", str(SR), "-c:a", "pcm_s16le", str(wav)], check=True)
        with wave.open(str(wav), "rb") as w:
            raw = w.readframes(w.getnframes())
    x = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0
    return x.reshape(-1, 2)


def parse_map(spec: str):
    """'0-6:0-6,7:6,8-21:7-20,22:73' -> [(screen_start, screen_end, src_start)]（闭区间）"""
    out = []
    for part in spec.split(","):
        part = part.strip()
        if not part:
            continue
        l, r = part.split(":")
        def rng(t):
            if "-" in t:
                a, b = t.split("-")
                return int(a), int(b)
            return int(t), int(t)
        s0, s1 = rng(l)
        a, b = rng(r)
        if (s1 - s0) != (b - a):
            raise SystemExit(f"映射长度不一致: {part}")
        out.append((s0, s1, a))
    # 校验：成片小节从 0 起连续覆盖
    out.sort()
    cur = 0
    for s0, s1, _ in out:
        if s0 != cur:
            raise SystemExit(f"成片小节不连续: 期望 {cur}，得到 {s0}")
        cur = s1 + 1
    return out, cur  # cur = 总小节数


def main() -> None:
    ap = argparse.ArgumentParser(description="按小节映射剪辑外部 BGM（卡点用）")
    ap.add_argument("--source", required=True)
    ap.add_argument("--grid", required=True)
    ap.add_argument("--map", required=True, help='成片小节:原曲小节，如 "0-6:0-6,7:6,8-21:7-20,22:73"')
    ap.add_argument("--out", required=True)
    ap.add_argument("--xfade-ms", type=float, default=4.0, help="跳剪接缝的零长度淡出/淡入")
    ap.add_argument("--fade-in-ms", type=float, default=8.0)
    ap.add_argument("--fade-out-ms", type=float, default=350.0)
    ap.add_argument("--sfx", default="", help="音效 cue，设计时间秒:类型，逗号分隔")
    ap.add_argument("--sfx-scale", type=float, default=1.0, help="把设计时间换算成成片真实时间的系数")
    ap.add_argument("--sfx-gain", type=float, default=0.5)
    a = ap.parse_args()

    g = json.loads(Path(a.grid).read_text(encoding="utf-8"))
    bars = [b["start_ms"] for b in g["bars"]]
    dur_ms = float(g["duration_ms"])
    bar_ms = float(g["bar_ms"])

    x = decode(Path(a.source))
    n_total_src = len(x)

    segs, n_bars = parse_map(a.map)
    total = int(round(n_bars * bar_ms * SR / 1000.0))
    out = np.zeros((total, 2), dtype=np.float32)
    pos = 0
    prev_src = None
    bounds = []
    for s0, s1, src0 in segs:
        for k in range(s1 - s0 + 1):
            sb = src0 + k
            s_ms = bars[sb]
            e_ms = bars[sb + 1] if sb + 1 < len(bars) else dur_ms
            i0 = int(round(s_ms * SR / 1000.0))
            i1 = min(int(round(e_ms * SR / 1000.0)), n_total_src)
            m = min(i1 - i0, total - pos)
            if m <= 0:
                break
            out[pos:pos + m] = x[i0:i0 + m]
            bounds.append((pos, m, sb, prev_src))
            pos += m
            prev_src = sb
    nf = int(a.xfade_ms * SR / 1000.0)
    for b, (st, m, sb, prev) in enumerate(bounds):
        if prev is not None and sb != prev + 1 and m > 2 * nf:
            out[st:st + nf] *= np.linspace(0, 1, nf)[:, None]
            # 上一块尾部
            pst, pm, _, _ = bounds[b - 1]
            out[pst + pm - nf:pst + pm] *= np.linspace(1, 0, nf)[:, None]

    # 首尾淡化
    fi = int(a.fade_in_ms * SR / 1000.0)
    if fi > 0:
        out[:fi] *= np.linspace(0, 1, fi)[:, None]
    fo = int(a.fade_out_ms * SR / 1000.0)
    if fo > 0:
        out[-fo:] *= (np.linspace(1, 0, fo) ** 1.4)[:, None]

    # SFX 叠加（单声道叠加到左右）
    if a.sfx:
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        try:
            add_sfx = None
            for mod in ("music_synth", "audio_synth2"):
                try:
                    add_sfx = __import__(mod).add_sfx
                    break
                except Exception:
                    continue
            if add_sfx is None:
                raise ImportError("同目录需要 music_synth.py")
        except Exception as e:  # noqa
            raise SystemExit(f"需要 music_synth.py 提供 add_sfx: {e}")
        cues = []
        for item in a.sfx.split(","):
            item = item.strip()
            if not item or ":" not in item:
                continue
            tt, kd = item.split(":")
            cues.append((float(tt) * a.sfx_scale, kd))
        buf = np.zeros(total, dtype=np.float32)
        add_sfx(buf, cues, total / SR)
        out += (buf * a.sfx_gain)[:, None]

    # 峰值保护
    pk = float(np.abs(out).max())
    if pk > 0.98:
        out *= 0.98 / pk

    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    pcm = (np.clip(out, -1, 1) * 32767).astype(np.int16)
    with wave.open(a.out, "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.tobytes())

    # 打印成片每小节能量，核对映射是否落在预期段
    print(f"{a.out}: {total / SR:.2f}s = {n_bars} 小节 @ {g['bpm']} BPM (bar {bar_ms} ms)")
    mono = out.mean(1)
    for i in range(n_bars):
        s0 = int(round(i * bar_ms * SR / 1000.0))
        s1 = min(int(round((i + 1) * bar_ms * SR / 1000.0)), total)
        seg = mono[s0:s1]
        rms = 20 * np.log10(np.sqrt((seg ** 2).mean()) + 1e-9)
        print(f"  小节 {i:2d}  {i * bar_ms / 1000:6.2f}s  {rms:6.1f} dB")


if __name__ == "__main__":
    main()
