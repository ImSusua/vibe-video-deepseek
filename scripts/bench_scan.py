#!/usr/bin/env python3
"""对标基准扫描（bench scan）：把一条参考片或自己的成片，拆成可以和标杆横向对比的硬指标。

用法:
  python3 $T/scripts/bench_scan.py out/final.mp4 --out out/bench
  python3 $T/scripts/bench_scan.py refA.mp4 refB.mp4 --out bench --step auto
  python3 $T/scripts/bench_scan.py x.mp4 --no-sheets          # 只出数字，不抽帧

产出（在 --out 目录）:
  bench-stats.json                 每条片的指标 + 极值
  bench-<name>-sheet.jpg           全片 ≤30 格联系表（6 列）
  bench-<name>-hook.jpg            开头 12s 逐 0.75s 联系表（4 列）

指标口径（写进 references/12-benchmark.md，横向对比时用同一口径）:
  镜头切点   ffmpeg scene 检测 (>0.28)，先补 0 与片尾；镜头时长 = 相邻切点差
             cuts_per_min = 切点数 / 时长(分)；shot_median/p10/p90 = 镜头时长分位
  响度      ffmpeg ebur128=peak=true 的 Summary：I(LUFS) / TP(dBFS) / LRA(LU)
  停顿      silencedetect noise=-35dB d=0.35s；silence_ratio = 停顿总时长 / 总时长
  画面      ffprobe 宽高、fps、视频码率；联系表只缩放到 480 宽拼图，便于人眼扫风格
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from vvcommon import ffmpeg_bin  # noqa: E402

FF = ffmpeg_bin()


def sh(cmd: list) -> subprocess.CompletedProcess:
    return subprocess.run([str(c) for c in cmd], capture_output=True, text=True)


def probe(path: Path) -> dict:
    r = sh(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
            "stream=width,height,r_frame_rate,codec_name:format=duration,bit_rate", "-of", "json", path])
    if r.returncode != 0:
        raise RuntimeError(f"ffprobe failed: {path}: {r.stderr[:200]}")
    d = json.loads(r.stdout)
    st, fm = d["streams"][0], d["format"]
    num, den = (st.get("r_frame_rate") or "30/1").split("/")
    return {
        "width": st.get("width"), "height": st.get("height"),
        "fps": round(float(num) / float(den or 1), 2),
        "duration": round(float(fm.get("duration") or 0), 2),
        "v_bitrate_kbps": round(int(fm.get("bit_rate") or 0) / 1000),
    }


def cut_stats(path: Path, duration: float, thr: float = 0.28) -> dict:
    r = sh([FF, "-hide_banner", "-i", path, "-vf", f"select='gt(scene,{thr})',showinfo",
            "-an", "-f", "null", "-"])
    cuts = sorted(float(x) for x in re.findall(r"pts_time:([\d.]+)", r.stderr))
    edges = [0.0] + cuts + [duration]
    lens = [round(edges[i + 1] - edges[i], 2) for i in range(len(edges) - 1)]
    lens = sorted(x for x in lens if x > 0.05)
    n = len(lens) or 1

    def pct(q):
        return round(lens[min(n - 1, int(q * n))], 2)

    return {
        "cut_count": len(cuts),
        "cuts_per_min": round(len(cuts) / max(duration, 0.1) * 60, 1),
        "shot_median": pct(0.5), "shot_p10": pct(0.1), "shot_p90": pct(0.9),
        "cuts": [round(c, 2) for c in cuts],
    }


def loudness(path: Path) -> dict:
    r = sh([FF, "-hide_banner", "-nostats", "-i", path, "-af", "ebur128=peak=true", "-f", "null", "-"])
    tail = r.stderr.split("Summary:")[-1]
    def g(pat, cast=float):
        m = re.search(pat, tail)
        return cast(m.group(1)) if m else None
    return {"I": g(r"I:\s+(-?[\d.]+)\s+LUFS"), "TP": g(r"Peak:\s+(-?[\d.]+)\s+dBFS"),
            "LRA": g(r"LRA:\s+([\d.]+)\s+LU")}


def silence_stats(path: Path, duration: float) -> dict:
    r = sh([FF, "-hide_banner", "-i", path, "-af", "silencedetect=noise=-35dB:d=0.35", "-f", "null", "-"])
    starts = [float(x) for x in re.findall(r"silence_start: ([\d.]+)", r.stderr)]
    ends = [float(x) for x in re.findall(r"silence_end: ([\d.]+)", r.stderr)]
    durs = [max(0.0, ends[i] - starts[i]) for i in range(min(len(starts), len(ends)))]
    total = round(sum(durs), 1)
    return {"silence_count": len(durs), "silence_total_s": total,
            "silence_ratio": round(total / max(duration, 0.1), 3),
            "silence_avg": round(total / len(durs), 2) if durs else 0}


def _frame(path: Path, t: float, out: Path, scale_w: int = 480):
    if out.exists() and out.stat().st_size > 0:
        return
    subprocess.run([FF, "-y", "-loglevel", "error", "-ss", f"{max(t, 0):.2f}", "-i", str(path),
                    "-frames:v", "1", "-vf", f"scale={scale_w}:-1", str(out)], check=False)


def _grid(files: list, cols: int, out: Path):
    try:
        from PIL import Image
    except Exception:
        print("[warn] Pillow 不可用，跳过联系表；pip install pillow 后重跑", file=sys.stderr)
        return None
    files = [f for f in files if f.exists()]
    if not files:
        return None
    im0 = Image.open(files[0])
    w, h = im0.size
    rows = (len(files) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * w, rows * h), (10, 10, 12))
    for i, f in enumerate(files):
        sheet.paste(Image.open(f), ((i % cols) * w, (i // cols) * h))
    sheet.save(out, quality=86)
    return out


def sheets(path: Path, name: str, dur: float, outdir: Path, hook_only: bool = False):
    work = outdir / ".frames" / name
    work.mkdir(parents=True, exist_ok=True)
    # hook: 开头 12s，每 0.75s 一格，4 列
    ts = [round(i * 0.75, 2) for i in range(16)]
    for t in ts:
        _frame(path, t, work / f"h{t:06.2f}.jpg")
    hook = _grid(sorted(work.glob("h*.jpg")), 4, outdir / f"bench-{name}-hook.jpg")
    if hook_only:
        return str(hook) if hook else None, None
    # 全片: ≤30 格
    n = min(30, max(8, int(dur / 3)))
    step = max(1.5, (dur - 1.0) / n)
    allf = []
    for i in range(n):
        t = round(0.6 + i * step, 2)
        if t >= dur - 0.4:
            break
        f = work / f"s{t:07.2f}.jpg"
        _frame(path, t, f)
        allf.append(f)
    sheet = _grid(sorted(allf), 6, outdir / f"bench-{name}-sheet.jpg")
    return (str(hook) if hook else None), (str(sheet) if sheet else None)


def scan(path: Path, outdir: Path, do_sheets: bool, step_hint: str) -> dict:
    name = re.sub(r"[^A-Za-z0-9_.-]+", "_", path.stem)[:40] or "video"
    meta = probe(path)
    dur = meta["duration"]
    st = {"file": str(path), "name": name, **meta}
    st.update(cut_stats(path, dur))
    st.update(loudness(path))
    st.update(silence_stats(path, dur))
    if do_sheets:
        hook, sheet = sheets(path, name, dur, outdir)
        st["hook_sheet"], st["sheet"] = hook, sheet
    return st


def main():
    ap = argparse.ArgumentParser(description="对标基准扫描：参考片 / 成片 → 节奏·响度·停顿·联系表")
    ap.add_argument("inputs", nargs="+", help="视频文件（mp4/mov/mkv…）")
    ap.add_argument("--out", default="bench_out", help="输出目录（默认 bench_out）")
    ap.add_argument("--no-sheets", action="store_true", help="只算数字，不抽帧拼联系表")
    ap.add_argument("--step", default="auto", help="联系表步长（保留，auto=≤30 格均分）")
    ap.add_argument("--quiet", action="store_true")
    a = ap.parse_args()
    outdir = Path(a.out).resolve()
    outdir.mkdir(parents=True, exist_ok=True)
    results = []
    for s in a.inputs:
        p = Path(s).resolve()
        if not p.exists():
            print(f"[skip] {p} 不存在", file=sys.stderr)
            continue
        st = scan(p, outdir, not a.no_sheets, a.step)
        results.append(st)
        if not a.quiet:
            print(f"[{st['name']}] {st['duration']}s {st['width']}x{st['height']}@{st['fps']} | "
                  f"切点 {st['cuts_per_min']}/min 中位镜头 {st['shot_median']}s "
                  f"(p10 {st['shot_p10']} / p90 {st['shot_p90']}) | "
                  f"I {st['I']} LUFS TP {st['TP']} dBFS | 停顿 {st['silence_ratio']*100:.1f}%")
    out = outdir / "bench-stats.json"
    if out.exists():
        try:
            old = json.loads(out.read_text(encoding="utf-8"))
            names = {r["name"]: r for r in old.get("items", [])}
            names.update({r["name"]: r for r in results})
            results = list(names.values())
        except Exception:
            pass
    out.write_text(json.dumps({"items": results}, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"[ok] {len(results)} 条 → {out}")
    if results:
        r = results[-1]
        if r.get("hook_sheet"): print("  hook :", r["hook_sheet"])
        if r.get("sheet"): print("  sheet:", r["sheet"])


if __name__ == "__main__":
    main()
