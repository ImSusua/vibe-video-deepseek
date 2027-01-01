#!/usr/bin/env python3
"""qc_film.py —— 成品后强制抽帧验收（每次渲染完必跑，未跑 = 未完成）。

为什么：v5 交付前只看了 6×6 的 480px 小缩略表，漏掉了「实拍底图发灰发雾 / 落版印章看不见 /
大字后面被 overflow 裁出矩形光晕」三类问题，被用户打回。
从 v0.6.9 起，每条片渲染完必须：
  1) 跑本脚本（按镜头抽一帧，默认取每镜 72% 处的落定画面）；
  2) 打开它输出的 sheet_XX.jpg（3 列 × 640px 大格）逐镜目检，并在 report.md 的签核表打勾；
  3) 把 report.md 里自动统计的异常镜（GRAY/DARK）逐一放大看。
渲前另有 preview_film.py（从 HTML 抽静帧，秒级）——两个都写了才算流程完整（见 references/22-visual-quality.md §8）。

用法：
  python3 qc_film.py --video out/x.mp4 --bar 2.12564 --count 23          # 按小节：每镜一小节
  python3 qc_film.py --video out/x.mp4 --times 17.2,36.3                # 指定时刻
  python3 qc_film.py --video out/x.mp4 --fps 1.2                        # 等间隔
  python3 qc_film.py --video out/x.mp4 --shots shots.json               # [{a,b},...] 秒
选项：--out （默认 <video_dir>/qc_<stem>） --cols 3 --thumb 640 --lead 0.72 --per 12
输出：<out>/frames/*.jpg（原始尺寸）＋ <out>/sheet_XX.jpg ＋ <out>/report.md
"""
from __future__ import annotations

import argparse
import json
import math
import shutil
import subprocess
import sys
from datetime import datetime
from pathlib import Path


def ffprobe(video: Path) -> dict:
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries",
         "format=duration:stream=width,height,r_frame_rate,codec_type", "-of", "json", str(video)],
        capture_output=True, text=True, check=True).stdout
    info = json.loads(out)
    vs = [s for s in info.get("streams", []) if s.get("codec_type") == "video"]
    au = [s for s in info.get("streams", []) if s.get("codec_type") == "audio"]
    dur = float(info.get("format", {}).get("duration", 0) or 0)
    return {"duration": dur, "width": vs[0].get("width") if vs else 0,
            "height": vs[0].get("height") if vs else 0,
            "fps": vs[0].get("r_frame_rate") if vs else "?", "has_audio": bool(au)}


def pct(hist: list[int], p: float, total: int) -> float:
    """灰度直方图的分位数（0-255）。"""
    target = total * p
    acc = 0
    for i, v in enumerate(hist):
        acc += v
        if acc >= target:
            return float(i)
    return 255.0


def frame_stats(path: Path) -> dict:
    from PIL import Image
    im = Image.open(path).convert("L")
    hist = im.histogram()
    total = im.width * im.height
    p1, p50, p99 = pct(hist, 0.01, total), pct(hist, 0.50, total), pct(hist, 0.99, total)
    mean = sum(i * v for i, v in enumerate(hist)) / total
    flags = []
    # 只做「提示灰雾/整体过暗」的粗筛，不能替代目检：画面本身大量黑场时 p1 高不了，
    # 所以 GRAY 用「p1 抬高 + 动态范围被压扁」双条件；DARK 用 p99 低（连字都不亮）。
    if p1 >= 32 and (p99 - p1) <= 150:
        flags.append("GRAY?")
    if p99 <= 95:
        flags.append("DARK?")
    return {"p1": round(p1, 1), "p50": round(p50, 1), "p99": round(p99, 1),
            "contrast": round(p99 - p1, 1), "mean": round(mean, 1), "flags": flags}


