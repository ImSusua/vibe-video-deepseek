#!/usr/bin/env python3
"""preview_film.py —— 编译期预览：直接从 HTML 抽任意时刻静帧 + 拼联系表（秒级，不渲染整片）。

为什么要有它（v0.6.9 起硬流程）：
  - 渲染整片要几分钟；改了版式/底图/调色后先抽 6–20 张静帧看，30 秒内知道对不对。
  - 成品后仍然必须 `qa_frames.py` 抽帧目检（见 references/22-visual-quality.md §8）。

HTML 约定（与 html_film.py 相同）：
  - 暴露 `window.__setT(ms)` 把画面设到该毫秒；加载完 `window.__ready === true`
  - 可选：`window.__SHOTS = [{a,b},...]`（秒）。iniFilm 里会写 `window.__SHOTS = SHOTS`
    —— 有它就能 `--shots` 按镜头抽中后段，不用手写时间。

用法（在 HTML 所在目录）：
  python3 $T/scripts/preview_film.py film.html --shots                 # 每镜 1 张（a+72%）
  python3 $T/scripts/preview_film.py film.html --shots --audit         # 再加一道：每镜起点查 .mr 是否露字
  python3 $T/scripts/preview_film.py film.html --times 0.6,18.6,36.2  # 指定时刻
  python3 $T/scripts/preview_film.py film.html --every 2.0 --dur 48.9 # 每 2s 一张
  python3 $T/scripts/preview_film.py film.html --shots --lead 0.5,0.85  # 每镜 2 张（前半/落定）
输出：<out>/tNNN.NN.jpg + <out>/sheet*.jpg（每 12 格一张，3 列 × 640px，带镜号/时间）
"""
from __future__ import annotations

import argparse
import math
import sys
import time
from pathlib import Path

AUDIT_JS = r"""
(ms) => {
  window.__setT(ms);
  const out = [];
  const sec = document.querySelector('section.shot.on');
  if (!sec) return out;
  const effOp = el => {
    let o = 1, n = el;
    while (n && n.nodeType === 1) {
      const s = getComputedStyle(n);
      if (s.visibility === 'hidden' || s.display === 'none') return 0;
      o *= parseFloat(s.opacity);
      n = n.parentElement;
    }
    return o;
  };
  sec.querySelectorAll('.mr').forEach(mr => {
    const c = mr.firstElementChild;
    if (!c) return;
    if (effOp(c) < 0.25) return;           // 淡入类（op/pop）刚起步 opacity 很低，不算露出
    const r = mr.getBoundingClientRect(), q = c.getBoundingClientRect();
    const ih = Math.min(r.bottom, q.bottom) - Math.max(r.top, q.top);
    const iw = Math.min(r.right, q.right) - Math.max(r.left, q.left);
    if (ih > 2 && iw > 2) {
      out.push({id: mr.id || '(anon)', frac: +(ih * iw / Math.max(1, q.width * q.height)).toFixed(2)});
    }
  });
  return out;
}
"""


def make_sheets(frames: list[tuple[float, Path]], out_dir: Path, cols: int = 3,
                thumb_w: int = 640, per: int = 12) -> list[Path]:
    from PIL import Image, ImageDraw
    sheets: list[Path] = []
    if not frames:
        return sheets
    for si in range(0, len(frames), per):
        chunk = frames[si:si + per]
        ims = []
        for _, f in chunk:
            im = Image.open(f).convert("RGB")
            h = max(1, int(round(thumb_w * im.height / im.width)))
            ims.append(im.resize((thumb_w, h)))
        th = max(i.height for i in ims)
        lh, gap = 26, 6
        rows = math.ceil(len(ims) / cols)
        W = cols * thumb_w + (cols + 1) * gap
        H = rows * (th + lh) + (rows + 1) * gap
        canvas = Image.new("RGB", (W, H), (14, 14, 16))
        d = ImageDraw.Draw(canvas)
        for i, (t, _) in enumerate(chunk):
            r, c = divmod(i, cols)
            x, y = gap + c * (thumb_w + gap), gap + r * (th + lh + gap)
            canvas.paste(ims[i], (x, y + lh))
            d.text((x + 4, y + 6), f"#{si + i + 1:02d}  t={t:.2f}s", fill=(255, 220, 120))
        dest = out_dir / (f"sheet.jpg" if len(frames) <= per else f"sheet_{si // per + 1:02d}.jpg")
        canvas.save(dest, quality=86)
        sheets.append(dest)
    return sheets


