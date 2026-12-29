#!/usr/bin/env python3
"""参考片拆解辅助：粗采样联系表 + 逐秒帧差找变化峰值 + 可选密抽。

用法:
  ref_extract.py --video ref.mp4 --out style/ref-frames --sheet 15
  ref_extract.py --video ref.mp4 --dense 12-20 --out style/ref-dense [--dense-fps 5]
"""
from __future__ import annotations

import argparse
import json
import math
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from vvcommon import die, ffmpeg_bin, write_json  # noqa: E402


def ffprobe_duration(video: Path) -> float:
    if not shutil.which("ffprobe"):
        die("需要 ffprobe")
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "default=nw=1:nk=1", str(video)],
        capture_output=True, text=True, check=True).stdout.strip()
    try:
        return float(out)
    except ValueError:
        die(f"无法读取时长: {video}")


def run(cmd: list) -> None:
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def save_sheet(dest: Path, images: list, times: list, cols: int = 4, thumb_w: int = 480) -> None:
    """Compose a contact sheet with timestamps and save as jpg."""
    from PIL import Image, ImageDraw
    if not images:
        return
    ims = []
    for img in images:
        im = Image.open(img).convert("RGB")
        ratio = thumb_w / im.width
        ims.append(im.resize((thumb_w, max(1, int(im.height * ratio)))))
    th = max(i.height for i in ims)
    label_h, gap = 26, 8
    rows = math.ceil(len(ims) / cols)
    W = cols * thumb_w + (cols + 1) * gap
    H = rows * (th + label_h) + (rows + 1) * gap
    canvas = Image.new("RGB", (W, H), (18, 18, 20))
    draw = ImageDraw.Draw(canvas)
    for i, im in enumerate(ims):
        r, c = divmod(i, cols)
        x = gap + c * (thumb_w + gap)
        y = gap + r * (th + label_h + gap)
        canvas.paste(im, (x, y + label_h))
        draw.text((x + 4, y + 4), f"t={times[i]:.1f}s", fill=(255, 220, 120))
    canvas.save(dest, quality=88)


def cmd_sheet(video: Path, out: Path, interval: float, thumb_w: int, cols: int, rows: int) -> dict:
    out.mkdir(parents=True, exist_ok=True)
    frames_dir = out / "frames"
    frames_dir.mkdir(exist_ok=True)
    run([ffmpeg_bin(), "-y", "-loglevel", "error", "-i", str(video),
         "-vf", f"fps=1/{interval},scale=1024:-2", "-q:v", "3", str(frames_dir / "f_%04d.jpg")])
    files = sorted(frames_dir.glob("f_*.jpg"))
    times = [i * interval for i in range(len(files))]
    per = cols * rows
    sheets = []
    for si in range(0, len(files), per):
        chunk, chunk_t = files[si:si + per], times[si:si + per]
        dest = out / f"sheet-{si // per + 1:02d}.jpg"
        save_sheet(dest, chunk, chunk_t, cols=cols, thumb_w=thumb_w)
        sheets.append(str(dest))
    return {"frames": len(files), "interval_s": interval, "sheets": sheets}


def cmd_dense(video: Path, out: Path, rng: str, dense_fps: float, thumb_w: int) -> dict:
    try:
        a, b = rng.split("-")
        start, end = float(a), float(b)
    except Exception:
        die("--dense 格式应为 START-END（秒），例如 12-20")
    out.mkdir(parents=True, exist_ok=True)
    frames_dir = out / "frames"
    frames_dir.mkdir(exist_ok=True)
    dur = max(0.1, end - start)
    run([ffmpeg_bin(), "-y", "-loglevel", "error", "-ss", str(start), "-t", f"{dur:.2f}",
         "-i", str(video), "-vf", f"fps={dense_fps},scale=1024:-2", "-q:v", "3",
         str(frames_dir / "d_%04d.jpg")])
    files = sorted(frames_dir.glob("d_*.jpg"))
    times = [start + i / dense_fps for i in range(len(files))]
    sheets = []
    per = 16
    for si in range(0, len(files), per):
        chunk, chunk_t = files[si:si + per], times[si:si + per]
        dest = out / f"dense-{start:g}-{end:g}-{si // per + 1:02d}.jpg"
        save_sheet(dest, chunk, chunk_t, cols=4, thumb_w=thumb_w)
        sheets.append(str(dest))
    meta = {"start_s": start, "end_s": end, "fps": dense_fps,
            "frames": len(files), "sheets": sheets}
    write_json(out / "dense.json", meta)
    return meta