def make_sheets(items: list[tuple[int, float, Path]], out_dir: Path, cols: int, thumb: int, per: int) -> list[Path]:
    from PIL import Image, ImageDraw
    sheets: list[Path] = []
    for si in range(0, len(items), per):
        chunk = items[si:si + per]
        ims = []
        for _, _, f in chunk:
            im = Image.open(f).convert("RGB")
            h = max(1, int(round(thumb * im.height / im.width)))
            ims.append(im.resize((thumb, h)))
        th = max(i.height for i in ims)
        lh, gap = 28, 6
        rows = math.ceil(len(ims) / cols)
        W = cols * thumb + (cols + 1) * gap
        H = rows * (th + lh) + (rows + 1) * gap
        canvas = Image.new("RGB", (W, H), (14, 14, 16))
        d = ImageDraw.Draw(canvas)
        for i, (idx, t, _) in enumerate(chunk):
            r, c = divmod(i, cols)
            x, y = gap + c * (thumb + gap), gap + r * (th + lh + gap)
            canvas.paste(ims[i], (x, y + lh))
            d.text((x + 4, y + 7), f"#{idx:02d}  t={t:.2f}s", fill=(255, 220, 120))
        name = "sheet.jpg" if len(items) <= per else f"sheet_{si // per + 1:02d}.jpg"
        dest = out_dir / name
        canvas.save(dest, quality=86)
        sheets.append(dest)
    return sheets


