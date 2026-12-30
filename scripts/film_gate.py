#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""film_gate.py —— 只读成片 mp4，量「翻页 PPT 感」、空画面、蓝紫底（AI slop 配色）。

用法:
  python3 film_gate.py out/final.mp4 [--json out/film-gate.json] [--sub-band 0.15]
                       [--profile default|explainer] [--allow-blue-purple "理由"] [--no-gates]

依赖: ffmpeg/ffprobe + numpy（不需要 opencv）。

三条门禁（红灯退出码 2；黄灯/绿灯退出码 0；读不了文件 1）:
  1. fast_ratio  快速运动帧占比 —— 12fps、320 宽灰度、屏蔽底部字幕带；
     相邻帧平均绝对差 ≥9 记为快动帧；切点帧（帧差 ≥ max(8, 3×邻域中位数+2)）及其前后 1 帧不计。
     默认档 < 0.035 红 / < 0.06 黄；explainer 档（慢推镜 + 文字揭示为主）< 0.015 红 / < 0.03 黄。
  2. blank_run_s 中段近乎纯色空画面 —— 去掉首尾 0.5s 与切点后，梯度 >24 的像素占比 <0.2% 记为空帧；
     连续 ≥0.3s 红（按边缘判不按颜色判：黑底细线、白板笔画不会误伤）。
  3. blue_purple_share 蓝紫底画面时长占比 —— 2fps、160 宽 RGB；色相 225°–300°、饱和度 ≥0.30、
     亮度 0.06–0.90 的像素占该帧 ≥30% 记为蓝紫帧；占比 ≥0.30 红 / ≥0.12 黄。
     题材本身要蓝紫（赛博朋克、星夜）时用 --allow-blue-purple "理由" 降为黄灯，理由写进交付说明。

其余只报告（最多黄灯，不拦）：静止帧占比、最长连续静止、慢漂帧占比、最差 30s 窗口快动比、
运动集中度 top10、切点/事件密度。

标定说明（阈值不是拍脑袋）:
  - 默认档来自 huashu-art-motion（MIT）film_gate 对 13 支作者表过态的片子（9 认可 / 4 否定）的标定
    （2026-10-09/10）：认可的最低 0.068，否定的最高 0.021。样本只有 13 支，读作「这 13 支里没有反例」。
  - explainer 档（本 skill 追加）：知识片是「慢推镜 + 文字/图表揭示」，快动帧天然比艺术动画少；
    用 208s 知识片成片及其降级负控（每 3s / 每 1.5s 只留 1 帧模拟翻页 PPT）重标，见 references/15 §5。
  - 静止类指标（still_ratio / longest_still_s）会把「停住→猛动→停住」的好片判反，所以永远只报告、不门禁。
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys

import numpy as np

FPS = 12          # 运动分析帧率
WIDTH = 320       # 运动分析宽度
SAMPLE_FPS = 2    # 面积/配色类指标抽样帧率
SAMPLE_W = 160

# key: (中文名, 方向 low_bad/high_bad/info, 黄线, 红线, 是否门禁, 单位)
PROFILES = {
    "default": {
        "fast_ratio":        ("快速运动帧占比", "low_bad", 0.06, 0.035, True, ""),
        "blank_run_s":       ("中段空画面（最长连续）", "high_bad", None, 0.3, True, "s"),
        "blue_purple_share": ("蓝紫底画面时长占比", "high_bad", 0.12, 0.30, True, ""),
    },
    # 知识片（慢推镜 + 文字/图表揭示）：快动帧天然稀少，改用「有变化的帧占比」+ 最差 30s 窗口
    "explainer": {
        "motion_share":          ("有变化帧占比（帧差≥0.30）", "low_bad", 0.40, 0.25, True, ""),
        "worst30_motion_share":  ("最差30s窗口有变化帧占比", "low_bad", 0.20, 0.10, True, ""),
        "blank_run_s":           ("中段空画面（最长连续）", "high_bad", None, 0.3, True, "s"),
        "blue_purple_share":     ("蓝紫底画面时长占比", "high_bad", 0.12, 0.30, True, ""),
    },
}


