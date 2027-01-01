#!/usr/bin/env python3
"""music_synth.py —— 原创电子配乐合成器（无版权问题，用于无旁白静默片 / 需要原创 BGM 的集）。

段落：引子(build) → drop 主段 → breakdown → drop2 → 尾声；支持假 sidechain、riser、impact、多抽头混响。
输出 44.1k 单声道 wav；出片后用 ffmpeg loudnorm 归一到 -14 LUFS。
用法:
  python3 music_synth.py --out out/track.wav --dur 48.0 --bpm 115 --drop 16.70 \
      --section "0,8,build" --section "8,14,drop" --section "14,18,break" \
      --section "18,21,drop2" --section "21,23,outro" \
      --sfx "0.12:ding,2.05:whoosh,5.22:thud"
  --section 用 bar 计（1 bar = 4 拍）；--sfx 类型: whoosh/whoosh_down/tick/card/impact/thud/ding
  drop 所在小节线会自动加 riser + impact，并在 drop 前 0.5s 抽空
"""
import argparse
import wave

import numpy as np

SR = 44100
RNG = np.random.default_rng(20270101)


# ---------- 基础波形 ----------
def env_exp(n, tau):
    t = np.arange(n) / SR
    return np.exp(-t / tau)


def env_ad(n, a=0.005, d=0.08, s=0.0, r=0.05):
    e = np.ones(n) * s
    na = min(int(a * SR), n)
    nd = min(int(d * SR), max(n - na, 0))
    nr = min(int(r * SR), max(n - na - nd, 0))
    if na:
        e[:na] = np.linspace(0, 1, na)
    if nd:
        e[na:na + nd] = np.linspace(1, s, nd)
    if nr:
        e[n - nr:] *= np.linspace(1, 0, nr)
    return e


def lp(x, k=8):
    """向量化低通（两次移动平均近似一阶低通）。"""
    if k <= 1:
        return x
    ker = np.hanning(k * 2 + 1)
    ker /= ker.sum()
    y = np.convolve(x, ker, mode='same')
    return np.convolve(y, ker, mode='same')


def kick(dur=0.26, amp=1.0):
    n = int(SR * dur)
    t = np.arange(n) / SR
    f = 170 * np.exp(-t / 0.03) + 46
    ph = 2 * np.pi * np.cumsum(f) / SR
    body = np.sin(ph) * np.exp(-t / 0.085)
    click = RNG.normal(0, 1, n) * np.exp(-t / 0.003) * 0.25
    return (body + click) * amp


def snare(dur=0.18, amp=1.0, seed=0):
    n = int(SR * dur)
    t = np.arange(n) / SR
    rng = np.random.default_rng(seed)
    noise = rng.normal(0, 1, n) * np.exp(-t / 0.055)
    body = np.sin(2 * np.pi * 185 * t) * np.exp(-t / 0.045) * 0.55
    return (noise * 0.4 + body) * amp


def clap(dur=0.16, amp=1.0, seed=3):
    n = int(SR * dur)
    t = np.arange(n) / SR
    rng = np.random.default_rng(seed)
    s = np.zeros(n)
    for off in (0.0, 0.011, 0.023):
        i = int(off * SR)
        m = n - i
        if m <= 0:
            continue
        burst = rng.normal(0, 1, m) * np.exp(-np.arange(m) / SR / 0.012)
        s[i:] += burst
    return s * 0.25 * amp


def hat(dur=0.045, amp=1.0, decay=0.011):
    n = int(SR * dur)
    t = np.arange(n) / SR
    x = RNG.normal(0, 1, n)
    x = np.diff(x, prepend=0.0)
    x = np.diff(x, prepend=0.0)
    return x * np.exp(-t / decay) * 0.16 * amp


def sub_bass(freq, dur, amp=0.5):
    n = int(SR * dur)
    t = np.arange(n) / SR
    x = np.sin(2 * np.pi * freq * t) + 0.35 * np.sin(2 * np.pi * freq * 2 * t)
    x *= env_ad(n, 0.01, 0.05, 0.85, 0.06)
    return np.tanh(x * 1.3) * amp