def scan_motion(video: Path, tmp: Path, scan_fps: int = 1):
    """Extract low-res frames at 1 fps and compute consecutive frame difference."""
    from PIL import Image, ImageChops, ImageStat
    scan_dir = tmp / "scan"
    scan_dir.mkdir(parents=True, exist_ok=True)
    run([ffmpeg_bin(), "-y", "-loglevel", "error", "-i", str(video),
         "-vf", f"fps={scan_fps},scale=160:-2", "-q:v", "5", str(scan_dir / "%05d.jpg")])
    files = sorted(scan_dir.glob("*.jpg"))
    scores = []
    prev = None
    for i, f in enumerate(files):
        im = Image.open(f).convert("L")
        if prev is not None:
            diff = ImageChops.difference(im, prev)
            mean = ImageStat.Stat(diff).mean[0]
            scores.append({"t": i / scan_fps, "score": round(mean, 2)})
        prev = im
    return scores


def find_peaks(scores: list, min_gap: float = 3.0, top_n: int = 20):
    if not scores:
        return []
    vals = [s["score"] for s in scores]
    mean = sum(vals) / len(vals)
    var = sum((v - mean) ** 2 for v in vals) / len(vals)
    std = var ** 0.5
    thresh = max(mean + 1.0 * std, 8.0)
    cand = [s for s in scores if s["score"] >= thresh]
    cand.sort(key=lambda x: -x["score"])
    chosen = []
    for c in cand:
        if all(abs(c["t"] - x["t"]) >= min_gap for x in chosen):
            chosen.append(c)
        if len(chosen) >= top_n:
            break
    chosen.sort(key=lambda x: x["t"])
    return chosen


def main() -> None:
    ap = argparse.ArgumentParser(description="参考片抽帧与帧差分析")
    ap.add_argument("--video", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--sheet", type=float, default=15.0, help="粗采样间隔秒（默认 15；短片可用 2）")
    ap.add_argument("--cols", type=int, default=4)
    ap.add_argument("--rows", type=int, default=3)
    ap.add_argument("--thumb-width", type=int, default=480)
    ap.add_argument("--dense", help="密抽区间 START-END（秒），如 12-20")
    ap.add_argument("--dense-fps", type=float, default=5.0)
    ap.add_argument("--no-sheet", action="store_true")
    args = ap.parse_args()

    video = Path(args.video).expanduser().resolve()
    if not video.exists():
        die(f"视频不存在: {video}")
    if not ffmpeg_bin():
        die("需要 ffmpeg")
    out = Path(args.out).expanduser().resolve()
    out.mkdir(parents=True, exist_ok=True)
    duration = ffprobe_duration(video)

    if args.dense:
        meta = cmd_dense(video, out, args.dense, args.dense_fps, args.thumb_width)
        print(json.dumps(meta, ensure_ascii=False, indent=2))
        return

    result = {"video": str(video), "duration_s": round(duration, 2)}
    if not args.no_sheet:
        sh = cmd_sheet(video, out, args.sheet, args.thumb_width, args.cols, args.rows)
        result.update(sh)
        print(f"[ok] 联系表 {len(sh['sheets'])} 张（{sh['frames']} 帧，每 {args.sheet:g}s 一帧）")
        for s in sh["sheets"]:
            print("  -", s)

    tmp = Path(tempfile.mkdtemp(prefix="vv-ref-"))
    try:
        scores = scan_motion(video, tmp)
        peaks = find_peaks(scores)
        result["motion_peaks"] = peaks
        write_json(out / "motion-peaks.json", {"duration_s": round(duration, 2),
                                                "samples": scores, "peaks": peaks})
        if peaks:
            print("[ok] 帧差峰值（变化最快，建议密抽细看）:")
            for p in peaks[:10]:
                print(f"  - t={p['t']:.0f}s  score={p['score']}")
            p0 = peaks[0]["t"]
            print(f"      例: ref_extract.py --video {video.name} --dense "
                  f"{max(0, p0 - 4):.0f}-{p0 + 4:.0f} --out {out}/dense")
        else:
            print("[warn] 未检测到明显帧差峰值（视频过静或过短）")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    write_json(out / "ref-extract.json", result)


if __name__ == "__main__":
    main()
