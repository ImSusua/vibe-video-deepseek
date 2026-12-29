#!/usr/bin/env python3
"""

自制配乐与音效合成模板 —— 零外部素材，纯 numpy/scipy（需 scipy.signal）。

用法（在分集工程根目录运行）:
  python3 $T/scripts/synth_audio.py            # -> audio/bgm_raw.wav / audio/bgm.wav(-19 LUFS) / audio/sfx.wav
  python3 $T/scripts/synth_audio.py .          # 同上（显式给工程根目录）

改哪里（模板按「章节序号」套用 CHAPTER_CFG，共 6 章；章数不足/超出会按 i % len 循环）:
  1. CHAPTER_CFG：每章选一个编曲型 style（night / lab / groove / build / drive / resolve），
     填 prog（每小节和弦，从 CH 里选）/ leads（旋律动机 bar、MEL 名、音色 ep|lead|mallet、增益、dbl 钟琴高八度）、
     riser_in=(时长s, 电平) / impact（章首 sub 落点电平）/ lift_bar（lab 的第二段起点小节）。
  2. MEL：旋律动机写成 (小节偏移, 拍, 时值拍, MIDI)；新建主题照 hook_a 的写法即可。
  3. main() 里的 SFX 时间点按本项目 timeline 的 seg-*/句序号写（示例来自 6 章 208s 成片）。
  4. mixdown() 的参考段（第 5 章 = 全编制段；末章 = 收尾段）与各轨 RMS 目标见文件内注释。

编曲/混音规范（与 references/07-finish.md §2.1 对应）:
  - 章节叙事：安静开场 → 逐章加层 → 最长章节内部有 分解/构建/落拍/抽空 → 最紧张章全编制 → 末章解决；
    避免 4 小节循环整片重复（旧版 LRA 仅 1.3 LU 的教训）。
  - 段间：riser 在章首前 2s 到达，章首 impact 落点；段落延伸到下一章起点，别在 1.2s 章间空隙里留白。
  - 分轨按参考段 RMS 定标（drums -16 / bass -18.5 / pad -21 / lead -21.5 / arp -23 / keys -21 dBFS），
    kick 侧链泵感（pad 0.50 / bass 0.45），合成 IR 混响 + 附点八分乒乓延迟，母带 30Hz 高通 + 软削波 + 2.5k 以上轻抬。
  - 输出自归一到 -19.0 LUFS（build_final.py 侧链前还会再归一一次），目标 LRA ≥ 4 LU。
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
import wave
from pathlib import Path

import numpy as np
import scipy.signal as sg

SR = 48000
BPM = 96.0
BEAT = 60.0 / BPM
BAR = BEAT * 4.0
TARGET_I = -19.0


def read_timeline(root: Path) -> dict:
    return json.loads((root / "timeline.json").read_text(encoding="utf-8"))


def midi(m):
    return 440.0 * 2.0 ** ((np.asarray(m, dtype=float) - 69.0) / 12.0)


# ================================================================ 和声字典
CH = {
    "Am":      dict(pad=[57, 60, 64, 69],          arp=[69, 72, 76, 81],          bass=33),
    "Am7":     dict(pad=[57, 60, 64, 67],          arp=[69, 72, 76, 79],          bass=33),
    "Am9":     dict(pad=[57, 60, 64, 67, 71],      arp=[69, 72, 76, 79, 83],      bass=33),
    "F":       dict(pad=[53, 57, 60, 65],          arp=[65, 69, 72, 77],          bass=29),
    "Fmaj7":   dict(pad=[53, 57, 60, 64, 69],      arp=[65, 69, 72, 76, 81],      bass=29),
    "Fmaj9":   dict(pad=[53, 57, 60, 64, 67, 72],  arp=[65, 69, 72, 76, 79],      bass=29),
    "C":       dict(pad=[48, 55, 60, 64, 67],      arp=[60, 64, 67, 72, 76],      bass=36),
    "Cadd9":   dict(pad=[48, 55, 60, 62, 64, 67],  arp=[60, 64, 67, 74, 76],      bass=36),
    "Cadd9hi": dict(pad=[55, 60, 62, 64, 67, 72],  arp=[60, 64, 67, 74, 76],      bass=36),
    "G":       dict(pad=[50, 55, 59, 62, 67],      arp=[67, 71, 74, 79],          bass=31),
    "G6":      dict(pad=[50, 55, 59, 62, 64],      arp=[67, 71, 74, 76, 79],      bass=31),
    "G/B":     dict(pad=[47, 50, 55, 59, 62, 67],  arp=[59, 62, 67, 71, 74],      bass=31),
    "Dm7":     dict(pad=[50, 53, 57, 60, 65],      arp=[62, 65, 69, 72, 77],      bass=38),
    "Dm9":     dict(pad=[50, 53, 57, 60, 64, 65],  arp=[62, 65, 69, 76, 77],      bass=38),
    "E7sus":   dict(pad=[52, 57, 59, 62, 64],      arp=[64, 69, 71, 74, 76],      bass=28),
    "E7":      dict(pad=[52, 56, 59, 62, 64],      arp=[64, 68, 71, 74, 76],      bass=28),
}

# ================================================================ 旋律动机
# 每项: (小节偏移, 拍, 时值拍, MIDI 音高)
MEL = {
    # --- c01 夜：A 小调五声（A C D E G），四和弦通用
    "night_a": [
        (0, 0.0, 0.75, 76), (0, 0.75, 0.25, 74), (0, 1.0, 0.5, 72), (0, 1.5, 1.0, 69), (0, 2.5, 0.5, 72), (0, 3.0, 1.0, 76),
        (1, 0.0, 0.75, 74), (1, 0.75, 0.25, 72), (1, 1.0, 0.5, 69), (1, 1.5, 1.5, 72), (1, 3.0, 0.5, 74),
    ],
    "night_b": [
        (0, 0.0, 0.5, 69), (0, 0.5, 0.5, 72), (0, 1.0, 0.75, 76), (0, 1.75, 0.25, 79), (0, 2.0, 1.0, 76), (0, 3.0, 0.5, 74), (0, 3.5, 0.5, 72),
        (1, 0.0, 1.0, 74), (1, 1.0, 0.5, 72), (1, 1.5, 0.5, 69), (1, 2.0, 2.0, 72),
    ],
    # --- c02 实验室：木槌上行音型（Fmaj7 → Cadd9）
    "lab_a": [
        (0, 0.0, 0.5, 72), (0, 0.5, 0.5, 76), (0, 1.0, 0.5, 79), (0, 1.5, 0.5, 76), (0, 2.0, 0.5, 72), (0, 2.5, 0.5, 76), (0, 3.0, 1.0, 79),
        (1, 0.0, 0.5, 76), (1, 0.5, 0.5, 79), (1, 1.0, 0.5, 84), (1, 1.5, 0.5, 79), (1, 2.0, 0.5, 76), (1, 2.5, 0.5, 72), (1, 3.0, 1.0, 74),
    ],
    # --- c04 科学段：电钢（Dm9 → Fmaj7 → Cadd9 → Am7）
    "sci": [
        (0, 0.0, 1.5, 69), (0, 1.5, 0.5, 72), (0, 2.0, 1.0, 76), (0, 3.0, 1.0, 74),
        (1, 0.0, 1.5, 72), (1, 1.5, 0.5, 69), (1, 2.0, 2.0, 65),
        (2, 0.0, 1.0, 76), (2, 1.0, 0.5, 74), (2, 1.5, 0.5, 72), (2, 2.0, 1.5, 67),
        (3, 0.0, 0.75, 69), (3, 0.75, 0.25, 72), (3, 1.0, 1.5, 76), (3, 2.5, 1.0, 72),
    ],
    # --- 主动机 A（Am F C G）
    "hook_a": [
        (0, 0.0, 0.75, 76), (0, 0.75, 0.25, 74), (0, 1.0, 0.5, 72), (0, 1.5, 0.5, 69), (0, 2.0, 0.75, 72), (0, 2.75, 0.25, 74), (0, 3.5, 0.5, 76),
        (1, 0.0, 1.0, 77), (1, 1.0, 0.5, 76), (1, 1.5, 0.5, 72), (1, 2.0, 0.75, 69), (1, 3.0, 0.5, 72), (1, 3.5, 0.5, 76),
        (2, 0.0, 0.75, 76), (2, 0.75, 0.25, 79), (2, 1.0, 0.5, 76), (2, 1.5, 0.5, 74), (2, 2.0, 0.75, 72), (2, 2.75, 0.25, 74), (2, 3.0, 1.0, 76),
        (3, 0.0, 0.75, 74), (3, 0.75, 0.25, 71), (3, 1.0, 0.5, 67), (3, 1.5, 0.5, 69), (3, 2.0, 1.5, 71),
    ],
    # --- 主动机 B（Am F C G）
    "hook_b": [
        (0, 0.0, 0.5, 69), (0, 0.5, 0.5, 72), (0, 1.0, 1.0, 76), (0, 2.0, 0.5, 74), (0, 2.5, 0.5, 72), (0, 3.0, 1.0, 69),
        (1, 0.0, 0.5, 72), (1, 0.5, 0.5, 76), (1, 1.0, 1.0, 77), (1, 2.0, 0.5, 76), (1, 2.5, 0.5, 72), (1, 3.0, 1.0, 69),
        (2, 0.0, 0.5, 67), (2, 0.5, 0.5, 72), (2, 1.0, 1.0, 76), (2, 2.0, 0.5, 79), (2, 2.5, 0.5, 76), (2, 3.0, 1.0, 72),
        (3, 0.0, 0.75, 74), (3, 0.75, 0.25, 71), (3, 1.0, 0.5, 67), (3, 1.5, 1.5, 71), (3, 3.0, 1.0, 74),
    ],
    # --- 主动机 C（Am F Dm7 E7）—— 每轮停在 G# 不解决，制造「差一点」
    "hook_c": [
        (0, 0.0, 0.5, 76), (0, 0.5, 0.25, 76), (0, 0.75, 0.25, 74), (0, 1.0, 0.75, 72), (0, 1.75, 0.25, 71), (0, 2.0, 0.5, 72), (0, 2.5, 0.5, 74), (0, 3.0, 0.75, 76),
        (1, 0.0, 0.75, 77), (1, 0.75, 0.25, 76), (1, 1.0, 0.5, 72), (1, 1.5, 0.5, 69), (1, 2.0, 1.0, 72), (1, 3.0, 0.5, 76), (1, 3.5, 0.5, 77),
        (2, 0.0, 0.75, 81), (2, 0.75, 0.25, 79), (2, 1.0, 0.5, 77), (2, 1.5, 0.5, 74), (2, 2.0, 0.75, 77), (2, 2.75, 0.25, 74), (2, 3.0, 1.0, 72),
        (3, 0.0, 0.5, 68), (3, 0.5, 0.5, 71), (3, 1.0, 0.5, 74), (3, 1.5, 0.5, 76), (3, 2.0, 0.75, 74), (3, 2.75, 0.25, 71), (3, 3.0, 1.0, 68),
    ],
    # --- 主动机 D（F C Dm7 E7）
    "hook_d": [
        (0, 0.0, 0.5, 69), (0, 0.5, 0.5, 72), (0, 1.0, 1.0, 77), (0, 2.0, 0.5, 76), (0, 2.5, 0.5, 74), (0, 3.0, 1.0, 72),
        (1, 0.0, 0.5, 76), (1, 0.5, 0.5, 79), (1, 1.0, 1.0, 76), (1, 2.0, 0.5, 74), (1, 2.5, 0.5, 72), (1, 3.0, 1.0, 67),
        (2, 0.0, 0.5, 72), (2, 0.5, 0.5, 74), (2, 1.0, 1.0, 77), (2, 2.0, 0.5, 81), (2, 2.5, 0.5, 77), (2, 3.0, 1.0, 74),
        (3, 0.0, 0.75, 76), (3, 0.75, 0.25, 74), (3, 1.0, 0.5, 71), (3, 1.5, 1.5, 68), (3, 3.0, 1.0, 71),
    ],
    # --- 收尾动机（Cadd9hi → G/B）
    "hope_a": [
        (0, 0.0, 1.0, 76), (0, 1.0, 0.5, 74), (0, 1.5, 0.5, 72), (0, 2.0, 1.0, 79), (0, 3.0, 1.0, 76),
        (1, 0.0, 1.0, 74), (1, 1.0, 0.5, 71), (1, 1.5, 0.5, 74), (1, 2.0, 2.0, 79),
    ],
    # --- 收尾动机（Am7 → Fmaj9）
    "hope_b": [
        (0, 0.0, 1.0, 72), (0, 1.0, 0.5, 74), (0, 1.5, 0.5, 76), (0, 2.0, 1.0, 79), (0, 3.0, 1.0, 76),
        (1, 0.0, 1.0, 77), (1, 1.0, 0.5, 76), (1, 1.5, 0.5, 74), (1, 2.0, 2.0, 72),
    ],
    # --- c05 末小节紧张句（E7）
    "tense": [
        (0, 0.0, 0.5, 76), (0, 0.5, 0.5, 74), (0, 1.0, 0.5, 71), (0, 1.5, 0.5, 68), (0, 2.0, 1.5, 71), (0, 3.5, 0.5, 68),
    ],
}

# ================================================================ 章节编曲配置
CHAPTER_CFG = [
    dict(style="night", air=1.0,
         prog=["Am9", "Fmaj7", "Cadd9", "G6"],
         leads=[
             dict(bar=1, mel="night_a", inst="ep", gain=0.78, pan=-0.15),
             dict(bar=3, mel="night_b", inst="ep", gain=0.78, pan=-0.15),
             dict(bar=5, mel="night_a", inst="ep", gain=0.80, pan=-0.15),
             dict(bar=7, mel="night_b", inst="ep", gain=0.80, pan=-0.15),
             dict(bar=9, mel="night_a", inst="ep", gain=0.80, pan=-0.15, dbl=True),
             dict(bar=11, mel="night_a", inst="ep", gain=0.72, pan=-0.15),
         ],
         riser_in=(0.0, 0.0), impact=0.0, fill_end=0.0),
    dict(style="lab",
         prog=["Fmaj7", "Cadd9", "Dm7", "Am7"],
         prog_b=["Fmaj7", "Cadd9", "E7sus", "Am7"],
         lift_bar=11,
         leads=[dict(bar=12, mel="lab_a", inst="mallet", gain=0.55, pan=0.2)],
         riser_in=(2.0, 0.55), impact=0.45),
    dict(style="groove", bright_bar=8,
         prog=["Am", "F", "C", "G", "Am", "F", "Dm7", "E7", "Am", "F", "C", "G"],
         leads=[
             dict(bar=4, mel="hook_a", inst="lead", gain=0.58, pan=0.0),
             dict(bar=8, mel="hook_a", inst="lead", gain=0.42, pan=-0.12, dbl=True),
         ],
         riser_in=(2.0, 0.5), impact=0.7),
    dict(style="build",
         progs=[(0, 8, ["Dm9", "Fmaj7", "Cadd9", "Am7"]),
                (8, 12, ["Fmaj7", "Cadd9", "Dm7", "E7sus"]),
                (12, 16, ["Am", "F", "C", "G"]),
                (16, 20, ["F", "C", "Dm7", "E7"])],
         leads=[
             dict(bar=0, mel="sci", inst="ep", gain=0.82, pan=-0.1),
             dict(bar=4, mel="sci", inst="ep", gain=0.72, pan=-0.1),
             dict(bar=12, mel="hook_b", inst="lead", gain=0.55, pan=0.0),
             dict(bar=16, mel="hook_d", inst="lead", gain=0.58, pan=0.0, dbl=True),
         ],
         riser_in=(2.2, 0.5), impact=0.55),
    dict(style="drive",
         prog=["Am", "F", "Dm7", "E7", "Am", "F", "Dm7", "E7", "Am", "F", "E7", "E7"],
         leads=[
             dict(bar=0, mel="hook_c", inst="lead", gain=0.60, pan=0.0),
             dict(bar=4, mel="hook_c", inst="lead", gain=0.60, pan=0.0, dbl=True),
             dict(bar=8, mel="hook_c", inst="lead", gain=0.56, pan=0.0, nbars=2, dbl=True),
             dict(bar=10, mel="tense", inst="lead", gain=0.55, pan=0.0, nbars=1, dbl=True),
         ],
         riser_in=(2.4, 0.72), impact=0.8),
    dict(style="resolve", air=0.8, final_bells=True,
         prog=["Cadd9hi", "G/B", "Am7", "Fmaj9", "Cadd9hi", "G/B", "Am7", "Fmaj9",
               "Cadd9hi", "G/B", "Fmaj9", "Cadd9hi"],
         leads=[
             dict(bar=0, mel="hope_a", inst="ep", gain=0.82, pan=-0.15, dbl=True),
             dict(bar=2, mel="hope_b", inst="ep", gain=0.82, pan=-0.15, dbl=True),
             dict(bar=4, mel="hope_a", inst="ep", gain=0.82, pan=-0.15, dbl=True),
             dict(bar=6, mel="hope_b", inst="ep", gain=0.82, pan=-0.15, dbl=True),
             dict(bar=8, mel="hope_a", inst="ep", gain=0.78, pan=-0.15, dbl=True),
             dict(bar=10, mel="hope_b", inst="ep", gain=0.74, pan=-0.15, dbl=True),
         ],
         riser_in=(2.4, 0.6), impact=0.95),
]

# ================================================================ 基础工具
def _asr(n: int, attack: float, release: float) -> np.ndarray:
    env = np.ones(n)
    a = min(n, max(1, int(attack * SR)))
    env[:a] = np.sin(np.linspace(0, np.pi / 2, a)) ** 2
    r = min(n, max(1, int(release * SR)))
    env[-r:] *= np.cos(np.linspace(0, np.pi / 2, r)) ** 1.5
    return env


def _bp(x, lo, hi, order=2):
    return sg.sosfilt(sg.butter(order, [lo, hi], "bp", fs=SR, output="sos"), x)


def _hp(x, f, order=2):
    return sg.sosfilt(sg.butter(order, f, "hp", fs=SR, output="sos"), x)


def _lp(x, f, order=2):
    return sg.sosfilt(sg.butter(order, f, "lp", fs=SR, output="sos"), x)


def rms_db(x) -> float:
    if x.size == 0:
        return -120.0
    return float(20.0 * np.log10(max(1e-9, float(np.sqrt(np.mean(np.asarray(x) ** 2))))))


# ---------------------------------------------------------------- 乐器
def i_pad(notes, dur, bright=1.0, attack=0.4, release=0.7, detune=0.0045, gain=1.0):
    """去谐锯齿叠加和弦（加性合成，自带带限）；L/R 反向失谐 + 慢 LFO 微动。"""
    n = int((dur + release) * SR)
    t = np.arange(n) / SR
    out = np.zeros((n, 2))
    for idx, m in enumerate(notes):
        f = float(midi(m))
        nh = int(max(2, min(10, 3600.0 * bright / f)))
        for ch in (0, 1):
            det = 1.0 + detune * (1.0 if ch else -1.0)
            ph = 2.0 * np.pi * f * det * t + idx * 0.7 + ch * 0.5
            s = np.zeros(n)
            for k in range(1, nh + 1):
                s += np.sin(k * ph) * (1.0 / k) * (1.0 if k <= 2 else 0.7)
            out[:, ch] += s * (1.0 + 0.06 * np.sin(2.0 * np.pi * (0.11 + 0.03 * idx) * t + idx))
    return out * _asr(n, attack, release)[:, None] * (gain / max(1, len(notes)))


def i_bass(f, dur, bright=0.55, drive=1.5, attack=0.008, release=0.05):
    n = int((dur + release) * SR)
    t = np.arange(n) / SR
    ph = 2.0 * np.pi * f * t
    nh = int(max(1, min(6, 900.0 * bright / f)))
    saw = np.zeros(n)
    for k in range(2, nh + 2):
        saw += np.sin(k * ph) / k
    x = np.sin(ph) + 0.55 * bright * saw
    x = np.tanh(x * drive) / np.tanh(drive)
    env = np.ones(n)
    a = min(n, max(1, int(attack * SR)))
    env[:a] = np.linspace(0, 1, a) ** 0.7
    env *= 0.72 + 0.28 * np.exp(-t / 0.35)
    r = min(n, max(1, int(release * SR)))
    env[-r:] *= np.linspace(1, 0, r)
    return x * env


def i_pluck(f, dur=0.5, decay=0.14, bright=1.0):
    n = int(dur * SR)
    t = np.arange(n) / SR
    ph = 2.0 * np.pi * f * t
    nh = int(max(2, min(12, 2600.0 * bright / f)))
    x = np.zeros(n)
    for k in range(1, nh + 1):
        x += np.sin(k * ph) * (1.0 / k) * np.exp(-t * (1.0 + 0.75 * k) / (decay * 6.0))
    a = min(n, max(1, int(0.004 * SR)))
    x[:a] *= np.linspace(0, 1, a)
    r = min(n, max(1, int(0.03 * SR)))
    x[-r:] *= np.linspace(1, 0, r)
    return x


def i_mallet(f, dur=0.6, decay=0.26, bright=1.0):
    """木槌：基频 + 近 4 倍与 10 倍非谐泛音（马林巴质感）。"""
    n = int(dur * SR)
    t = np.arange(n) / SR
    x = np.sin(2.0 * np.pi * f * t) * np.exp(-t / decay)
    x += 0.32 * bright * np.sin(2.0 * np.pi * f * 3.98 * t) * np.exp(-t / (decay * 0.22))
    x += 0.10 * bright * np.sin(2.0 * np.pi * f * 9.9 * t) * np.exp(-t / (decay * 0.08))
    a = min(n, max(1, int(0.003 * SR)))
    x[:a] *= np.linspace(0, 1, a)
    return x


def i_epiano(f, dur=2.0, decay=1.05, bright=0.75):
    """FM 电钢（Rhodes 风）：调制比 3，指数衰减，轻颤音。"""
    n = int(dur * SR)
    t = np.arange(n) / SR
    idx = (1.1 * bright) * np.exp(-t / (0.28 * decay + 0.05)) + 0.18
    x = np.sin(2.0 * np.pi * f * t + idx * np.sin(2.0 * np.pi * f * 3.0 * t + 0.3)) * np.exp(-t / decay)
    x += 0.25 * np.sin(2.0 * np.pi * f * t) * np.exp(-t / (decay * 0.8))
    x *= 1.0 + 0.05 * np.sin(2.0 * np.pi * 4.6 * t)
    a = min(n, max(1, int(0.004 * SR)))
    x[:a] *= np.linspace(0, 1, a)
    r = min(n, max(1, int(0.08 * SR)))
    x[-r:] *= np.linspace(1, 0, r)
    return x


def i_bell(f, dur=2.4, decay=0.95, bright=1.0):
    n = int(dur * SR)
    t = np.arange(n) / SR
    x = np.sin(2.0 * np.pi * f * t + (1.3 * bright) * np.exp(-t / (0.12 * decay)) * np.sin(2.0 * np.pi * f * 3.5 * t))
    x = x * np.exp(-t / decay) + 0.2 * np.sin(2.0 * np.pi * f * 2.0 * t) * np.exp(-t / (decay * 0.5))
    a = min(n, max(1, int(0.003 * SR)))
    x[:a] *= np.linspace(0, 1, a)
    return x


def i_lead(f, dur, bright=0.85, det=0.005, vib=1.0):
    """主旋律：双振荡器去谐锯齿 + 延迟颤音，立体声。"""
    rel = 0.09
    n = int((dur + rel) * SR)
    t = np.arange(n) / SR
    vdepth = 0.0035 * vib * np.minimum(1.0, np.maximum(0.0, (t - 0.12) / 0.25))
    fv = f * (1.0 + vdepth * np.sin(2.0 * np.pi * 5.2 * t))
    ph = 2.0 * np.pi * np.cumsum(fv) / SR
    nh = int(max(3, min(10, 3400.0 * bright / f)))
    out = np.zeros((n, 2))
    for ch, dd in ((0, 1.0 - det), (1, 1.0 + det)):
        x = np.zeros(n)
        p = ph * dd
        for k in range(1, nh + 1):
            x += np.sin(k * p) * (1.0 / k) * (1.0 if k <= 3 else 0.65)
        out[:, ch] = x
    env = np.ones(n)
    a = min(n, max(1, int(0.015 * SR)))
    env[:a] = np.linspace(0, 1, a) ** 0.8
    env[a:] = 0.86 + 0.14 * np.exp(-(t[a:] - t[a]) / 0.4)
    r = min(n, max(1, int(rel * SR)))
    env[-r:] *= np.linspace(1, 0, r) ** 1.3
    return out * env[:, None] * 0.5


# ---------------------------------------------------------------- 打击乐（噪声缓存）
_NB: dict = {}
_NOISE_SEED = {"n0": 21, "n1": 22, "n2": 23, "n3": 24, "n4": 25, "n5": 26}


def _noise(tag, n):
    if tag not in _NB or _NB[tag].shape[0] < n:
        rng = np.random.default_rng(_NOISE_SEED[tag])
        _NB[tag] = rng.standard_normal(max(n, SR * 2))
    return _NB[tag][:n]


def d_kick(f0=47.0, f1=150.0, sweep=0.032, decay=0.20, click=0.3, level=1.0):
    n = int(0.42 * SR)
    t = np.arange(n) / SR
    f = f0 + (f1 - f0) * np.exp(-t / sweep)
    x = np.sin(2.0 * np.pi * np.cumsum(f) / SR) * np.exp(-t / decay)
    ck = _hp(_noise("n0", n) * np.exp(-t / 0.0025), 1800.0)
    x = np.tanh((x + click * ck * 0.5) * 1.6) / np.tanh(1.6)
    a = min(n, max(1, int(0.002 * SR)))
    x[:a] *= np.linspace(0, 1, a)
    return x * level


def d_snare(level=1.0, decay=0.13, tone=188.0, bright=1.0):
    n = int(0.34 * SR)
    t = np.arange(n) / SR
    nz = _bp(_noise("n1", n) * np.exp(-t / decay), 1400.0, 7500.0)
    body = np.sin(2.0 * np.pi * tone * t) * np.exp(-t / 0.06) + 0.4 * np.sin(2.0 * np.pi * tone * 1.7 * t) * np.exp(-t / 0.045)
    x = nz * bright * 0.9 + body * 0.5
    a = min(n, max(1, int(0.0015 * SR)))
    x[:a] *= np.linspace(0, 1, a)
    return x * level


def d_clap(level=1.0):
    n = int(0.30 * SR)
    t = np.arange(n) / SR
    env = np.zeros(n)
    for dt, g in ((0.0, 0.8), (0.011, 0.9), (0.022, 1.0)):
        m = t >= dt
        env[m] += g * np.exp(-(t[m] - dt) / 0.012)
    m = t >= 0.032
    env[m] += 0.55 * np.exp(-(t[m] - 0.032) / 0.09)
    x = _bp(_noise("n2", n) * env, 950.0, 3600.0)
    return x * 0.8 * level


def d_hat(decay=0.032, level=1.0):
    n = int(max(0.06, decay * 6) * SR)
    t = np.arange(n) / SR
    x = _hp(_noise("n3", n) * np.exp(-t / decay), 7000.0, order=3)
    a = min(n, max(1, int(0.001 * SR)))
    x[:a] *= np.linspace(0, 1, a)
    return x * level


def d_shaker(level=1.0, decay=0.045):
    n = int(0.12 * SR)
    t = np.arange(n) / SR
    env = np.minimum(1.0, t / 0.012) * np.exp(-np.maximum(0.0, t - 0.012) / decay)
    x = _bp(_noise("n4", n) * env, 4200.0, 10500.0)
    return x * level


def d_rim(level=1.0):
    n = int(0.09 * SR)
    t = np.arange(n) / SR
    x = np.sin(2.0 * np.pi * 430.0 * t) * np.exp(-t / 0.014) * 0.6 + _noise("n5", n) * np.exp(-t / 0.008) * 0.5
    x = _hp(x, 1200.0)
    return x * level


def d_tom(f0=150.0, f1=78.0, decay=0.22, level=1.0):
    n = int(0.5 * SR)
    t = np.arange(n) / SR
    f = f1 + (f0 - f1) * np.exp(-t / 0.06)
    x = np.sin(2.0 * np.pi * np.cumsum(f) / SR) * np.exp(-t / decay)
    return np.tanh(x * 1.3) * level


# ---------------------------------------------------------------- 转场 / 铺底音效
def fx_riser(dur, seed=5):
    """上扫 riser：噪声分段带通交叉淡化 + 上扫正弦，末尾 12ms 切断。"""
    n = max(8, int(dur * SR))
    t = np.arange(n) / SR
    u = t / max(1e-6, dur)
    rng = np.random.default_rng(seed)
    nz = rng.standard_normal(n)
    centers = np.geomspace(300.0, 7000.0, 7)
    wet = np.zeros(n)
    for i, c in enumerate(centers):
        lo, hi = c / 1.7, min(SR * 0.45, c * 1.7)
        band = _bp(nz, lo, hi)
        cu = i / (len(centers) - 1)
        wet += band * np.exp(-((u - cu) ** 2) / (2.0 * 0.22 ** 2))
    wet *= 0.7 * (u ** 2.2)
    fr = 220.0 * (1400.0 / 220.0) ** (u ** 1.3)
    sw = np.sin(2.0 * np.pi * np.cumsum(fr) / SR) * 0.33 * (u ** 1.6) * (0.7 + 0.3 * np.sin(2.0 * np.pi * 6.0 * t))
    x = wet + sw
    k = min(n, int(0.012 * SR))
    x[-k:] *= np.linspace(1, 0, k)
    return x / max(1e-9, float(np.max(np.abs(x))))


def fx_impact():
    """章节落点 sub impact：低频下扫 + 短噪声冲击。"""
    n = int(1.6 * SR)
    t = np.arange(n) / SR
    f = 34.0 + 46.0 * np.exp(-t / 0.09)
    x = np.sin(2.0 * np.pi * np.cumsum(f) / SR) * np.exp(-t / 0.42)
    nz = _lp(_noise("n1", n) * np.exp(-t / 0.12), 800.0)
    x = np.tanh((x + 0.25 * nz) * 1.2)
    return x / max(1e-9, float(np.max(np.abs(x))))


def air_bed(dur, seed=40):
    """黑胶/磁带底噪：低通噪声 + 极慢幅度漂移。"""
    n = int(dur * SR)
    rng = np.random.default_rng(seed)
    nz = _lp(_hp(rng.standard_normal(n), 150.0), 3200.0)
    t = np.arange(n) / SR
    nz *= 1.0 + 0.25 * np.sin(2.0 * np.pi * 0.13 * t + 1.1) + 0.1 * np.sin(2.0 * np.pi * 0.37 * t)
    a = min(n, max(1, int(0.6 * SR)))
    nz[:a] *= np.linspace(0, 1, a)
    return nz


# ================================================================ 轨道容器
class Tracks:
    BUSES = ("pad", "bass", "drums", "arp", "lead", "keys", "aux", "fx", "air")

    def __init__(self, dur: float, chapters: list):
        self.n = int(round(dur * SR)) + 1
        self.dur = dur
        self.chapters = chapters
        self.buses = {k: np.zeros((self.n, 2), dtype=np.float64) for k in self.BUSES}
        self.kicks: list = []

    def put(self, bus, t, sig, gain=1.0, pan=0.0):
        if t < 0.0 or t >= self.dur:
            return
        i = int(round(t * SR))
        buf = self.buses[bus]
        j = min(self.n, i + sig.shape[0])
        if j <= i:
            return
        if sig.ndim == 1:
            gl = np.cos((pan + 1.0) * np.pi / 4.0)
            gr = np.sin((pan + 1.0) * np.pi / 4.0)
            s = sig[: j - i] * gain
            buf[i:j, 0] += s * gl
            buf[i:j, 1] += s * gr
        else:
            buf[i:j] += sig[: j - i] * gain


def norm_bus(T: Tracks, bus: str, t0: float, t1: float, target_db: float):
    i0, i1 = int(t0 * SR), min(T.n, int(t1 * SR))
    cur = rms_db(T.buses[bus][i0:i1])
    if cur < -110.0:
        print(f"[bgm] 跳过空轨 {bus}")
        return
    T.buses[bus] *= 10.0 ** ((target_db - cur) / 20.0)


def put_mel(T, bus, inst, t_s, bar0, notes, gain=1.0, pan=0.0, transpose=0, tail=0.0,
            t_max=None, nbars=None, **kw):
    end_bar = (bar0 + nbars) if nbars else 10 ** 9
    for (bar, beat, db, m) in notes:
        if bar0 + bar >= end_bar:
            continue
        t = t_s + (bar0 + bar) * BAR + beat * BEAT
        if t_max is not None and t >= t_max:
            continue
        if t < 0.0 or t >= T.dur - 0.02:
            continue
        T.put(bus, t, inst(float(midi(m + transpose)), db * BEAT + tail, **kw), gain, pan)


def lay_leads(T, s, e, cfg):
    for L in cfg.get("leads", []):
        notes = MEL[L["mel"]]
        inst = L.get("inst", "lead")
        kw = dict(gain=L.get("gain", 0.8), pan=L.get("pan", 0.0), transpose=L.get("tr", 0),
                  t_max=e - 0.02, nbars=L.get("nbars"))
        if inst == "lead":
            put_mel(T, "lead", i_lead, s, L["bar"], notes, tail=0.06, bright=1.05, det=0.005, **kw)
        elif inst == "ep":
            put_mel(T, "keys", i_epiano, s, L["bar"], notes, tail=0.55, decay=1.05, bright=0.75, **kw)
        elif inst == "mallet":
            put_mel(T, "arp", i_mallet, s, L["bar"], notes, tail=0.05, decay=0.24, bright=1.0, **kw)
        if L.get("dbl"):
            put_mel(T, "keys", i_bell, s, L["bar"], notes, tail=0.8, decay=0.85, bright=0.9,
                    gain=L.get("gain", 0.8) * 0.30, pan=0.25 - L.get("pan", 0.0), transpose=L.get("tr", 0) + 12,
                    t_max=e - 0.02, nbars=L.get("nbars"))


# ================================================================ 通用小节型（groove 骨架）
def groove_bar(T, t0, t_end, ch, *, kick_pat=((0, 1.0), (1.5, 0.72), (2, 0.95), (3.25, 0.68)), kick_v=0.74,
               snare_pat=((1.0, 0.95), (3.0, 1.0)), snare_v=0.36, clap_v=0.24, hat_v=0.2,
               openhat=True, shaker=True, bass_pat=None, bass_v=0.70,
               arp_pat=None, arp_step=0.25, arp_v=0.46):
    lim = t_end - 0.02

    def P(bus, t, sig, gain=1.0, pan=0.0):
        if t < lim:
            T.put(bus, t, sig, gain, pan)

    for beat, v in kick_pat:
        t = t0 + beat * BEAT
        if t < lim:
            T.put("drums", t, d_kick(), kick_v * v)
            T.kicks.append(t)
    for beat, v in snare_pat:
        P("drums", t0 + beat * BEAT, d_snare(), snare_v * v, pan=0.05)
        P("drums", t0 + beat * BEAT, d_clap(), clap_v * v, pan=-0.12)
    if openhat:
        for beat in (0.5, 1.5, 2.5, 3.5):
            P("drums", t0 + beat * BEAT, d_hat(0.15), hat_v * 0.95, pan=0.28)
    for i in range(16):
        v = 1.0 if i % 4 == 0 else (0.65 if i % 2 == 0 else 0.4)
        P("drums", t0 + i * BEAT * 0.25, d_hat(0.024), hat_v * v, pan=-0.3 if i % 2 else 0.3)
        if shaker:
            P("drums", t0 + i * BEAT * 0.25, d_shaker(), (0.075 if i % 2 else 0.11) * (hat_v / 0.2), pan=0.42)
    f = float(midi(ch["bass"]))
    if bass_pat is None:
        bass_pat = ((0, 0.5, 1.0, 0.70), (0.75, 0.4, 1.0, 0.52), (1.5, 0.55, 1.5, 0.60),
                    (2.0, 0.5, 1.0, 0.66), (2.5, 0.35, 2.0, 0.40), (3.25, 0.3, 1.0, 0.52), (3.75, 0.25, 1.5, 0.40))
    for beat, dd, mult, v in bass_pat:
        P("bass", t0 + beat * BEAT, i_bass(f * mult, dd, bright=0.5), bass_v * v)
    arp = ch["arp"]
    if arp_pat is None:
        arp_pat = [0, 2, 1, 3, 2, 1, 3, 2, 0, 2, 1, 3, 2, 3, 1, 2]
    for i, ix in enumerate(arp_pat):
        P("arp", t0 + i * BEAT * arp_step, i_pluck(float(midi(arp[ix % len(arp)])), 0.42, decay=0.12, bright=1.15),
          arp_v * (1.05 if i % 4 == 0 else 0.78), pan=-0.25 if i % 2 else 0.25)


# ================================================================ 六种章节编曲型
def style_night(T, s, e, cfg):
    nbars = int(np.ceil((e - s) / BAR))
    for b in range(nbars):
        t0 = s + b * BAR
        if e - t0 < 0.12:
            break
        dur = min(BAR, e - t0)
        ch = CH[cfg["prog"][b % len(cfg["prog"])]]
        bright = 0.7 + 0.3 * min(1.0, b / 8.0)
        T.put("pad", t0, i_pad(ch["pad"], dur, bright=bright, attack=0.5, release=0.8), 0.52)
        for q in range(4):  # 时钟滴答
            t = t0 + q * BEAT
            if t < e - 0.05:
                T.put("aux", t, d_rim(), 0.030 if q % 2 else 0.042, pan=-0.3 if q % 2 else 0.3)
        f = float(midi(ch["bass"]))
        if b >= 2:
            T.put("bass", t0, i_bass(f, min(1.1, dur * 0.5), bright=0.0, drive=0.9), 0.40)
        if b >= 4:
            T.put("bass", t0, i_bass(f, 0.85, bright=0.35, drive=1.1), 0.32)
            T.put("bass", t0 + 2.5 * BEAT, i_bass(f, 0.5, bright=0.3, drive=1.0), 0.23)
        if b >= 8:
            for i in range(8):
                t = t0 + i * BEAT * 0.5
                if t < e - 0.05:
                    T.put("drums", t, d_shaker(), 0.10 if i % 2 else 0.16, pan=0.35)


def style_lab(T, s, e, cfg):
    nbars = int(np.ceil((e - s) / BAR))
    lift = cfg.get("lift_bar", 12)
    for b in range(nbars):
        t0 = s + b * BAR
        if e - t0 < 0.12:
            break
        dur = min(BAR, e - t0)
        full = b >= lift
        prog = cfg["prog_b"] if full else cfg["prog"]
        ch = CH[prog[b % len(prog)]]
        lim = e - 0.02

        def P(bus, t, sig, gain=1.0, pan=0.0, _lim=lim):
            if t < _lim:
                T.put(bus, t, sig, gain, pan)

        T.put("pad", t0, i_pad(ch["pad"], dur, bright=0.62 + 0.35 * full, attack=0.22, release=0.55), 1.0)
        arp = ch["arp"]
        if full:
            pat, step = [0, 2, 1, 3, 2, 1, 3, 2, 0, 2, 1, 3, 2, 3, 1, 2], 0.25
        else:
            pat, step = [0, 2, 1, 3, 2, 3, 1, 2], 0.5
        for i, ix in enumerate(pat):
            acc = 1.0 if i % (4 if not full else 8) == 0 else 0.7
            P("arp", t0 + i * BEAT * step, i_mallet(float(midi(arp[ix % len(arp)])), 0.55, decay=0.20, bright=0.9),
              0.6 * acc, pan=(-0.28 if i % 2 else 0.28))
        f = float(midi(ch["bass"]))
        if not full:
            P("bass", t0, i_bass(f, 0.9, bright=0.4), 0.62)
            P("bass", t0 + 2.0 * BEAT, i_bass(f, 0.5, bright=0.35), 0.48)
            P("bass", t0 + 3.0 * BEAT, i_bass(f * 1.5, 0.38, bright=0.3), 0.36)
            for beat, v in ((0.0, 0.9), (2.5, 0.6)):
                t = t0 + beat * BEAT
                if t < lim:
                    P("drums", t, d_kick(decay=0.18), 0.62 * v)
                    T.kicks.append(t)
            for beat in (1.0, 3.0):
                P("drums", t0 + beat * BEAT, d_rim(), 0.32, pan=0.22)
            for i in range(8):
                P("drums", t0 + i * BEAT * 0.5, d_hat(0.028), 0.15 if i % 2 else 0.09, pan=-0.25)
        else:
            for i in range(16):
                v = 1.0 if i % 4 == 0 else (0.7 if i % 2 == 0 else 0.42)
                P("drums", t0 + i * BEAT * 0.25, d_hat(0.026), 0.22 * v, pan=(-0.3 if i % 2 else 0.3))
            kick_pat = ((0, 1.0), (1, 0.84), (2, 0.94), (3, 0.84))
            bass_pat = ((0, 0.24, 1.0, 0.62), (0.5, 0.24, 1.5, 0.46), (1.0, 0.24, 1.0, 0.60), (1.5, 0.24, 1.5, 0.46),
                        (2.0, 0.24, 1.0, 0.62), (2.5, 0.24, 1.5, 0.46), (3.0, 0.24, 1.0, 0.60), (3.5, 0.24, 1.5, 0.46))
            groove_bar(T, t0, min(e, t0 + BAR), ch, kick_pat=kick_pat, kick_v=0.68, snare_v=0.40, clap_v=0.20,
                       hat_v=0.0, openhat=False, shaker=False, bass_pat=bass_pat, bass_v=0.66,
                       arp_pat=[0, 2, 1, 3, 2, 1, 3, 2], arp_step=0.5, arp_v=0.0)


def style_groove(T, s, e, cfg):
    nbars = int(np.ceil((e - s) / BAR))
    for b in range(nbars):
        t0 = s + b * BAR
        if e - t0 < 0.12:
            break
        dur = min(BAR, e - t0)
        ch = CH[cfg["prog"][b % len(cfg["prog"])]]
        late = b >= cfg.get("bright_bar", 8)
        T.put("pad", t0, i_pad(ch["pad"], dur, bright=0.75 + 0.3 * late, attack=0.18, release=0.5, gain=0.9), 1.0)
        groove_bar(T, t0, min(e, t0 + BAR), ch, arp_v=0.54 if late else 0.46, kick_v=0.74)


def style_build(T, s, e, cfg):
    nbars = int(np.ceil((e - s) / BAR))
    progs = cfg["progs"]

    def chord_at(b):
        for b0, b1, pr in progs:
            if b0 <= b < b1:
                return pr[(b - b0) % len(pr)]
        return progs[-1][2][-1]

    for b in range(nbars):
        t0 = s + b * BAR
        if e - t0 < 0.12:
            break
        dur = min(BAR, e - t0)
        ch = CH[chord_at(b)]
        phase = 0 if b < 4 else 1 if b < 8 else 2 if b < 12 else 3 if b < 16 else 4
        bright = (0.55, 0.62, 0.78, 0.95, 0.88)[phase]
        attack = 0.32 if phase == 0 else 0.2
        lim = e - 0.02

        def P(bus, t, sig, gain=1.0, pan=0.0, _lim=lim):
            if t < _lim:
                T.put(bus, t, sig, gain, pan)

        pad_g = (0.58, 0.72, 0.86, 0.92, 0.78)[phase]
        T.put("pad", t0, i_pad(ch["pad"], dur, bright=bright, attack=attack, release=0.5, gain=pad_g), 1.0)
        f = float(midi(ch["bass"]))
        arp = ch["arp"]
        if phase == 0:
            P("bass", t0, i_bass(f, 1.2, bright=0.0, drive=0.9), 0.50)
            for beat in (0.0, 2.5):
                P("arp", t0 + beat * BEAT, i_mallet(float(midi(arp[(b * 2 + int(beat)) % len(arp)])), 0.7, decay=0.3, bright=0.8),
                  0.42, pan=0.25 if beat else -0.25)
        elif phase == 1:
            P("bass", t0, i_bass(f, 0.9, bright=0.35), 0.60)
            P("bass", t0 + 2.0 * BEAT, i_bass(f, 0.5, bright=0.3), 0.46)
            for beat, v in ((0.0, 0.85), (2.5, 0.55)):
                t = t0 + beat * BEAT
                if t < lim:
                    P("drums", t, d_kick(decay=0.18), 0.6 * v)
                    T.kicks.append(t)
            for beat in (1.0, 3.0):
                P("drums", t0 + beat * BEAT, d_rim(), 0.30, pan=0.2)
            for i in range(8):
                P("drums", t0 + i * BEAT * 0.5, d_hat(0.028), 0.14 if i % 2 else 0.085, pan=-0.25)
            for i in range(8):
                P("arp", t0 + i * BEAT * 0.5, i_mallet(float(midi(arp[[0, 2, 1, 3, 2, 3, 1, 2][i] % len(arp)])), 0.5, decay=0.2, bright=0.9),
                  0.50 if i % 2 == 0 else 0.38, pan=0.28 if i % 2 else -0.28)
        elif phase == 2:
            for beat, v in ((0, 1.0), (1, 0.8), (2, 0.9), (3, 0.8)):
                t = t0 + beat * BEAT
                if t < lim:
                    P("drums", t, d_kick(), 0.66 * v)
                    T.kicks.append(t)
            for i in range(16):
                P("drums", t0 + i * BEAT * 0.25, d_hat(0.026), 0.17 * (1.0 if i % 4 == 0 else 0.6), pan=-0.28 if i % 2 else 0.28)
            if b % 2 == 1:
                P("drums", t0 + BEAT, d_snare(), 0.34)
                P("drums", t0 + 3 * BEAT, d_snare(), 0.36)
            for i in range(8):
                P("bass", t0 + i * BEAT * 0.5, i_bass(f if i % 2 == 0 else f * 1.5, 0.24, bright=0.45), 0.55 if i % 2 == 0 else 0.42)
            apat = [0, 2, 1, 3, 2, 1, 3, 2, 0, 2, 1, 3, 2, 3, 1, 2]
            for i in range(16):
                P("arp", t0 + i * BEAT * 0.25, i_pluck(float(midi(arp[apat[i] % len(arp)])), 0.4, decay=0.11, bright=0.85),
                  0.44 if i % 4 == 0 else 0.32, pan=-0.25 if i % 2 else 0.25)
        elif phase == 3:
            groove_bar(T, t0, min(e, t0 + BAR), ch, kick_v=0.76, snare_v=0.40, clap_v=0.26,
                       hat_v=0.23, arp_v=0.50, bass_v=0.72)
        else:
            P("bass", t0, i_bass(f, 1.4, bright=0.0, drive=0.9), 0.55)
            P("arp", t0, i_mallet(float(midi(arp[0])), 1.2, decay=0.6, bright=0.8), 0.40, pan=0.2)
            P("arp", t0 + 2 * BEAT, i_mallet(float(midi(arp[2])), 1.2, decay=0.6, bright=0.8), 0.40, pan=-0.2)


def style_drive(T, s, e, cfg):
    nbars = int(np.ceil((e - s) / BAR))
    drive_kick = ((0, 1.0), (1, 0.88), (2, 1.0), (2.75, 0.66), (3.5, 0.55))
    drive_bass = ((0, 0.24, 1.0, 0.72), (0.5, 0.24, 1.0, 0.64), (1.0, 0.24, 2.0, 0.58), (1.5, 0.24, 1.0, 0.68),
                  (2.0, 0.24, 1.0, 0.72), (2.5, 0.24, 2.0, 0.58), (3.0, 0.24, 1.0, 0.66), (3.5, 0.24, 1.5, 0.54))
    arp_pat = [0, 1, 2, 3, 2, 1, 0, 1, 2, 3, 2, 1, 2, 3, 2, 1]
    for b in range(nbars):
        t0 = s + b * BAR
        if e - t0 < 0.12:
            break
        dur = min(BAR, e - t0)
        ch = CH[cfg["prog"][b % len(cfg["prog"])]]
        last = b >= nbars - 1
        T.put("pad", t0, i_pad(ch["pad"], dur, bright=1.0, attack=0.15, release=0.3 if last else 0.5, gain=0.95), 1.0)
        if not last:
            groove_bar(T, t0, min(e, t0 + BAR), ch, kick_pat=drive_kick, kick_v=0.78, snare_v=0.42, clap_v=0.28,
                       hat_v=0.24, bass_pat=drive_bass, bass_v=0.74, arp_pat=arp_pat, arp_v=0.50)
            if b >= 6:  # 高八度 E5 长音：把张力顶到顶
                T.put("pad", t0, i_pad([76, 76], BAR, bright=0.55, attack=0.5, release=0.5, gain=0.22), 1.0)
        else:
            groove_bar(T, t0, t0 + 2 * BEAT, ch, kick_pat=((0, 1.0), (1, 0.9)), kick_v=0.78, snare_pat=(),
                       clap_v=0.0, hat_v=0.20, bass_pat=((0, 0.24, 1.0, 0.70), (0.5, 0.24, 1.0, 0.64),
                                                         (1.0, 0.24, 2.0, 0.58), (1.5, 0.24, 1.0, 0.68)),
                       arp_pat=[0, 1, 2, 3, 2, 1, 0, 1], arp_v=0.50)
            for i in range(8):
                t = t0 + 2 * BEAT + i * BEAT * 0.25
                if t < e - 0.02:
                    T.put("drums", t, d_snare(decay=0.09), 0.20 + 0.035 * i, pan=-0.1 + 0.03 * i)
            for i, f0 in enumerate((210, 170, 130, 100)):
                t = t0 + 2 * BEAT + (4 + i) * BEAT * 0.25
                if t < e - 0.02:
                    T.put("drums", t, d_tom(f0=f0 * 1.5, f1=f0 * 0.55, decay=0.2), 0.44, pan=0.3 - 0.2 * i)


def style_resolve(T, s, e, cfg):
    nbars = int(np.ceil((e - s) / BAR))
    for b in range(nbars):
        t0 = s + b * BAR
        if e - t0 < 0.12:
            break
        dur = min(BAR, e - t0)
        ch = CH[cfg["prog"][b % len(cfg["prog"])]]
        lim = e - 0.02

        def P(bus, t, sig, gain=1.0, pan=0.0, _lim=lim):
            if t < _lim:
                T.put(bus, t, sig, gain, pan)

        T.put("pad", t0, i_pad(ch["pad"], dur, bright=0.72 + 0.08 * min(b, 6) / 6.0,
                               attack=0.4 if b < 4 else 0.22, release=0.9, gain=(0.72 if b < 4 else 0.60)), 1.0)
        f = float(midi(ch["bass"]))
        if b >= 2:
            P("bass", t0, i_bass(f, 1.15, bright=0.0, drive=0.9), 0.55)
        if 4 <= b <= 10:
            P("bass", t0, i_bass(f, 0.85, bright=0.3, drive=1.0), 0.38)
            P("bass", t0 + 2.0 * BEAT, i_bass(f, 0.55, bright=0.26, drive=1.0), 0.29)
            if t0 < lim:
                P("drums", t0, d_kick(decay=0.19), 0.31)
                T.kicks.append(t0)
            t = t0 + 2.5 * BEAT
            if t < lim:
                P("drums", t, d_kick(decay=0.17), 0.20)
                T.kicks.append(t)
            for i in range(16):
                P("drums", t0 + i * BEAT * 0.25, d_shaker(), 0.05 if i % 2 else 0.075, pan=0.35)
            for beat in (1.0, 3.0):
                P("drums", t0 + beat * BEAT, d_hat(0.03), 0.075, pan=-0.25)
        if 6 <= b <= 9:
            for beat in (1.0, 3.0):
                P("drums", t0 + beat * BEAT, d_rim(), 0.22, pan=0.2)
            arp = ch["arp"]
            for i in range(8):
                P("arp", t0 + i * BEAT * 0.5, i_mallet(float(midi(arp[[0, 2, 1, 3, 2, 3, 1, 2][i] % len(arp)])), 0.6, decay=0.26, bright=0.8),
                  0.26 if i % 2 == 0 else 0.20, pan=0.28 if i % 2 else -0.28)
        if cfg.get("final_bells") and b == nbars - 1:
            for i, m in enumerate([72, 76, 79, 84]):
                t = t0 + i * BEAT * 0.25
                if t < T.dur - 0.05:
                    T.put("keys", t, i_bell(float(midi(m)), 2.6, decay=1.3, bright=1.0), 0.5, pan=0.2 - 0.12 * i)


STYLES = {"night": style_night, "lab": style_lab, "groove": style_groove,
          "build": style_build, "drive": style_drive, "resolve": style_resolve}


# ================================================================ 混音处理
def pingpong(x, delay_s, fb=0.35, mix=0.3, lp=3200.0, taps=5):
    out = np.zeros_like(x)
    d = int(round(delay_s * SR))
    if d < 1:
        return out
    sos = sg.butter(1, lp, "lp", fs=SR, output="sos")
    cur = x.mean(axis=1).copy()
    for k in range(1, taps + 1):
        cur = np.concatenate([np.zeros(d), cur[:-d]])
        cur = sg.sosfilt(sos, cur)
        g = mix * (fb ** (k - 1))
        if k % 2:
            out[:, 0] += cur * g * 0.85
            out[:, 1] += cur * g * 0.25
        else:
            out[:, 0] += cur * g * 0.25
            out[:, 1] += cur * g * 0.85
    return out


def reverb_ir(rt=2.4, seed=3, damp=5200.0):
    n = int(rt * 1.25 * SR)
    t = np.arange(n) / SR
    rng = np.random.default_rng(seed)
    ir = rng.standard_normal((n, 2)) * np.exp(-6.9 * t / rt)[:, None]
    ir = _lp(ir, damp)
    pre = int(0.018 * SR)
    ir[:pre] *= np.linspace(0, 1, pre)[:, None]
    ir /= np.sqrt((ir ** 2).sum(axis=0)).max()
    return ir


def build_pump(T: Tracks, depth: float, tau=0.085):
    n = T.n
    env = np.ones(n)
    span = int(0.6 * SR)
    for tk in T.kicks:
        i0 = int(tk * SR)
        if i0 < 0 or i0 >= n:
            continue
        i1 = min(n, i0 + span)
        u = np.arange(i1 - i0) / SR
        env[i0:i1] = np.minimum(env[i0:i1], 1.0 - depth * np.exp(-u / tau))
    return env[:, None]


def build_bgm(dur, chapters):
    T = Tracks(dur, chapters)
    nch = len(chapters)
    for i, c in enumerate(chapters):
        s = 0.0 if i == 0 else c["start_ms"] / 1000.0
        e = dur if i == nch - 1 else chapters[i + 1]["start_ms"] / 1000.0
        cfg = CHAPTER_CFG[i % len(CHAPTER_CFG)]
        STYLES[cfg["style"]](T, s, e, cfg)
        lay_leads(T, s, e, cfg)
        if cfg.get("air", 0.0) > 0:
            T.put("air", s, air_bed(e - s, seed=40 + i), cfg["air"])
    # 章节转场：riser（到达章首）+ impact（章首落点）
    for i, c in enumerate(chapters):
        s = 0.0 if i == 0 else c["start_ms"] / 1000.0
        cfg = CHAPTER_CFG[i % len(CHAPTER_CFG)]
        rl, rv = cfg.get("riser_in", (0.0, 0.0))
        if i > 0 and rv > 0 and rl > 0 and s > 0.05:
            dur_r = min(rl, s)
            T.put("fx", s - dur_r, fx_riser(dur_r, seed=100 + i), 0.62 * rv)
        iv = cfg.get("impact", 0.0)
        if i > 0 and iv > 0:
            T.put("fx", s, fx_impact(), 0.62 * iv)
    return T


def mixdown(T: Tracks, dur):
    nch = len(T.chapters)
    i_peak = min(4, nch - 1)
    t_p0 = T.chapters[i_peak]["start_ms"] / 1000.0 + 0.5
    t_p1 = min(dur, t_p0 + 15.0)
    t_k0 = T.chapters[-1]["start_ms"] / 1000.0
    t_k1 = min(dur, t_k0 + 20.0)

    # 分轨定标（以参考段 RMS 为准，段间相对强弱保留）
    norm_bus(T, "drums", t_p0, t_p1, -16.0)
    norm_bus(T, "bass", t_p0, t_p1, -18.5)
    norm_bus(T, "pad", t_p0, t_p1, -21.0)
    norm_bus(T, "lead", t_p0, t_p1, -21.5)
    norm_bus(T, "arp", t_p0, t_p1, -23.0)
    norm_bus(T, "keys", t_k0, t_k1, -21.0)
    norm_bus(T, "aux", 0.0, min(dur, 30.0), -32.0)
    norm_bus(T, "air", 0.0, dur, -50.0)
    fxm = float(np.max(np.abs(T.buses["fx"])))
    if fxm > 1e-9:
        T.buses["fx"] *= 0.62 / fxm

    # 侧链泵感：kick 起音处压低 pad / bass / arp / keys
    T.buses["pad"] *= build_pump(T, 0.50)
    T.buses["bass"] *= build_pump(T, 0.45)
    T.buses["arp"] *= build_pump(T, 0.22)
    T.buses["keys"] *= build_pump(T, 0.15)

    mix = sum(T.buses[k] for k in ("pad", "bass", "drums", "arp", "lead", "keys", "aux", "fx", "air"))

    # 延迟（附点八分）与混响
    mix = mix + pingpong(T.buses["arp"], 0.75 * BEAT, fb=0.34, mix=0.30, lp=3200.0) \
              + pingpong(T.buses["lead"], 0.75 * BEAT, fb=0.30, mix=0.24, lp=3600.0)
    ir = reverb_ir(rt=2.4, seed=3, damp=5200.0)
    send = (T.buses["pad"] * 0.40 + T.buses["keys"] * 0.42 + T.buses["arp"] * 0.20
            + T.buses["lead"] * 0.20 + T.buses["drums"] * 0.07)
    wet = np.empty_like(send)
    for ch in (0, 1):
        wet[:, ch] = sg.fftconvolve(send[:, ch], ir[:, ch])[: T.n]
    mix = mix + wet * 0.55

    # 母带：高通 30Hz → 轻微软削波 → 首尾淡入淡出
    mix = sg.sosfilt(sg.butter(2, 30.0, "hp", fs=SR, output="sos"), mix, axis=0)
    # 临场感：2.5kHz 以上轻抬，手机小喇叭也能听清旋律
    mix = mix + 0.30 * _hp(mix, 2500.0)
    mix = np.tanh(mix * 1.15) / 1.15
    fi = int(0.25 * SR)
    mix[:fi] *= np.linspace(0, 1, fi)[:, None] ** 0.7
    fo = int(2.2 * SR)
    mix[-fo:] *= np.linspace(1, 0, fo)[:, None] ** 1.4
    return mix[: int(round(dur * SR))]


# ================================================================ 响度与写盘
def write_wav(path: Path, x: np.ndarray) -> None:
    x = np.clip(x, -1.0, 1.0)
    pcm = (x * 32767.0).astype("<i2")
    ch = 2 if pcm.ndim == 2 else 1
    with wave.open(str(path), "wb") as w:
        w.setnchannels(ch)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.tobytes())


def measure_loudness(path: Path):
    p = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(path), "-filter_complex",
                        "ebur128=peak=true", "-f", "null", "-"], capture_output=True, text=True)
    tail = p.stderr.split("Summary:")[-1]
    i = float(re.search(r"I:\s+(-?[\d.]+)\s+LUFS", tail).group(1))
    lra = float(re.search(r"LRA:\s+([\d.]+)\s+LU", tail).group(1))
    tp = float(re.search(r"Peak:\s+(-?[\d.]+)\s+dBFS", tail).group(1))
    return i, lra, tp


def finalize_bgm(mix: np.ndarray, audio_dir: Path):
    peak = float(np.max(np.abs(mix)))
    raw = mix / max(1e-9, peak) * 0.90
    write_wav(audio_dir / "bgm_raw.wav", raw)
    i0, lra0, _ = measure_loudness(audio_dir / "bgm_raw.wav")
    out = raw * 10.0 ** ((TARGET_I - i0) / 20.0)
    pk = float(np.max(np.abs(out)))
    clipped = False
    if pk > 0.891:
        out *= 0.891 / pk
        clipped = True
    write_wav(audio_dir / "bgm.wav", out)
    i1, lra1, tp1 = measure_loudness(audio_dir / "bgm.wav")
    print(f"[bgm] raw {i0:.1f} LUFS (LRA {lra0:.1f}) → 目标 {TARGET_I} LUFS；"
          f"成轨 {i1:.1f} LUFS / LRA {lra1:.1f} LU / TP {tp1:.1f} dBFS"
          + ("（峰值受限，未完全到位）" if clipped else ""))
    return i1, lra1, tp1


# ================================================================ SFX（沿用 v1）
def sfx_whoosh(dur: float = 0.85) -> np.ndarray:
    n = int(dur * SR)
    rng = np.random.default_rng(11)
    noise = rng.standard_normal(n)
    tt = np.arange(n) / SR
    k = 48
    ker = np.hanning(k)
    ker /= ker.sum()
    sm = np.convolve(noise, ker, mode="same")
    pk = int(0.62 * n)
    e = np.zeros(n)
    e[:pk] = np.linspace(0, 1, pk, endpoint=False) ** 2.2
    e[pk:] = np.exp(-np.arange(n - pk) / (0.09 * SR))
    sweep = np.sin(2 * np.pi * np.cumsum(240 + 640 * (tt / dur) ** 2) / SR) * 0.5
    return (sm * 0.9 + sweep) * e * 0.5


def sfx_clack() -> np.ndarray:
    n = int(0.10 * SR)
    rng = np.random.default_rng(5)
    tt = np.arange(n) / SR
    x = rng.standard_normal(n) * np.exp(-tt / 0.010) * 0.7 + np.sin(2 * np.pi * 880 * tt) * np.exp(-tt / 0.018) * 0.6
    x += np.sin(2 * np.pi * 220 * tt) * np.exp(-tt / 0.030) * 0.4
    return x * 0.55


def sfx_pop() -> np.ndarray:
    n = int(0.12 * SR)
    tt = np.arange(n) / SR
    f = 340 + 380 * np.exp(-tt / 0.03)
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-tt / 0.035) * 0.5


def sfx_ding() -> np.ndarray:
    n = int(0.75 * SR)
    tt = np.arange(n) / SR
    x = (np.sin(2 * np.pi * 1318.5 * tt) * 0.6 + np.sin(2 * np.pi * 1975.5 * tt) * 0.3 + np.sin(2 * np.pi * 659.3 * tt) * 0.25)
    return x * np.exp(-tt / 0.22) * 0.42


def sfx_boom() -> np.ndarray:
    n = int(0.9 * SR)
    tt = np.arange(n) / SR
    rng = np.random.default_rng(3)
    f = 38 + 70 * np.exp(-tt / 0.06)
    low = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-tt / 0.22)
    rum = rng.standard_normal(n) * np.exp(-tt / 0.16)
    k = 120
    ker = np.hanning(k)
    ker /= ker.sum()
    rum = np.convolve(rum, ker, mode="same")
    return (low * 0.9 + rum * 0.5) * 0.62


def sfx_thump() -> np.ndarray:
    n = int(0.25 * SR)
    tt = np.arange(n) / SR
    return np.sin(2 * np.pi * 62 * tt) * np.exp(-tt / 0.06) * 0.5


# ================================================================ 主流程
def main() -> None:
    root = Path(sys.argv[1] if len(sys.argv) > 1 else ".").resolve()
    tl = read_timeline(root)
    dur = tl["total_ms"] / 1000.0
    chapters = tl["chapters"]
    ch_starts = [c["start_ms"] / 1000.0 for c in chapters]
    segs = {s["id"]: s for s in tl["segments"]}
    sents = {s["id"]: s for s in tl["sentences"]}

    def seg_sent(seg_id: str, idx: int) -> float:
        sid = segs[seg_id]["sentences"][idx]
        return sents[sid]["start_ms"] / 1000.0

    audio_dir = root / "audio"
    audio_dir.mkdir(exist_ok=True)

    # ---- BGM
    T = build_bgm(dur, chapters)
    mix = mixdown(T, dur)
    finalize_bgm(mix, audio_dir)
    arc = []
    for i, c in enumerate(chapters):
        a = int(c["start_ms"] / 1000.0 * SR)
        b_ = min(mix.shape[0], int(c["end_ms"] / 1000.0 * SR))
        arc.append(f"c{i + 1}:{rms_db(mix[a:b_]):.1f}")
    print("[bgm] 分章 RMS(dBFS) " + "  ".join(arc))

    # ---- SFX（动作点音效，沿用 v1 时间点）
    n = int(dur * SR) + 1
    sfx = np.zeros((n, 2), dtype=np.float64)
    cues = []
    for cs in ch_starts:
        cues.append((cs - 0.52, "whoosh", sfx_whoosh()))
    cues.append((seg_sent("seg-011", 2) + 0.05, "boom", sfx_boom()))
    cues.append((seg_sent("seg-012", 2) + 2.05, "ding", sfx_ding()))
    cues.append((seg_sent("seg-013", 1) + 0.90, "ding", sfx_ding()))
    cues.append((seg_sent("seg-014", 0) + 1.90, "thump", sfx_thump()))
    s16 = seg_sent("seg-016", 0)
    for off in (0.70, 1.15, 1.70):
        cues.append((s16 + off + 0.46, "clack", sfx_clack()))
    cues.append((seg_sent("seg-016", 2) + 0.06, "pop", sfx_pop()))
    cues.append((seg_sent("seg-020", 1) + 1.40, "pop", sfx_pop()))
    cues.append((seg_sent("seg-021", 2) + 1.68, "ding", sfx_ding()))
    for at, name, sig in cues:
        if at < 0:
            at = 0.0
        i = int(round(at * SR))
        j = min(n, i + sig.shape[0])
        if j > i:
            sfx[i:j, 0] += sig[: j - i]
            sfx[i:j, 1] += sig[: j - i]
        print(f"[sfx] {at:7.2f}s  {name}")
    peak = float(np.max(np.abs(sfx)))
    if peak > 0:
        sfx = sfx / peak * 0.85
    write_wav(audio_dir / "sfx.wav", sfx[: int(dur * SR)])


if __name__ == "__main__":
    main()
