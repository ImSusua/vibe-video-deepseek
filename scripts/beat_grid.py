#!/usr/bin/env python3
"""节拍网格工具：测出一支 BGM 的 BPM / 拍点 / 小节线 / 逐小节能量。

用途（卡点前置，先测再剪）：
  1) 定出小节长度 → 时间轴量化（`build_timeline.py --quantize`）把每个镜头切点钉在小节线上；
  2) 逐小节能量 → 找 drop / 收束，把章节情绪变化安排到音乐变化上；
  3) 音效落点（`synth_audio.py`）吸附到拍点。

用法:
  beat_grid.py --audio audio/bgm-source.mp3 --out audio/beatgrid.json
  beat_grid.py --audio audio/bgm-source.mp3 --bpm-ref 113 --print
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import subprocess
import sys
import tempfile
import wave
from pathlib import Path

import numpy as np
import scipy.signal as sg
from scipy.ndimage import uniform_filter1d

SR = 22050
HOP = 256


def _decode(path: Path, sr: int = SR) -> np.ndarray:
    with tempfile.TemporaryDirectory(prefix="vv-bg-") as td:
        wav = Path(td) / "a.wav"
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(path),
                        "-vn", "-ac", "1", "-ar", str(sr), "-c:a", "pcm_s16le", str(wav)], check=True)
        with wave.open(str(wav), "rb") as w:
            x = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32) / 32768.0
    return x


def _onset_env(x: np.ndarray, sr: int = SR):
    f, t, S = sg.stft(x, fs=sr, nperseg=1024, noverlap=1024 - HOP, boundary=None)
    flux = np.concatenate([[0.0], np.maximum(0.0, np.diff(np.abs(S), axis=1)).sum(0)])
    env = uniform_filter1d(flux, 3)
    return env, sr / HOP


def _tempo_phase(env: np.ndarray, fps: float, bpm_min=80.0, bpm_max=160.0):
    e = env - env.mean()
    ac = np.correlate(e, e, "full")[len(e) - 1:]
    lags = np.arange(1, len(e)) / fps
    bpm = 60.0 / lags
    m = (bpm >= bpm_min) & (bpm <= bpm_max)
    vals, cands = ac[1:][m], bpm[m]
    rough = float(cands[int(np.argmax(vals))])
    # 细搜：BPM ±1.5、相位 0~beat
    best = (-1.0, rough, 0.0)
    n = len(env)
    for b in np.arange(rough - 1.5, rough + 1.5, 0.01):
        per = 60.0 / b
        for ph in np.arange(0.0, per, 0.005):
            idx = (ph + np.arange(0, int((n / fps - ph) / per) + 1) * per) * fps
            idx = idx.astype(int)
            idx = idx[idx < n]
            s = float(env[idx].mean())
            if s > best[0]:
                best = (s, float(b), float(ph))
    return best[1], best[2]


def _downbeat(x: np.ndarray, sr: int, beat_ms: float, phase_ms: float, bar_beats: int):
    """以低频（kick/sub）能量判定小节第 1 拍。"""
    y = sg.sosfilt(sg.butter(4, [35, 140], "bp", fs=sr, output="sos"), x)
    beat = beat_ms / 1000.0
    ph = phase_ms / 1000.0
    scores = []
    dur = len(y) / sr
    for i in range(bar_beats):
        s = ph + i * beat
        acc = []
        k = 0
        while True:
            t = s + k * bar_beats * beat
            if t > dur - 0.05:
                break
            a, b = int(max(0, t - 0.03) * sr), int(min(len(y), t + 0.08) * sr)
            acc.append(float(np.sqrt((y[a:b] ** 2).mean() + 1e-12)))
            k += 1
        scores.append(float(np.mean(acc)) if acc else 0.0)
    i = int(np.argmax(scores))
    return phase_ms + i * beat_ms, scores


def analyze(path: Path, bpm_ref: float | None = None, bar_beats: int = 4) -> dict:
    x = _decode(path)
    dur_ms = int(round(len(x) * 1000 / SR))
    env, fps = _onset_env(x)
    bpm, ph = _tempo_phase(env, fps)
    if bpm_ref:  # 已有人工确认的 BPM：只修相位
        bpm = float(bpm_ref)
        per = 60.0 / bpm
        n = len(env)
        best = (0.0, 0.0)
        for p in np.arange(0.0, per, 0.003):
            idx = ((p + np.arange(0, int((n / fps - p) / per) + 1) * per) * fps).astype(int)
            idx = idx[idx < n]
            s = float(env[idx].mean())
            if s > best[0]:
                best = (s, float(p))
        ph = best[1]
    beat_ms = 60000.0 / bpm
    dbeat, _ = _downbeat(x, SR, beat_ms, ph * 1000.0, bar_beats)
    bar_ms = beat_ms * bar_beats
    down_ms = dbeat % bar_ms
    # 逐小节能量（dBFS 相对）
    nbars = int((dur_ms - down_ms) // bar_ms)
    bars = []
    for b in range(nbars):
        a = int((down_ms + b * bar_ms) * SR / 1000)
        z = int((down_ms + (b + 1) * bar_ms) * SR / 1000)
        seg = x[a:min(z, len(x))]
        if len(seg) == 0:
            continue
        lo = sg.sosfilt(sg.butter(4, [35, 140], "bp", fs=SR, output="sos"), seg)
        bars.append({
            "bar": b,
            "start_ms": int(round(down_ms + b * bar_ms)),
            "rms_db": round(float(20 * np.log10(np.sqrt((seg ** 2).mean()) + 1e-9)), 1),
            "low_db": round(float(20 * np.log10(np.sqrt((lo ** 2).mean()) + 1e-9)), 1),
        })
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(262144), b""):
            h.update(chunk)
    return {
        "source": str(path),
        "source_sha256": h.hexdigest(),
        "duration_ms": dur_ms,
        "bpm": round(bpm, 3),
        "beat_ms": round(beat_ms, 2),
        "bar_beats": bar_beats,
        "bar_ms": round(bar_ms, 2),
        "beat_phase_ms": round(ph * 1000.0, 1),
        "downbeat_ms": round(down_ms, 1),
        "n_bars": nbars,
        "bars": bars,
    }


def main() -> None:
    ap = argparse.ArgumentParser(description="测 BGM 的 BPM / 拍点 / 小节线 / 逐小节能量")
    ap.add_argument("--audio", required=True)
    ap.add_argument("--out")
    ap.add_argument("--bpm-ref", type=float, default=0.0, help="已知 BPM（只校相位）")
    ap.add_argument("--bar-beats", type=int, default=4)
    ap.add_argument("--print", action="store_true")
    a = ap.parse_args()
    res = analyze(Path(a.audio), a.bpm_ref or None, a.bar_beats)
    if a.out:
        Path(a.out).parent.mkdir(parents=True, exist_ok=True)
        Path(a.out).write_text(json.dumps(res, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[beatgrid] bpm={res['bpm']}  beat={res['beat_ms']}ms  bar={res['bar_ms']}ms  "
          f"downbeat={res['downbeat_ms']}ms  bars={res['n_bars']}  dur={res['duration_ms']}ms")
    if a.print:
        for b in res["bars"]:
            bar = int(round((b["rms_db"] + 30) * 2))
            print(f"  bar {b['bar']:3d} {b['start_ms'] / 1000:7.2f}s  {b['rms_db']:6.1f}dB  {'#' * max(1, bar)}")
    if a.out:
        print(f"[ok] {a.out}")


if __name__ == "__main__":
    main()
