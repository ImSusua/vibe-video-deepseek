#!/usr/bin/env python3
"""草渲/成片抽帧体检：黑帧、冻结帧、时长偏差，并输出抽帧联系表供目检。

用法:
  qa_frames.py --video out/chapter-01.mp4 --out out/qa-01.json [--fps 1] [--expect 120]
  退出码 1 表示有 FAIL。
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


def ffprobe_info(video: Path) -> dict:
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries",
         "format=duration:stream=width,height,r_frame_rate,codec_type",
         "-of", "json", str(video)],
        capture_output=True, text=True, check=True).stdout
    info = json.loads(out)
    dur = float(info.get("format", {}).get("duration", 0))
    vs = [s for s in info.get("streams", []) if s.get("codec_type") == "video"]
    has_audio = any(s.get("codec_type") == "audio" for s in info.get("streams", []))
    w = vs[0].get("width") if vs else None
    h = vs[0].get("height") if vs else None
    return {"duration_s": dur, "width": w, "height": h, "has_audio": has_audio}


def make_sheet(frames: list, times: list, dest: Path, cols: int = 4, thumb_w: int = 360) -> None:
    from PIL import Image, ImageDraw
    if not frames:
        return
    ims = []
    for f in frames:
        im = Image.open(f).convert("RGB")
        ratio = thumb_w / im.width
        ims.append(im.resize((thumb_w, max(1, int(im.height * ratio)))))
    th = max(i.height for i in ims)
    lh, gap = 22, 6
    rows = math.ceil(len(ims) / cols)
    W = cols * thumb_w + (cols + 1) * gap
    H = rows * (th + lh) + (rows + 1) * gap
    canvas = Image.new("RGB", (W, H), (15, 15, 17))
    draw = ImageDraw.Draw(canvas)
    for i, im in enumerate(ims):
        r, c = divmod(i, cols)
        x, y = gap + c * (thumb_w + gap), gap + r * (th + lh + gap)
        canvas.paste(im, (x, y + lh))
        draw.text((x + 3, y + 4), f"t={times[i]:.1f}s", fill=(255, 220, 120))
    canvas.save(dest, quality=85)


def main() -> None:
    ap = argparse.ArgumentParser(description="抽帧 QA")
    ap.add_argument("--video", required=True)
    ap.add_argument("--out", required=True, help="输出 json 路径，如 out/qa-01.json")
    ap.add_argument("--fps", type=float, default=1.0, help="抽帧频率（默认 1 帧/秒）")
    ap.add_argument("--black-max", type=float, default=0.5, help="允许的最长连续黑帧秒数")
    ap.add_argument("--freeze-max", type=float, default=3.0, help="允许的最长连续冻结帧秒数")
    ap.add_argument("--expect", type=float, default=0.0, help="期望时长（秒）；偏差 >1s 记 FAIL")
    ap.add_argument("--black-level", type=float, default=12.0, help="平均亮度低于此值判黑帧（0-255）")
    ap.add_argument("--diff-thresh", type=float, default=1.2, help="相邻帧平均差异低于此值判冻结")
    ap.add_argument("--no-sheet", action="store_true")
    args = ap.parse_args()

    video = Path(args.video).expanduser().resolve()
    out_json = Path(args.out).expanduser().resolve()
    if not video.exists():
        die(f"视频不存在: {video}")
    if not ffmpeg_bin():
        die("需要 ffmpeg")

    from PIL import Image, ImageChops, ImageStat
    info = ffprobe_info(video)
    dur = info["duration_s"]
    interval = 1.0 / args.fps
    tmp = Path(tempfile.mkdtemp(prefix="vv-qa-"))
    try:
        frames_dir = tmp / "f"
        frames_dir.mkdir()
        subprocess.run([ffmpeg_bin(), "-y", "-loglevel", "error", "-i", str(video),
                        "-vf", f"fps={args.fps},scale=480:-2", "-q:v", "4",
                        str(frames_dir / "%06d.jpg")], check=True)
        files = sorted(frames_dir.glob("*.jpg"))
        n = len(files)
        if n == 0:
            die("抽帧失败：没有得到任何帧")

        black_flags, freeze_flags, luma, diffs = [], [], [], []
        prev = None
        for i, f in enumerate(files):
            im = Image.open(f).convert("L")
            mean = ImageStat.Stat(im).mean[0]
            luma.append(round(mean, 2))
            black_flags.append(mean < args.black_level)
            if prev is not None:
                d = ImageStat.Stat(ImageChops.difference(im, prev)).mean[0]
                diffs.append(round(d, 2))
                freeze_flags.append(d < args.diff_thresh)
            prev = im

        def runs(flags: list) -> list:
            """[(start_idx, end_idx_exclusive)]"""
            res, start = [], None
            for i, fl in enumerate(flags):
                if fl and start is None:
                    start = i
                if not fl and start is not None:
                    res.append((start, i))
                    start = None
            if start is not None:
                res.append((start, len(flags)))
            return res

        fails, warnings = [], []
        for a, b in runs(black_flags):
            secs = (b - a) * interval
            ev = {"type": "black", "start_s": round(a * interval, 2),
                  "end_s": round(b * interval, 2), "duration_s": round(secs, 2)}
            (fails if secs > args.black_max else warnings).append(ev)
        for a, b in runs(freeze_flags):
            # freeze_flags[i] describes frame i+1 vs i
            secs = (b - a + 1) * interval
            ev = {"type": "freeze", "start_s": round(a * interval, 2),
                  "end_s": round((b + 1) * interval, 2), "duration_s": round(secs, 2)}
            (fails if secs > args.freeze_max else warnings).append(ev)

        if args.expect > 0:
            delta = abs(dur - args.expect)
            ev = {"type": "duration", "actual_s": round(dur, 2),
                  "expect_s": args.expect, "delta_s": round(delta, 2)}
            if delta > 1.0:
                fails.append(ev)

        sheets = []
        if not args.no_sheet:
            per = 16
            for si in range(0, n, per):
                chunk = files[si:si + per]
                times = [(si + j) * interval for j in range(len(chunk))]
                dest = out_json.with_name(out_json.stem + f"-sheet-{si // per + 1:02d}.jpg")
                make_sheet(chunk, times, dest)
                sheets.append(str(dest))

        report = {
            "video": str(video),
            "duration_s": round(dur, 2),
            "width": info["width"], "height": info["height"],
            "has_audio": info["has_audio"],
            "sampled_fps": args.fps, "samples": n,
            "luma_min": min(luma) if luma else None,
            "luma_max": max(luma) if luma else None,
            "fails": fails, "warnings": warnings,
            "sheets": sheets,
            "checked_at": __import__("datetime").datetime.now().astimezone().isoformat(timespec="seconds"),
        }
        write_json(out_json, report)
        print(f"[qa] {video.name}: {dur:.1f}s, {n} 帧 @ {args.fps}fps, "
              f"FAIL {len(fails)}, WARN {len(warnings)}")
        for f in fails:
            print(f"  [FAIL] {f['type']}: {f}")
        for w in warnings[:10]:
            print(f"  [WARN] {w['type']}: {w}")
        print(f"[ok] 报告: {out_json}" + (f" / 联系表 {len(sheets)} 张" if sheets else ""))
        sys.exit(0 if not fails else 1)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
