#!/usr/bin/env python3
"""排版体检（程序化，替代肉眼抽帧）：在场景页面上按关键时间点实测元素盒，抓出
字幕带侵入 / 文字互叠 / 字号过小 / 贴边 四类 P1 排版问题。

用法（在分集工程根目录运行；需要 video/src/player.html 与 playwright）:
  python3 $T/scripts/layout_audit.py --project .            # 打印问题清单
  python3 $T/scripts/layout_audit.py --project . --json out/layout-audit.json
  python3 $T/scripts/layout_audit.py --project . --seg seg-014,seg-016

检查口径（与 references/14-camera-craft.md §7 / 11-pitfalls.md §2.1 对齐）:
  - SUBBAND  y1 > 868：文字下沿探进字幕带（两行字幕上沿实测 ≈ 870；单行 ≈ 957）。
  - OVERLAP  两个文字墨迹盒交集 > 较小盒的 25%（父子/同行内联不报）。
  - SMALL    可见文字字号 < 28px（列表项 < 40px 由人复核）。
  - EDGE     真贴边：x0 < 56 或 x1 > 1864 或 y0 < 52。
  - BLOCK    （v2）有可见描边/实色底的主体块（手机、卡片、机器）下沿 > 868。

实现要点:
  - 文字用 Range.getClientRects() 取墨迹盒，不是元素行盒（行盒含行距，会假报）。
  - 盒子按 overflow 祖先裁剪，模拟真实可见区（滚动条/转轮里被裁掉的部分不算）。
  - 直接测真实页面（含舞台相机层 transform），所以算的是「成片里」的坐标。
  - 采样点：每句 start+0.9s、end-0.25s，加段尾 -0.12s（动画完成态最容易压字幕带）。
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

JS_TEXT = r"""
() => {
  const scene = document.getElementById('scene');
  const out = [];
  const vis = (el) => {
    let n = el;
    while (n && n.nodeType === 1) {
      const cs = getComputedStyle(n);
      if (parseFloat(cs.opacity) < 0.08) return false;
      if (cs.display === 'none' || cs.visibility === 'hidden') return false;
      if (n === scene) break;
      n = n.parentElement;
    }
    return true;
  };
  const clipBox = (el, r) => {
    const box = { x0: r.left, y0: r.top, x1: r.right, y1: r.bottom };
    let n = el.parentElement;
    while (n && n.nodeType === 1) {
      const cs = getComputedStyle(n);
      if (cs.overflow !== 'visible' || cs.overflowX !== 'visible' || cs.overflowY !== 'visible') {
        const b = n.getBoundingClientRect();
        box.x0 = Math.max(box.x0, b.left); box.y0 = Math.max(box.y0, b.top);
        box.x1 = Math.min(box.x1, b.right); box.y1 = Math.min(box.y1, b.bottom);
      }
      if (n === scene) break;
      n = n.parentElement;
    }
    return box;
  };
  const walker = document.createTreeWalker(scene, NodeFilter.SHOW_TEXT);
  let node;
  while ((node = walker.nextNode())) {
    const txt = (node.textContent || '').replace(/\s+/g, ' ').trim();
    if (!txt) continue;
    const el = node.parentElement;
    if (!vis(el)) continue;
    const rng = document.createRange();
    rng.selectNodeContents(node);
    const rects = Array.from(rng.getClientRects()).filter(r => r.width > 4 && r.height > 4);
    if (!rects.length) continue;
    const box = clipBox(el, rects[0]);
    if (box.x1 - box.x0 < 4 || box.y1 - box.y0 < 4) continue;
    if (box.x1 < 0 || box.x0 > 1920 || box.y1 < 0 || box.y0 > 1080) continue;
    const cs = getComputedStyle(el);
    out.push({
      text: txt.slice(0, 26),
      x0: Math.round(box.x0), y0: Math.round(box.y0), x1: Math.round(box.x1), y1: Math.round(box.y1),
      fs: Math.round(parseFloat(cs.fontSize))
    });
  }
  return out;
}
"""

JS_BLOCK = r"""
() => {
  const scene = document.getElementById('scene');
  const out = [];
  const vis = (el) => {
    let n = el;
    while (n && n.nodeType === 1) {
      const cs = getComputedStyle(n);
      if (parseFloat(cs.opacity) < 0.08) return false;
      if (cs.display === 'none' || cs.visibility === 'hidden') return false;
      if (n === scene) break;
      n = n.parentElement;
    }
    return true;
  };
  const alpha = (c) => {
    const m = /rgba?\(([^)]+)\)/.exec(c || '');
    if (!m) return 0;
    const p = m[1].split(',');
    return p.length >= 4 ? parseFloat(p[3]) : 1;
  };
  for (const el of scene.querySelectorAll('div')) {
    if (!vis(el)) continue;
    const cs = getComputedStyle(el);
    const bw = parseFloat(cs.borderTopWidth) || 0;
    const hasBg = alpha(cs.backgroundColor) >= 0.35;
    // 卡片常有「渐变底 + 1px 淡边」，纯渐变（光晕/底色）不算主体块
    const hasBorder = bw >= 1 && alpha(cs.borderTopColor) >= 0.08;
    const hasGrad = (cs.backgroundImage || '').indexOf('gradient') >= 0 && bw >= 1;
    if (!(hasBg || hasBorder || hasGrad)) continue;
    let r = el.getBoundingClientRect();
    if (r.width * r.height < 2500) continue;
    let box = { x0: r.left, y0: r.top, x1: r.right, y1: r.bottom };
    let n = el.parentElement;
    while (n && n.nodeType === 1) {
      const pcs = getComputedStyle(n);
      if (pcs.overflow !== 'visible' || pcs.overflowX !== 'visible' || pcs.overflowY !== 'visible') {
        const b = n.getBoundingClientRect();
        box.x0 = Math.max(box.x0, b.left); box.y0 = Math.max(box.y0, b.top);
        box.x1 = Math.min(box.x1, b.right); box.y1 = Math.min(box.y1, b.bottom);
      }
      if (n === scene) break;
      n = n.parentElement;
    }
    if (box.y1 - box.y0 < 8 || box.x1 - box.x0 < 8) continue;
    if (box.y1 > 868 && box.y0 < 1040 && box.x1 > 0 && box.x0 < 1920) {
      out.push({
        cls: String(el.className || '').slice(0, 30), id: el.id || '',
        x0: Math.round(box.x0), y0: Math.round(box.y0), x1: Math.round(box.x1), y1: Math.round(box.y1)
      });
    }
  }
  return out;
}
"""


def sample_times(seg, sents, sweep_ms=0):
    ts = []
    for sid in seg.get("sentences", []):
        s = sents.get(sid)
        if not s:
            continue
        a = s["start_ms"] - seg["start_ms"]
        b = s["end_ms"] - seg["start_ms"]
        ts += [max(0, a + 900), max(0, b - 250)]
    ts.append(max(0, seg["dur_ms"] - 120))
    if sweep_ms > 0:
        # 密集扫：按固定步长铺满整段，抓入场/让位动画中途的瞬时碰撞（0.5s 是同行常用密度）
        t = 0
        while t < seg["dur_ms"] - 60:
            ts.append(int(t))
            t += sweep_ms
    return sorted(set(int(t) for t in ts))


def main() -> int:
    ap = argparse.ArgumentParser(description="排版体检：字幕带 / 文字互叠 / 小字号 / 贴边 / 主体块越界")
    ap.add_argument("--project", default=".")
    ap.add_argument("--player", default="", help="舞台页面路径，默认 <project>/video/src/player.html")
    ap.add_argument("--seg", default="", help="只查这些段（逗号分隔）")
    ap.add_argument("--json", default="", help="把问题清单写到 JSON")
    ap.add_argument("--sub-top", type=int, default=868, help="字幕带上沿 y（两行字幕实测约 870）")
    ap.add_argument("--no-blocks", action="store_true")
    ap.add_argument("--sweep", type=float, default=0.0, metavar="SEC",
                    help="密集扫步长（秒，如 0.5）；默认 0 只查每句起止与段尾")
    a = ap.parse_args()

    p = Path(a.project).resolve()
    player = Path(a.player).resolve() if a.player else p / "video/src/player.html"
    if not player.exists():
        print(f"[err] 找不到舞台页面 {player}（用 --player 指定）", file=sys.stderr)
        return 2
    if not (p / "timeline.json").exists():
        print(f"[err] 找不到 {p / 'timeline.json'}", file=sys.stderr)
        return 2
    tl = json.loads((p / "timeline.json").read_text(encoding="utf-8"))
    sents = {s["id"]: s for s in tl["sentences"]}
    only = {x.strip() for x in a.seg.split(",") if x.strip()}

    from playwright.sync_api import sync_playwright  # 延迟导入：没装 playwright 时也能 --help

    issues = []
    with sync_playwright() as pw:
        br = pw.chromium.launch(args=["--allow-file-access-from-files", "--disable-web-security",
                                      "--force-color-profile=srgb", "--hide-scrollbars"])
        for seg in tl["segments"]:
            if only and seg["id"] not in only:
                continue
            page = br.new_page(viewport={"width": 1920, "height": 1080})
            page.goto(player.as_uri() + f"?seg={seg['id']}", wait_until="load")
            page.wait_for_function("window.__READY === true", timeout=30000)
            page.evaluate("document.fonts.ready.then(()=>true)")
            seen = set()
            for t in sample_times(seg, sents, int(a.sweep * 1000)):
                page.evaluate("(t)=>window.setTime(t)", t)
                items = page.evaluate(JS_TEXT)
                for it in items:
                    if it["y1"] > a.sub_top:
                        key = ("SUBBAND", it["text"], it["y1"])
                        if key not in seen:
                            seen.add(key)
                            issues.append({"seg": seg["id"], "t_ms": t, "type": "SUBBAND", **it})
                    if it["fs"] < 28:
                        key = ("SMALL", it["text"], it["fs"])
                        if key not in seen:
                            seen.add(key)
                            issues.append({"seg": seg["id"], "t_ms": t, "type": "SMALL", **it})
                    if it["x0"] < 56 or it["x1"] > 1864 or it["y0"] < 52:
                        key = ("EDGE", it["text"], it["x0"], it["y0"])
                        if key not in seen:
                            seen.add(key)
                            issues.append({"seg": seg["id"], "t_ms": t, "type": "EDGE", **it})
                for i in range(len(items)):
                    for j in range(i + 1, len(items)):
                        x, y = items[i], items[j]
                        ix = max(0, min(x["x1"], y["x1"]) - max(x["x0"], y["x0"]))
                        iy = max(0, min(x["y1"], y["y1"]) - max(x["y0"], y["y0"]))
                        if ix * iy <= 0:
                            continue
                        small = min((x["x1"] - x["x0"]) * (x["y1"] - x["y0"]),
                                    (y["x1"] - y["x0"]) * (y["y1"] - y["y0"]))
                        if small > 0 and ix * iy > 0.25 * small:
                            key = ("OVERLAP", x["text"], y["text"])
                            if key not in seen:
                                seen.add(key)
                                issues.append({"seg": seg["id"], "t_ms": t, "type": "OVERLAP",
                                               "text": x["text"], "with": y["text"],
                                               "a": x, "b": y})
                if not a.no_blocks:
                    for blk in page.evaluate(JS_BLOCK):
                        key = ("BLOCK", blk["cls"], blk["id"], blk["y1"])
                        if key not in seen:
                            seen.add(key)
                            issues.append({"seg": seg["id"], "t_ms": t, "type": "BLOCK", **blk})
            page.close()
        br.close()

    cur = None
    for it in sorted(issues, key=lambda z: (z["seg"], z["t_ms"])):
        if it["seg"] != cur:
            cur = it["seg"]
            print(f"=== {cur}")
        t = it["t_ms"] / 1000
        if it["type"] == "OVERLAP":
            print(f"  {t:5.2f}s OVERLAP 「{it['text']}」 × 「{it['with']}」")
        elif it["type"] == "BLOCK":
            print(f"  {t:5.2f}s BLOCK   class={it['cls']} id={it['id']} 底 {it['y1']}")
        else:
            print(f"  {t:5.2f}s {it['type']:8s} fs={it['fs']:3d} 「{it['text']}」[{it['x0']},{it['y0']},{it['x1']},{it['y1']}]")
    print(f"[layout_audit] {len(issues)} 条问题")
    if a.json:
        out = Path(a.json)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(issues, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"[layout_audit] -> {out}")
    return 1 if any(i["type"] in ("SUBBAND", "OVERLAP", "BLOCK") for i in issues) else 0


if __name__ == "__main__":
    sys.exit(main())