def probe(path):
    out = subprocess.check_output([
        "ffprobe", "-v", "error", "-select_streams", "v:0",
        "-show_entries", "stream=width,height:format=duration", "-of", "json", path])
    j = json.loads(out)
    s = j["streams"][0]
    return int(s["width"]), int(s["height"]), float(j["format"].get("duration", 0) or 0)


def decode(path, fps, width, pix_fmt="gray"):
    W, H, dur = probe(path)
    h = int(round(H * width / W / 2) * 2)
    cmd = ["ffmpeg", "-v", "error", "-i", path, "-vf",
           f"fps={fps},scale={width}:{h}:flags=area", "-pix_fmt", pix_fmt, "-f", "rawvideo", "-"]
    raw = subprocess.check_output(cmd)
    ch = 1 if pix_fmt == "gray" else 3
    n = len(raw) // (width * h * ch)
    if ch == 1:
        F = np.frombuffer(raw[: n * width * h], np.uint8).reshape(n, h, width)
    else:
        F = np.frombuffer(raw[: n * width * h * 3], np.uint8).reshape(n, h, width, 3)
    return F, (W, H, dur)


def _edge_mask(fr):
    """梯度 > 24 的像素占比（用中心差分近似，够稳）。"""
    f = fr.astype(np.int16)
    gx = np.zeros_like(f)
    gy = np.zeros_like(f)
    gx[:, 1:-1] = np.abs(f[:, 2:] - f[:, :-2])
    gy[1:-1, :] = np.abs(f[2:, :] - f[:-2, :])
    g = np.maximum(gx, gy)
    return float((g > 24).mean())


def _blue_purple_share(F):
    """RGB 帧序列里「蓝紫」帧占比。色相 225–300、饱和度 ≥0.30、亮度 0.06–0.90 的像素 ≥30%。"""
    if len(F) == 0:
        return 0.0
    hits = 0
    for fr in F:
        rgb = fr.astype(np.float32) / 255.0
        r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
        mx = rgb.max(-1)
        mn = rgb.min(-1)
        d = mx - mn
        val = mx
        sat = np.where(mx > 1e-6, d / np.maximum(mx, 1e-6), 0.0)
        hue = np.zeros_like(mx)
        nz = d > 1e-6
        rm = nz & (mx == r)
        gm = nz & (mx == g) & ~rm
        bm = nz & (mx == b) & ~rm & ~gm
        hue[rm] = (60 * ((g[rm] - b[rm]) / d[rm])) % 360
        hue[gm] = 60 * ((b[gm] - r[gm]) / d[gm]) + 120
        hue[bm] = 60 * ((r[bm] - g[bm]) / d[bm]) + 240
        m = (hue >= 225) & (hue <= 300) & (sat >= 0.30) & (val >= 0.06) & (val <= 0.90)
        if float(m.mean()) >= 0.30:
            hits += 1
    return hits / len(F)