def main() -> int:
    ap = argparse.ArgumentParser(description="编译期预览：HTML 抽静帧 + 联系表（秒级）")
    ap.add_argument("html")
    ap.add_argument("--times", default="", help="逗号分隔秒数，如 0.6,18.6,36.2")
    ap.add_argument("--every", type=float, default=0.0, help="每隔 N 秒抽一张（配 --dur）")
    ap.add_argument("--dur", type=float, default=0.0, help="总时长（配 --every）")
    ap.add_argument("--shots", action="store_true", help="按 window.__SHOTS 逐镜抽（每镜一个时刻）")
    ap.add_argument("--lead", default="0.72", help="--shots 时每镜取 a+lead*(b-a)，可逗号给多值，如 0.5,0.85")
    ap.add_argument("--out", default="_preview", help="输出目录（默认 ./_preview）")
    ap.add_argument("--w", type=int, default=1920)
    ap.add_argument("--h", type=int, default=1080)
    ap.add_argument("--cols", type=int, default=3)
    ap.add_argument("--thumb", type=int, default=640)
    ap.add_argument("--per", type=int, default=12, help="每张联系表几格（默认 12）")
    ap.add_argument("--no-sheet", action="store_true")
    ap.add_argument("--audit", action="store_true", help="--shots 时逐镜检查：镜头起点 .mr 遮罩里的字是否「还没到入场时间就露出一截」（rim-rise 初始位移不足）")
    ap.add_argument("--timeout", type=float, default=30.0)
    a = ap.parse_args()

    try:
        from playwright.sync_api import sync_playwright
    except Exception as e:  # pragma: no cover
        print("需要 playwright：pip install playwright && playwright install chromium", file=sys.stderr)
        print("原始错误:", e, file=sys.stderr)
        return 2

    html = Path(a.html).resolve()
    if not html.exists():
        print(f"HTML 不存在: {html}", file=sys.stderr)
        return 2
    out_dir = Path(a.out).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)

    t0 = time.time()
    times: list[float] = []
    with sync_playwright() as pw:
        b = pw.chromium.launch(args=[
            "--allow-file-access-from-files", "--disable-web-security",
            "--force-color-profile=srgb", "--hide-scrollbars",
            "--disable-background-timer-throttling", "--disable-renderer-backgrounding",
        ])
        p = b.new_page(viewport={"width": a.w, "height": a.h}, device_scale_factor=1)
        p.goto(html.as_uri(), wait_until="load")
        try:
            p.wait_for_function("window.__ready === true", timeout=int(a.timeout * 1000))
        except Exception:
            print("[warn] 等待 window.__ready 超时，继续按当前状态抽帧", file=sys.stderr)
        p.evaluate("document.fonts.ready.then(()=>true)")

        if a.shots:
            shots = p.evaluate("window.__SHOTS || null")
            if not shots:
                print("[err] 页面没有暴露 window.__SHOTS；在 initFilm 里加 window.__SHOTS = SHOTS，"
                      "或改用 --times", file=sys.stderr)
                return 2
            leads = [float(x) for x in a.lead.split(",") if x.strip()]
            shot_starts = [round(s["a"] + 0.01, 3) for s in shots]
            for i, s in enumerate(shots):
                for lead in leads:
                    times.append(round(s["a"] + lead * (s["b"] - s["a"]), 3))
        elif a.times:
            times = [float(x) for x in a.times.split(",") if x.strip()]
        elif a.every > 0:
            dur = a.dur or p.evaluate("window.__DUR || 0")
            if dur <= 0:
                print("[err] --every 需要 --dur（或页面暴露 window.__DUR）", file=sys.stderr)
                return 2
            n = int(dur / a.every)
            times = [round(i * a.every + a.every * 0.6, 3) for i in range(n)]
        else:
            print("[err] 至少给 --shots / --times / --every+--dur 之一", file=sys.stderr)
            return 2

        frames: list[tuple[float, Path]] = []
        for i, t in enumerate(times):
            p.evaluate("(t)=>window.__setT(t)", t * 1000.0)
            p.wait_for_timeout(50)
            dest = out_dir / f"t{t:06.2f}.jpg"
            p.screenshot(path=str(dest), type="jpeg", quality=88)
            frames.append((t, dest))
        audit_findings = []
        if a.shots and a.audit:
            for i, t in enumerate(shot_starts):
                try:
                    bad = p.evaluate(AUDIT_JS, t * 1000.0)
                except Exception as e:  # noqa
                    print(f"[warn] audit shot{i+1}: {e}", file=sys.stderr)
                    continue
                for item in bad or []:
                    if item.get("frac", 0) >= 0.02:
                        audit_findings.append((i + 1, t, item))
        b.close()

    if a.shots and a.audit:
        if audit_findings:
            print(f"[audit] 发现 {len(audit_findings)} 处「未入场先露字」（.mr 遮罩里的字在镜头起点就露出）：")
            for idx, t, b in audit_findings:
                print(f"  shot{idx:02d} t={t:.2f}s  #{b.get('id')}  露出 {int(b.get('frac', 0) * 100)}%")
            print("  修法：rise() 初始位移要按「容器高度 + 余量」用 px（不能按字高 % 的 110%），"
                  "p<=0 时兜底 visibility:hidden；见 references/22-visual-quality.md §6。")
        else:
            print("[audit] OK：各镜起点没有 .mr 里的字提前露出")

    sheets = [] if a.no_sheet else make_sheets(frames, out_dir, a.cols, a.thumb, a.per)
    print(f"[preview] {html.name}: {len(frames)} 帧 → {out_dir}  ({time.time() - t0:.1f}s)")
    if sheets:
        for s in sheets:
            print("  sheet:", s)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
