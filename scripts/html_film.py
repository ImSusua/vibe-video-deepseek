#!/usr/bin/env python3
"""html_film.py —— 单 HTML 帧驱动短片渲染器（无旁白静默片 / 动效基线片用）。

约定（画面源 HTML 必须遵守）：
  - 画幅 1920×1080（可用 --w/--h 改）
  - 暴露 `window.__setT(ms)`：把画面设到 ms 时刻的状态（纯函数，可随机寻帧）
  - 加载完成后 `window.__ready === true`
  - 字体、图片用相对路径（file:// 方式加载）

流程：Playwright 逐帧截图（JPEG q90）→ ffmpeg 合成 → 可选加音轨 + loudnorm 到 -14 LUFS 并转立体声。

配套（v0.6.9 起硬流程，见 references/22-visual-quality.md §8）：
  渲前  preview_film.py film.html --shots        # 秒级静帧预览，改版式/底图先看
  渲后  qc_film.py --video out/x.mp4 --bar 2.12564 --count 23   # 必跑：按镜抽帧 + 大格联系表 + report.md

用法：
  python3 html_film.py --html film.html --out out/film.mp4 --dur 48.0
  python3 html_film.py --html film.html --audio out/track.wav --out out/film.mp4 --dur 48.0 --loudnorm -14
"""
import argparse
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path


def find_ffmpeg() -> str:
    try:
        import imageio_ffmpeg  # type: ignore
        p = imageio_ffmpeg.get_ffmpeg_exe()
        if p and os.path.exists(p):
            return p
    except Exception:
        pass
    return shutil.which("ffmpeg") or "ffmpeg"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--html", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--dur", type=float, required=True)
    ap.add_argument("--fps", type=int, default=30)
    ap.add_argument("--w", type=int, default=1920)
    ap.add_argument("--h", type=int, default=1080)
    ap.add_argument("--audio", default="")
    ap.add_argument("--loudnorm", type=float, default=-14.0,
                    help="音轨响度归一目标（LUFS）；<=0 表示不归一")
    ap.add_argument("--crf", type=int, default=18)
    ap.add_argument("--keep-frames", action="store_true")
    ap.add_argument("--frames", default="")
    a = ap.parse_args()

    try:
        from playwright.sync_api import sync_playwright
    except Exception as e:  # pragma: no cover
        print("需要 playwright：pip install playwright && playwright install chromium", file=sys.stderr)
        print("原始错误:", e, file=sys.stderr)
        return 2

    ffmpeg = find_ffmpeg()
    html = Path(a.html).resolve()
    frames = Path(a.frames) if a.frames else Path(f"/tmp/_hfilm_{html.stem}_{os.getpid()}")
    if frames.exists():
        shutil.rmtree(frames, ignore_errors=True)
    frames.mkdir(parents=True, exist_ok=True)

    n = int(round(a.dur * a.fps))
    t0 = time.time()
    with sync_playwright() as pw:
        browser = pw.chromium.launch(args=[
            "--allow-file-access-from-files", "--disable-web-security",
            "--force-color-profile=srgb", "--hide-scrollbars",
            "--disable-background-timer-throttling", "--disable-renderer-backgrounding",
        ])
        page = browser.new_page(viewport={"width": a.w, "height": a.h}, device_scale_factor=1)
        page.goto(html.as_uri(), wait_until="load")
        page.wait_for_function("window.__ready === true", timeout=30000)
        page.evaluate("document.fonts.ready.then(()=>true)")
        for i in range(n):
            ms = i * 1000.0 / a.fps
            page.evaluate("(t)=>window.__setT(t)", ms)
            page.screenshot(path=str(frames / f"f{i:05d}.jpg"), type="jpeg", quality=90)
            if i % 150 == 0:
                print(f"  {html.name} {i}/{n}  {time.time()-t0:.0f}s", flush=True)
        browser.close()

    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    tmp = Path(a.out).with_suffix(".tmp.mp4")
    cmd = [ffmpeg, "-y", "-loglevel", "error",
           "-framerate", str(a.fps), "-i", str(frames / "f%05d.jpg")]
    if a.audio:
        cmd += ["-i", a.audio]
        if a.loudnorm and a.loudnorm > 0:
            cmd += ["-af", f"loudnorm=I={a.loudnorm}:TP=-1.5:LRA=11"]
        cmd += ["-c:a", "aac", "-ac", "2", "-b:a", "192k", "-ar", "44100"]
    cmd += ["-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", str(a.crf), "-preset", "medium",
            "-movflags", "+faststart", "-shortest", str(tmp)]
    subprocess.run(cmd, check=True)
    tmp.replace(a.out)
    if not a.keep_frames:
        shutil.rmtree(frames, ignore_errors=True)
    print("wrote", a.out, f"{time.time()-t0:.0f}s")
    qc = Path(__file__).with_name("qc_film.py")
    print(f"[next] 渲完必跑抽帧验收（未跑=未完成）：")
    print(f"       python3 {qc} --video {a.out} --bar <小节秒> --count <镜数>")
    print(f"       （或 --times 17.2,36.3 / --fps 1.2 / --shots shots.json）→ 打开 sheet_*.jpg 逐格目检")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
