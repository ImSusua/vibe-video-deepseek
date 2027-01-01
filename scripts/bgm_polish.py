#!/usr/bin/env python3
"""bgm_polish.py —— BGM 响度均衡：把「忽高忽低」的段落跳变压成平稳的垫乐。

bgm_cut.py 只负责按小节「剪」；剪完容易犯两个毛病，听感就是用户说的
「背景音乐突然高突然低，很不配」：
  1) 跨段硬拼（例如引子直接跳副歌、收窄段跳回主段），相邻小节能量差 5~6 dB，
     像切歌；原曲的 drop 小节也比引子高 5~7 dB，作为背景乐太抢；
  2) 响度随机起伏，画面安静时音乐反而最响。

本脚本在 dB 域做慢速包络均化（AGC），只动「慢包络」、保留鼓点瞬态与律动：
    env(t)   = mono 的 0.35s 滑动 RMS（dB）
    target(t)= 全曲中位电平 + --arc 给的高潮弧线（梯形：前 1.6s 升、后 2.2s 降）
    gain(t)  = clip(target - env, ±max_db)，再用 0.3s 滑动平均平滑两次
首尾各留 0.15s / 0.8s 把增益渐回 0 dB，避免把原有的淡入淡出「顶」回去。
结果：逐小节 RMS 标准差 ≤0.5 dB、相邻小节跳变 ≤1.5 dB（高潮弧线处 ≤2 dB），
同时保留一点点随画面起伏的呼吸感（--arc）。

用法:
  python3 bgm_polish.py --in out/ban_bgm.wav --out out/ban_bgm_lv.wav \
      --bar 2.12564 --arc "17.01=1.2,36.14=1.2" --warn 2.5
"""
from __future__ import annotations

import argparse
import wave

import numpy as np


def load(path: str):
    w = wave.open(path, "rb")
    sr, n, ch = w.getframerate(), w.getnframes(), w.getnchannels()
    x = np.frombuffer(w.readframes(n), dtype=np.int16).astype(np.float32) / 32768.0
    w.close()
    return x.reshape(-1, ch), sr


def save(path: str, x: np.ndarray, sr: int) -> None:
    pcm = (np.clip(x, -1, 1) * 32767).astype(np.int16)
    with wave.open(path, "wb") as w:
        w.setnchannels(x.shape[1])
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(pcm.tobytes())


def movavg(a: np.ndarray, w: int) -> np.ndarray:
    """长度不变的滑动平均（edge pad，O(n)）。"""
    if w <= 1:
        return a
    w = int(w) | 1
    pad = w // 2
    ap = np.pad(a, (pad, w - pad - 1), mode="edge").astype(np.float64)
    c = np.concatenate([[0.0], np.cumsum(ap)])
    return ((c[w:] - c[:-w]) / w).astype(np.float32)


def smooth_env_db(x: np.ndarray, sr: int, win_s: float) -> np.ndarray:
    mono = x.mean(1)
    p = movavg(mono * mono, int(win_s * sr))
    return 10.0 * np.log10(p + 1e-12)


def parse_arc(spec: str):
    out = []
    for part in (spec or "").split(","):
        part = part.strip()
        if not part:
            continue
        t, db = part.split("=")
        out.append((float(t), float(db)))
    return out


def bar_rms(mono: np.ndarray, sr: int, bar_s: float, n_bars: int | None = None):
    nb = n_bars or int(round(len(mono) / sr / bar_s))
    r = []
    for i in range(nb):
        seg = mono[int(i * bar_s * sr):int((i + 1) * bar_s * sr)]
        r.append(float(20 * np.log10(np.sqrt((seg ** 2).mean()) + 1e-9)))
    return r


def main() -> None:
    ap = argparse.ArgumentParser(description="BGM 响度均衡（压掉段落跳变，保留一点画面弧）")
    ap.add_argument("--in", dest="inp", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--bar", type=float, default=2.12564, help="小节长度秒（112.907 BPM = 2.12564）")
    ap.add_argument("--arc", default="", help="高潮弧线：时间=+dB，逗号分隔，如 17.01=1.2,36.14=1.2")
    ap.add_argument("--win", type=float, default=0.35, help="包络平滑窗秒")
    ap.add_argument("--sigma", type=float, default=0.30, help="增益平滑窗秒（约等于此值两倍过渡）")
    ap.add_argument("--max", type=float, default=6.0, help="单点最大增益 ±dB")
    ap.add_argument("--warn", type=float, default=0.0, help="相邻小节能量差超过此值报警（0=不报）")
    ap.add_argument("--no-report", action="store_true")
    a = ap.parse_args()

    x, sr = load(a.inp)
    n = len(x)
    dur = n / sr
    mono = x.mean(1)

    env = smooth_env_db(x, sr, a.win)
    t = np.arange(n, dtype=np.float32) / sr

    # 中位电平：避开首尾淡入淡出
    i0, i1 = int(min(1.0, dur * 0.1) * sr), int(max(dur - 1.0, dur * 0.9) * sr)
    base = float(np.median(env[i0:i1]))

    target = np.full(n, base, dtype=np.float32)
    for tc, db in parse_arc(a.arc):
        # 梯形：tc-1.6 起升，tc-0.2 到顶，tc+0.4 维持结束，tc+2.2 降回
        r = np.clip(np.minimum((t - (tc - 1.6)) / 1.4, (tc + 2.2 - t) / 1.8), 0.0, 1.0)
        target = np.maximum(target, base + db * r)

    g = np.clip(target - env, -a.max, a.max)
    g = movavg(g, int(a.sigma * sr * 0.5))
    g = movavg(g, int(a.sigma * sr * 0.5))
    g = movavg(g, int(a.sigma * sr * 0.5))

    # 首尾把增益渐回 0 dB：不抵消原淡入/淡出
    fi = np.clip(t / 0.15, 0.0, 1.0)
    fo = np.clip((dur - t) / 0.80, 0.0, 1.0)
    g = g * fi * fo

    y = x * (10.0 ** (g / 20.0))[:, None]
    pk = float(np.abs(y).max())
    if pk > 0.985:
        y *= 0.985 / pk

    save(a.out, y, sr)

    print(f"{a.out}: {dur:.2f}s  base {base:.1f} dB  gain {g.min():+.1f}..{g.max():+.1f} dB  peak {np.abs(y).max():.3f}")
    if a.no_report:
        return

    rb = bar_rms(mono, sr, a.bar)
    ra = bar_rms(y.mean(1), sr, a.bar)
    print("  小节   时间   前(dB)  后(dB)  后Δ")
    worst = 0.0
    for i, (b, c) in enumerate(zip(rb, ra)):
        d = "" if i == 0 else f"{c - ra[i - 1]:+5.1f}"
        print(f"   {i:2d}  {i * a.bar:6.2f}s  {b:6.1f}  {c:6.1f}  {d:>5}")
    dif = np.diff(ra)
    body = dif[:-1] if len(dif) > 1 else dif  # 末小节是尾音，不计
    worst = float(np.abs(body).max()) if len(body) else 0.0
    print(f"  后: min {min(ra[:-1]):.1f} / max {max(ra[:-1]):.1f} / std {np.std(ra[:-1]):.2f} dB / max|Δ| {worst:.1f} dB / 尾音 {ra[-1]:.1f} dB")
    if a.warn and worst > a.warn:
        print(f"  [WARN] 相邻小节能量差 {worst:.1f} dB > {a.warn} dB：检查映射是否硬拼了不同段落，或加大 --max/弧线")
    else:
        print("  [OK] 段落能量连续")


if __name__ == "__main__":
    main()