def saw_bass(freq, dur, amp=0.35, cutoff=14):
    n = int(SR * dur)
    t = np.arange(n) / SR
    x = 2 * ((freq * t) % 1) - 1
    x = 0.6 * x + 0.4 * (2 * ((freq * 1.005 * t) % 1) - 1)
    x = lp(x, cutoff)
    x *= env_ad(n, 0.008, 0.09, 0.72, 0.07)
    return x * amp


def pad(freqs, dur, amp=0.10, attack=1.2, release=1.2, detune=0.004):
    n = int(SR * dur)
    t = np.arange(n) / SR
    out = np.zeros(n)
    for i, f in enumerate(freqs):
        for d in (1 - detune, 1.0, 1 + detune):
            lfo = 0.75 + 0.25 * np.sin(2 * np.pi * (0.05 + 0.02 * i) * t + i * 1.7)
            out += np.sin(2 * np.pi * f * d * t + i * 0.6) * lfo
    out /= (len(freqs) * 3)
    e = np.ones(n)
    na = min(int(attack * SR), n)
    nr = min(int(release * SR), n)
    e[:na] = np.linspace(0, 1, na) ** 1.5
    e[n - nr:] *= np.linspace(1, 0, nr) ** 1.2
    return out * e * amp


def pluck(freq, dur=0.32, amp=0.22, bright=1.0):
    n = int(SR * dur)
    t = np.arange(n) / SR
    x = np.sin(2 * np.pi * freq * t) + 0.5 * np.sin(2 * np.pi * freq * 2 * t) * bright \
        + 0.25 * np.sin(2 * np.pi * freq * 3 * t) * bright
    return x * np.exp(-t / 0.075) * amp


def bell(freq, dur=1.6, amp=0.2):
    n = int(SR * dur)
    t = np.arange(n) / SR
    x = np.sin(2 * np.pi * freq * t) * np.exp(-t / 0.5) \
        + 0.4 * np.sin(2 * np.pi * freq * 2.76 * t) * np.exp(-t / 0.22)
    return x * amp


def add(buf, sig, at, gain=1.0):
    i = int(round(at * SR))
    if i >= len(buf) or i < 0:
        return
    n = min(len(sig), len(buf) - i)
    if n > 0:
        buf[i:i + n] += sig[:n] * gain


def whoosh(dur=0.42, amp=0.5, up=True, seed=5):
    n = int(SR * dur)
    t = np.arange(n) / SR
    rng = np.random.default_rng(seed)
    x = rng.normal(0, 1, n)
    x = lp(x, 6) - lp(x, 40) * 0.6
    p = t / dur
    env = (p ** 2.2) if up else ((1 - p) ** 2.2)
    env = np.sin(np.pi * np.clip(p, 0, 1)) ** 1.4
    return x * env * amp


def riser(dur, amp=0.35):
    n = int(SR * dur)
    t = np.arange(n) / SR
    rng = np.random.default_rng(11)
    x = rng.normal(0, 1, n)
    # 用移动平均窗宽变化模拟扫频：粗近似 → 高切 + 渐强
    hi = lp(x, 3)
    hi = hi - lp(hi, 30)
    sweep = np.linspace(0.2, 1.0, n) ** 2
    tone_f = np.linspace(220, 880, n)
    tone = np.sin(2 * np.pi * np.cumsum(tone_f) / SR) * 0.25
    return (hi * 0.6 * sweep + tone * sweep * 0.5) * amp


def impact(amp=0.9):
    n = int(SR * 1.4)
    t = np.arange(n) / SR
    f = 90 * np.exp(-t / 0.22) + 34
    x = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t / 0.32)
    boom = x * 0.9
    return boom * amp


# ---------- 和弦 ----------
NOTE = {
    'A1': 55.00, 'C2': 65.41, 'D2': 73.42, 'E2': 82.41, 'F2': 87.31, 'G2': 98.00,
    'A2': 110.00, 'B2': 123.47, 'C3': 130.81, 'D3': 146.83, 'E3': 164.81, 'F3': 174.61,
    'G3': 196.00, 'A3': 220.00, 'B3': 246.94, 'C4': 261.63, 'D4': 293.66, 'E4': 329.63,
    'F4': 349.23, 'G4': 392.00, 'A4': 440.00, 'B4': 493.88, 'C5': 523.25, 'D5': 587.33,
    'E5': 659.25, 'F5': 698.46, 'G5': 783.99, 'A5': 880.00,
}