def main() -> int:
    ap = argparse.ArgumentParser(description="成品后强制抽帧验收")
    ap.add_argument("--video", required=True)
    ap.add_argument("--out", default="", help="输出目录（默认 <video 所在目录>/qc_<stem>）")
    ap.add_argument("--bar", type=float, default=0.0, help="小节时长秒（一镜一小节时用），如 2.12564")
    ap.add_argument("--count", type=int, default=0, help="镜头数（配 --bar）")
    ap.add_argument("--lead", type=float, default=0.72, help="每镜取 a+lead*(b-a) 的帧（默认 0.72）")
    ap.add_argument("--times", default="", help="明确时刻（秒），逗号分隔")
    ap.add_argument("--fps", type=float, default=0.0, help="等间隔抽帧（帧/秒）")
    ap.add_argument("--shots", default="", help="镜头 JSON：[{a,b},...]（秒）")
    ap.add_argument("--cols", type=int, default=3)
    ap.add_argument("--thumb", type=int, default=640)
    ap.add_argument("--per", type=int, default=12, help="每张联系表几格（默认 12）")
    ap.add_argument("--keep-frames", action="store_true", help="保留原始尺寸抽帧（默认保留）")
    a = ap.parse_args()

    video = Path(a.video).expanduser().resolve()
    if not video.exists():
        print(f"视频不存在: {video}", file=sys.stderr)
        return 2
    out_dir = Path(a.out).expanduser().resolve() if a.out else video.parent / f"qc_{video.stem}"
    frames_dir = out_dir / "frames"
    if out_dir.exists():
        shutil.rmtree(out_dir)
    frames_dir.mkdir(parents=True, exist_ok=True)

    info = ffprobe(video)
    dur = info["duration"]

    # 时间表
    marks: list[tuple[float, str]] = []
    if a.shots:
        shots = json.loads(Path(a.shots).read_text())
        marks = [(round(s["a"] + a.lead * (s["b"] - s["a"]), 3), f"shot{i + 1:02d}") for i, s in enumerate(shots)]
    elif a.bar > 0 and a.count > 0:
        marks = [(round(i * a.bar + a.lead * a.bar, 3), f"bar{i + 1:02d}") for i in range(a.count)]
        marks = [(t, n) for t, n in marks if t < dur]
    elif a.times:
        marks = [(float(x), f"t{i + 1:02d}") for i, x in enumerate(x.strip() for x in a.times.split(",")) if x]
    elif a.fps > 0:
        n = int(dur * a.fps)
        marks = [(round((i + 1) / a.fps - 0.5 / a.fps, 3), f"t{i + 1:02d}") for i in range(n)]
    else:
        print("给出 --bar+--count 或 --times 或 --fps 或 --shots", file=sys.stderr)
        return 2
    marks = [(min(max(t, 0.02), max(dur - 0.02, 0.02)), n) for t, n in marks]

    items: list[tuple[int, float, Path]] = []
    stats: list[dict] = []
    for i, (t, label) in enumerate(marks):
        dest = frames_dir / f"{i + 1:02d}_{label}_{t:06.2f}.jpg"
        # 用 -ss 精确抽一帧（快，输入 seek）
        subprocess.run(["ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
                        "-ss", f"{t:.3f}", "-i", str(video), "-frames:v", "1", "-q:v", "2", str(dest)],
                       check=True)
        st = frame_stats(dest)
        st.update({"idx": i + 1, "t": t, "label": label, "file": str(dest.name)})
        stats.append(st)
        items.append((i + 1, t, dest))

    sheets = make_sheets(items, out_dir, a.cols, a.thumb, a.per)

    # report.md
    lines = []
    lines.append(f"# 抽帧验收 · {video.name}\n")
    lines.append(f"- 视频：`{video}`")
    lines.append(f"- 规格：{info['width']}×{info['height']} @ {info['fps']} · 时长 {dur:.2f}s · 音轨 {'有' if info['has_audio'] else '无'}")
    lines.append(f"- 抽帧：{len(items)} 张（{marks[0][0]:.2f}s … {marks[-1][0]:.2f}s） · 生成时间 {datetime.now().astimezone().isoformat(timespec='seconds')}\n")
    lines.append("| # | t(s) | 标签 | p1 | p50 | p99 | 对比 | 均值 | 提示 |")
    lines.append("|---|---|---|---|---|---|---|---|---|")
    for s in stats:
        lines.append(f"| {s['idx']:02d} | {s['t']:.2f} | {s['label']} | {s['p1']} | {s['p50']} | {s['p99']} | {s['contrast']} | {s['mean']} | {' '.join(s['flags']) or ''} |")
    flagged = [s for s in stats if s["flags"]]
    lines.append("")
    lines.append(f"**自动提示**：{len(flagged)} 帧带标记" + (("：" + "；".join(f"#{s['idx']:02d}@{s['t']:.1f}s {'/'.join(s['flags'])}" for s in flagged)) if flagged else "（无）"))
    lines.append("\n> GRAY? = 黑位抬高且动态范围被压扁（疑似灰雾）；DARK? = 高光几乎没有（整屏过暗/字不出来）。只做提示，**不能替代目检**。\n")
    lines.append("## 人工签核（逐格看 `sheet*.jpg` 后打勾）\n")
    lines.append("- [ ] 每格：底图/主体没有被文字压住、字压在暗侧 scrim 上")
    lines.append("- [ ] 每格：没有灰雾/发脏（暗部要黑得下去）")
    lines.append("- [ ] 每格：没有溢出、换行、裁切（大字后无矩形光晕、印章/长号可见）")
    lines.append("- [ ] drop 小节后 0.15s 的锚词帧已在屏上（用 `--times` 单独抽）")
    lines.append("- [ ] 发现的问题已改并**重新渲染 + 重新跑本脚本**")
    (out_dir / "report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

    print(f"[qc] {video.name}: {dur:.1f}s · {len(items)} 帧 · 标记 {len(flagged)}")
    for s in flagged:
        print(f"  [{s['flags']}] #{s['idx']:02d} t={s['t']:.2f}s  p1={s['p1']} p99={s['p99']} contrast={s['contrast']}")
    for sh in sheets:
        print("  sheet:", sh)
    print("  report:", out_dir / "report.md")
    print("  下一步：ViewImage 打开每张 sheet 逐格目检，在 report.md 的签核表打勾后才可交付。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