def analyze(path, sub_band=None, vertical="auto"):
    F, (W0, H0, dur) = decode(path, FPS, WIDTH, "gray")
    is_vert = (H0 > W0) if vertical == "auto" else (vertical == "yes")
    if sub_band is None:
        sub_band = 0.18 if is_vert else 0.15
    n, h, w = F.shape
    hc = int(round(h * (1 - sub_band)))
    F = np.ascontiguousarray(F[:, :hc])
    h = hc
    if n < 6:
        raise RuntimeError("帧太少，无法分析")
    F16 = F.astype(np.int16)
    d = np.zeros(n - 1)
    for i in range(n - 1):
        d[i] = np.abs(F16[i + 1] - F16[i]).mean()

    # 切点：整帧突变且不能用缓动解释
    cut_like = np.zeros(n - 1, bool)
    for i in range(n - 1):
        lo, hi = max(0, i - 6), min(n - 1, i + 7)
        nb = np.concatenate([d[lo:i], d[i + 1:hi]])
        med = np.median(nb) if len(nb) else 0.0
        cut_like[i] = d[i] >= max(8.0, 3 * med + 2)
    cut = cut_like & ~np.concatenate([[False], cut_like[:-1]])
    trans = cut_like.copy()
    trans[1:] |= cut_like[:-1]
    trans[:-1] |= cut_like[1:]
    trans[0] = trans[0] or cut[0]
    trans[-1] = trans[-1] or cut[-1]

    mv = np.where(trans, np.nan, d)
    good = ~np.isnan(mv)
    mvv = mv[good]
    STILL, DRIFT_HI, FAST = 0.30, 3.0, 9.0
    still = mvv < STILL
    fast = mvv >= FAST
    drift = (~still) & (~fast) & (mvv < DRIFT_HI)
    srt = np.sort(mvv)[::-1]
    top10 = float(srt[: max(1, len(srt) // 10)].sum() / max(srt.sum(), 1e-6))
    fast_ratio = float(fast.mean()) if len(mvv) else 0.0
    motion_share = float((mvv >= STILL).mean()) if len(mvv) else 0.0

    # 最长连续静止（转场打断）
    st_full = (d < STILL) & ~trans
    longest = run = 0
    for v in st_full:
        run = run + 1 if v else 0
        longest = max(longest, run)

    # 事件：切点 + 快动段起点
    fast_full = np.zeros(n - 1, bool)
    fast_full[good] = fast
    ev_t = [int(i) for i in np.where(cut)[0]]
    prev = False
    for i, v in enumerate(fast_full):
        if v and not prev:
            ev_t.append(i)
        prev = v
    ev_t.sort()
    ev_m = []
    for t in ev_t:
        if not ev_m or t - ev_m[-1] > 0.3 * FPS:
            ev_m.append(t)
    secs = n / FPS
    event_rate = len(ev_m) / secs * 10

    # 最差 30s 窗口：快动比（default 档参考）与有变化帧占比（explainer 档）
    win = int(30 * FPS)
    worst = worst_at = worst_motion = 0.0
    if good.sum() > win:
        fv = np.where(trans, np.nan, fast_full.astype(float))
        mv_full = np.where(trans, np.nan, (d >= STILL).astype(float))
        r1, r2 = [], []
        for s0 in range(0, len(fv) - win, FPS):
            seg = fv[s0:s0 + win]
            seg = seg[~np.isnan(seg)]
            if len(seg):
                r1.append((float(seg.mean()), s0 / FPS))
            seg2 = mv_full[s0:s0 + win]
            seg2 = seg2[~np.isnan(seg2)]
            if len(seg2):
                r2.append(float(seg2.mean()))
        worst, worst_at = min(r1) if r1 else (0.0, 0.0)
        worst_motion = min(r2) if r2 else 0.0
    else:
        worst, worst_at, worst_motion = fast_ratio, 0.0, motion_share

    # 空画面（按边缘判）
    blank = np.zeros(n, bool)
    edge_ratio = np.array([_edge_mask(F[i]) for i in range(n)])
    blank = edge_ratio < 0.002
    # 去掉首尾 0.5s 与切点附近
    guard = int(0.5 * FPS)
    blank[:guard] = False
    blank[-guard:] = False
    for i in np.where(trans)[0]:
        blank[max(0, i - 1): min(n, i + 2)] = False
    blank_run = run = 0
    blank_at = 0
    for i, v in enumerate(blank):
        run = run + 1 if v else 0
        if run > blank_run:
            blank_run, blank_at = run, i - run + 1
    blank_run_s = blank_run / FPS
    blank_segs = []
    i = 0
    while i < n:
        if blank[i]:
            j = i
            while j < n and blank[j]:
                j += 1
            if (j - i) / FPS >= 0.25:
                blank_segs.append((round(i / FPS, 2), round(j / FPS, 2)))
            i = j
        else:
            i += 1

    # 蓝紫底
    FRGB, _ = decode(path, SAMPLE_FPS, SAMPLE_W, "rgb24")
    bp_share = _blue_purple_share(FRGB)

    return {
        "video": str(path), "duration_s": round(dur, 2), "frames_12fps": int(n),
        "fast_ratio": round(fast_ratio, 4),
        "motion_share": round(motion_share, 3),
        "worst30_motion_share": round(worst_motion, 3),
        "blank_run_s": round(blank_run_s, 2), "blank_segs": blank_segs,
        "blue_purple_share": round(bp_share, 3),
        "worst30_fast_ratio": round(worst, 4), "worst30_at_s": round(worst_at, 1),
        "still_ratio": round(float(still.mean()), 3),
        "longest_still_s": round(longest / FPS, 2),
        "drift_ratio": round(float(drift.mean()), 3),
        "top10_share": round(top10, 3),
        "cuts": int(cut.sum()), "event_rate_per10s": round(event_rate, 2),
        "mean_diff": round(float(d.mean()), 3),
    }


def grade(key, val, prof, allow_bp=None):
    _, direction, yellow, red, gate, _ = prof[key]
    if direction == "info":
        return "info"
    if direction == "low_bad":
        if val < red:
            return "red"
        if yellow is not None and val < yellow:
            return "yellow"
        return "green"
    if val >= red:
        return "red"
    if yellow is not None and val >= yellow:
        return "yellow"
    return "green"


def main():
    ap = argparse.ArgumentParser(description="成片反 PPT 门禁（只读 mp4）")
    ap.add_argument("video")
    ap.add_argument("--json", default="")
    ap.add_argument("--sub-band", type=float, default=None, help="底部字幕带屏蔽比例（横屏默认 0.15）")
    ap.add_argument("--profile", choices=["default", "explainer"], default="default")
    ap.add_argument("--allow-blue-purple", default="", help="题材本身要蓝紫时的豁免理由（降为黄灯）")
    ap.add_argument("--no-gates", action="store_true", help="只报告不拦（退出码恒 0）")
    ap.add_argument("--vertical", choices=["auto", "yes", "no"], default="auto")
    a = ap.parse_args()
    try:
        r = analyze(a.video, a.sub_band, a.vertical)
    except Exception as e:  # noqa
        print(f"[film_gate] 读不了视频: {e}", file=sys.stderr)
        return 1
    prof = PROFILES[a.profile]
    grades = {}
    for k in prof:
        grades[k] = grade(k, r[k], prof)
    if a.allow_blue_purple and grades["blue_purple_share"] == "red":
        grades["blue_purple_share"] = "yellow"
    r["profile"] = a.profile
    r["grades"] = grades
    reds = [k for k, g in grades.items() if g == "red"]
    yellows = [k for k, g in grades.items() if g == "yellow"]
    r["verdict"] = "RED" if reds else ("YELLOW" if yellows else "GREEN")
    if a.allow_blue_purple:
        r["blue_purple_waiver"] = a.allow_blue_purple

    print(f"== film_gate · {a.video}  ({r['duration_s']}s, profile={a.profile})")
    for k, (name, direction, yellow, red, gate, unit) in prof.items():
        g = grades[k]
        mark = {"red": "RED", "yellow": "WARN", "green": "ok", "info": "info"}[g]
        extra = ""
        if direction == "low_bad":
            extra = f"（黄<{yellow} 红<{red}）"
        elif direction == "high_bad":
            extra = f"（黄>{yellow} 红>{red}）"
        print(f"  [{mark:4}] {name}: {r[k]}{unit}{extra}")
    print(f"  [info] 静止帧占比 {r['still_ratio']} / 最长连续静止 {r['longest_still_s']}s / 慢漂帧占比 {r['drift_ratio']}")
    print(f"  [info] 最差30s窗口快动比 {r['worst30_fast_ratio']} @ {r['worst30_at_s']}s / top10 集中度 {r['top10_share']} / 切点 {r['cuts']} / 事件 {r['event_rate_per10s']}/10s")
    if r["blank_segs"]:
        print(f"  [info] 空画面段: {r['blank_segs'][:6]}")
    if a.allow_blue_purple:
        print(f"  [info] 蓝紫豁免: {a.allow_blue_purple}")
    print(f"[film_gate] verdict={r['verdict']} (RED {len(reds)} / WARN {len(yellows)})")
    if a.json:
        with open(a.json, "w", encoding="utf-8") as f:
            json.dump(r, f, ensure_ascii=False, indent=2)
        print(f"[film_gate] -> {a.json}")
    if a.no_gates:
        return 0
    return 2 if reds else 0


if __name__ == "__main__":
    sys.exit(main())