# 和弦进行（每 2 小节换一次）：Am - F - C - G
PROG = [
    ('Am', 'A1', ['A3', 'C4', 'E4', 'A4']),
    ('F', 'F2', ['F3', 'A3', 'C4', 'F4']),
    ('C', 'C2', ['G3', 'C4', 'E4', 'G4']),
    ('G', 'G2', ['G3', 'B3', 'D4', 'G4']),
]
# 每个和弦可选高音旋律音（用于 drop 的 pluck 动机）
MEL = {
    'Am': ['A4', 'C5', 'E5', 'C5', 'A4', 'E5', 'D5', 'C5'],
    'F': ['F4', 'A4', 'C5', 'A4', 'F4', 'C5', 'B4', 'A4'],
    'C': ['G4', 'C5', 'E5', 'C5', 'G4', 'E5', 'D5', 'C5'],
    'G': ['G4', 'B4', 'D5', 'B4', 'G4', 'D5', 'E5', 'D5'],
}


def build(dur, bpm, drop, sections, key='A'):
    beat = 60.0 / bpm
    bar = beat * 4
    nbar = int(np.ceil(dur / bar)) + 1
    n = int(SR * dur)

    drums = np.zeros(n)
    bass = np.zeros(n)
    harmony = np.zeros(n)
    lead = np.zeros(n)
    fx = np.zeros(n)

    # 段落表
    sec = []
    for a, b, kind in sections:
        sec.append((a, b, kind))

    def kind_at(bi):
        for a, b, k in sec:
            if a <= bi < b:
                return k
        return 'outro'

    kick_times = []
    # 逐小节渲染
    for bi in range(nbar):
        t0 = bi * bar
        if t0 >= dur:
            break
        k = kind_at(bi)
        ch = PROG[(bi // 2) % 4]
        name, rootkey, chord = ch

        # --- 和声：每 2 小节铺一层 pad（用长 pad 覆盖 2 小节，避免接缝）---
        if bi % 2 == 0:
            pdur = min(bar * 2 + 0.4, dur - t0 + 0.2)
            if pdur > 0.5:
                freqs = [NOTE[x] for x in chord]
                g = {'build': 0.13, 'drop': 0.085, 'break': 0.11, 'drop2': 0.09,
                     'outro': 0.09}.get(k, 0.08)
                add(harmony, pad(freqs + [NOTE[chord[0]] / 2], pdur, g,
                                 attack=0.9, release=0.9), t0)

        # --- 低音 pad 层：所有段都有，营造"夜"的底 ---
        if bi % 4 == 0:
            pdur = min(bar * 4, dur - t0)
            add(harmony, pad([NOTE[rootkey] * 2], pdur, 0.05, attack=1.5, release=1.5), t0)

        # --- 鼓 ---
        if k == 'build':
            # 前 8 bar：由稀到密
            frac = bi / max(1, (sec[0][1] if sec else 8) - 1)
            if bi >= 1:
                for q in range(8):  # 八分 hat
                    if bi < 4 and q % 2 == 1:
                        continue
                    add(drums, hat(amp=0.55 + 0.45 * frac), t0 + q * beat)
            if bi == 0:
                add(lead, bell(NOTE['A4'], 2.4, 0.16), 0.04)
                add(lead, bell(NOTE['E5'], 2.0, 0.09), 1.10)
            if bi < 4:
                # 开头 2 小节：半速心跳 kick，让第 1 秒就有节拍可抓
                if bi % 2 == 0:
                    add(drums, kick(0.6), t0, 0.55)
                    add(drums, kick(0.5), t0 + beat * 2, 0.45)
                    kick_times.append(t0)
                    kick_times.append(t0 + beat * 2)
            if bi >= 4:
                for q in range(4):
                    add(drums, kick(0.9), t0 + q * beat)
                    kick_times.append(t0 + q * beat)
            if bi >= 6:
                for q in range(4):
                    add(bass, saw_bass(NOTE[rootkey], beat * 0.85, 0.32), t0 + q * beat)
                    add(bass, sub_bass(NOTE[rootkey], beat * 0.9, 0.45), t0 + q * beat)
            if bi >= 5:
                # arp 八分
                pat = [0, 2, 1, 3, 2, 4, 3, 2]
                for q in range(8):
                    f = NOTE[chord[pat[q] % 4]] * (2 if q >= 4 else 1)
                    add(lead, pluck(f, 0.26, 0.10 + 0.06 * frac), t0 + q * beat / 2)
            # 最后一小节军鼓滚奏
            if bi == (sec[0][1] - 1) if sec else False:
                for q in range(16):
                    add(drums, snare(amp=0.25 + 0.5 * q / 16, seed=bi * 20 + q), t0 + q * beat / 4)

        elif k in ('drop', 'drop2'):
            for q in range(4):
                add(drums, kick(1.0), t0 + q * beat, 0.95)
                kick_times.append(t0 + q * beat)
                add(drums, hat(amp=0.9, decay=0.014), t0 + q * beat + beat / 2)
                if q % 2 == 1:
                    add(drums, hat(amp=0.35, decay=0.03), t0 + q * beat + beat / 4)
            add(drums, clap(amp=0.8, seed=bi), t0 + beat, 0.7)
            add(drums, snare(amp=0.55, seed=bi * 3), t0 + beat * 3, 0.55)
            # bass：八分推进
            for q in range(8):
                add(bass, sub_bass(NOTE[rootkey], beat * 0.48, 0.5), t0 + q * beat / 2)
                if q % 2 == 0:
                    add(bass, saw_bass(NOTE[rootkey], beat * 0.48, 0.26), t0 + q * beat / 2)
                else:
                    add(bass, saw_bass(NOTE[rootkey] * 1.5, beat * 0.44, 0.18), t0 + q * beat / 2)
            # 主旋律 pluck
            mel = MEL[name]
            for q in range(8):
                f = NOTE[mel[q % len(mel)]]
                add(lead, pluck(f, 0.30, 0.20, bright=1.2), t0 + q * beat / 2)
                if k == 'drop2' and q % 2 == 0:
                    add(lead, pluck(f * 2, 0.22, 0.09), t0 + q * beat / 2 + beat / 4)
            # drop2 更厚：16 分 hat
            if k == 'drop2':
                for q in range(16):
                    add(drums, hat(amp=0.28, decay=0.008), t0 + q * beat / 4)

        elif k == 'break':
            # 去鼓，留 pad + 轻 arp + 每小节一个轻 kick
            add(drums, kick(0.55), t0, 0.45)
            kick_times.append(t0)
            for q in range(8):
                pat = [0, 1, 2, 3]
                f = NOTE[chord[pat[q % 4]]] * (2 if q % 8 >= 4 else 1)
                add(lead, pluck(f, 0.4, 0.085, bright=0.8), t0 + q * beat / 2)
            add(bass, sub_bass(NOTE[rootkey], bar * 0.95, 0.32), t0)

        elif k == 'outro':
            # 尾声：只留 pad + 稀疏 bell，越走越薄
            if bi <= sec[-1][1] - 2:
                for q in (0, 2):
                    add(lead, bell(NOTE[chord[(q) % 4]] * 2, 1.8, 0.06), t0 + q * beat)
                add(bass, sub_bass(NOTE[rootkey], bar * 0.9, 0.22), t0)

    # --- sidechain（假）：在 kick 时刻把和声/主旋律压一下 ---
    sc = np.ones(n)
    for kt in kick_times:
        i = int(kt * SR)
        m = int(0.16 * SR)
        if i + m > n:
            m = n - i
        if m > 0:
            sc[i:i + m] = np.minimum(sc[i:i + m], np.linspace(0.55, 1.0, m))
    harmony *= sc
    lead *= 0.9 * (0.65 + 0.35 * sc)

    # --- 段落转场的 riser 与 impact ---
    for a, b, kind in sec:
        ta = a * bar
        tb = b * bar
        if kind in ('drop', 'drop2'):
            # 前一拍半 riser
            r = min(1.6, ta if ta > 0 else 0)
            if r > 0.3:
                add(fx, riser(r, 0.30), ta - r)
            # drop impact + 抽空：drop 前 0.5s 把总线压低
            add(fx, impact(0.95), ta)
            cut = int((ta - 0.5) * SR)
            ce = int(ta * SR)
            if cut > 0 and ce < n:
                fade = int(0.2 * SR)
                g = np.ones(n)
                g[cut - fade:cut] = np.linspace(1, 0.05, fade)
                g[cut:ce] = 0.05
                g[ce:ce + int(0.04 * SR)] = np.linspace(0.05, 1, int(0.04 * SR))[:min(int(0.04 * SR), n - ce)]
                drums *= g
                bass *= g
                harmony *= g
                lead *= g
                fx *= g

    # --- 混音 ---
    mix = drums * 0.9 + bass * 1.0 + harmony * 1.0 + lead * 1.05 + fx * 1.0
    # 简单多抽头"混响"（延迟叠加）
    wet = np.zeros(n)
    for dly, g in ((0.089, 0.16), (0.157, 0.11), (0.233, 0.08), (0.317, 0.05)):
        d = int(dly * SR)
        wet[d:] += mix[:n - d] * g
    mix = mix + wet * 0.6
    # 引子渐强：drop 前按曲线抬升，保证第 1 秒就能听见
    tt = np.arange(n) / SR
    ramp = np.where(tt < drop, 1.0 + 0.95 * np.clip((drop - tt) / drop, 0, 1) ** 1.3, 1.0)
    mix *= ramp
    # 软限幅
    peak = np.max(np.abs(mix)) or 1.0
    mix = np.tanh(mix / peak * 1.55) / np.tanh(1.55) * 0.88
    # 首尾淡入淡出
    f = int(0.05 * SR)
    mix[:f] *= np.linspace(0, 1, f)
    fo = int(1.2 * SR)
    mix[-fo:] *= np.linspace(1, 0, fo) ** 1.5
    return mix


def add_sfx(buf, cues, dur):
    n = len(buf)
    for at, kind in cues:
        if kind == 'tick':
            nn = int(SR * 0.06)
            tt = np.arange(nn) / SR
            s = np.sin(2 * np.pi * 1500 * tt) * np.exp(-tt / 0.009) * 0.2
        elif kind == 'card':
            nn = int(SR * 0.09)
            tt = np.arange(nn) / SR
            s = np.sin(2 * np.pi * 880 * tt) * np.exp(-tt / 0.02) * 0.12 + \
                np.random.default_rng(int(at * 1000)).normal(0, 1, nn) * np.exp(-tt / 0.02) * 0.05
        elif kind == 'whoosh':
            s = whoosh(0.46, 0.42, seed=int(at * 100) % 97)
        elif kind == 'whoosh_down':
            s = whoosh(0.5, 0.4, up=False, seed=int(at * 100) % 89)
        elif kind == 'impact':
            s = impact(0.6)
        elif kind == 'thud':
            nn = int(SR * 0.3)
            tt = np.arange(nn) / SR
            s = np.sin(2 * np.pi * np.cumsum(110 * np.exp(-tt / 0.05) + 40) / SR) * np.exp(-tt / 0.09) * 0.45
        elif kind == 'ding':
            s = bell(1318.5, 1.4, 0.16)
        else:
            continue
        i = int(at * SR)
        m = min(len(s), n - i)
        if m > 0:
            buf[i:i + m] += s[:m]
    return buf


def write_wav(path, data):
    data = np.clip(data, -1, 1)
    pcm = (data * 32767).astype(np.int16)
    with wave.open(path, 'wb') as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.tobytes())


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--out', required=True)
    ap.add_argument('--dur', type=float, default=75.13)
    ap.add_argument('--bpm', type=float, default=115)
    ap.add_argument('--drop', type=float, default=16.70)
    ap.add_argument('--key', default='A')
    ap.add_argument('--section', action='append', default=[],
                    help='a,b,kind（bar 区间，kind: build/drop/break/drop2/outro）')
    ap.add_argument('--sfx', default='')
    a = ap.parse_args()
    secs = []
    for s in a.section:
        p = s.split(',')
        secs.append((float(p[0]), float(p[1]), p[2]))
    if not secs:
        secs = [(0, 8, 'build'), (8, 19, 'drop'), (19, 23, 'break'), (23, 27, 'drop2'), (27, 40, 'outro')]
    buf = build(a.dur, a.bpm, a.drop, secs, a.key)
    if a.sfx:
        cues = []
        for item in a.sfx.split(','):
            if ':' in item:
                tt, kd = item.split(':')
                cues.append((float(tt), kd))
        buf = add_sfx(buf, cues, a.dur)
    write_wav(a.out, buf)
    print('wrote', a.out, round(len(buf) / SR, 2), 's')
