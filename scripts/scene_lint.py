#!/usr/bin/env python3
"""场景静态 lint（写完场景、还没渲染就跑）：把「体检本来能查出来」的常见错，
在写源码阶段就用秒级静态检查拦掉，避免「渲 40 分钟 → 体检 124 条 → 逐条返工」。

用法（在分集工程根目录，2 秒出结果）:
  python3 $T/scripts/scene_lint.py --project .                # 打印问题清单
  python3 $T/scripts/scene_lint.py --project . --json out/scene-lint.json
  python3 $T/scripts/scene_lint.py --project . --seg seg-007

规则（每条都对应 references/11-pitfalls.md 里的真实事故）:
  RESERVED_ID     场景 id 撞舞台保留 id（grid/bg/scene/…）或场景内重复 id  → 样式打错 / 点阵挤成一列
  ABS_MISSING     写了 left/top 却没有 position:absolute（如 class="pill" 未加 abs）→ 元素全挤左上
  DATA_IN_XFORM   带 data-in 的元素又写 inline transform → 缩放/位移被舞台覆盖（11 §2.10）
  SMALL_FONT      font-size < 28px（正文/标注）→ 手机端看不清（layout_audit SMALL）
  CROSSFADE?      同一 progress 变量同时驱动「旧块淡出 + 新块淡入」→ 0.3s 交叉叠字（11 §2.13）
  CHROME_FALLBACK stage.js 用 findIndex 区间命中章节，章间停顿会掉到最后一章（11 §2.14）
  LOCKED_TAGTYPO  html 模板里手写了 id 却与 init() 里 querySelector 不一致（查空指针）

退出码：有 FAIL 即 1（CROSSFADE? 为 WARN，不阻断）。
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

DEFAULT_RESERVED = {
    "stage", "bg", "blob1", "blob2", "blob3", "grid", "beam", "sheen",
    "vignette", "scene", "grain", "chrome", "chrome-chapter", "chrome-right",
    "chrome-track", "chrome-bar",
}


def _read(p: Path) -> str:
    try:
        return p.read_text(encoding="utf-8")
    except Exception:
        return ""


def _scene_html(src: str) -> str:
    m = re.search(r"html:\s*`(.*?)`,\s*\n", src, re.S)
    return m.group(1) if m else ""


def _tags(html: str):
    """产出 (tag, attrs_string)，跳过 <style> 块里的 CSS。"""
    body = re.sub(r"<style>.*?</style>", "", html, flags=re.S)
    for m in re.finditer(r"<([a-zA-Z][\w-]*)([^>]*?)(/?)>", body, re.S):
        yield m.group(1).lower(), m.group(2)


def _attr(attrs: str, name: str) -> str:
    m = re.search(name + r'\s*=\s*"([^"]*)"', attrs)
    return m.group(1) if m else ""


def _style(attrs: str) -> str:
    return _attr(attrs, "style")


def _positioned_classes(css: str) -> set:
    """CSS 里显式写了自己 position: 的类名（.fam/.barwrap/.qc 这种自带 absolute 的）。"""
    out = set()
    for m in re.finditer(r"\.([A-Za-z_][\w-]*)(?:[^{}]*)\{([^{}]*)\}", css, re.S):
        if re.search(r"position\s*:", m.group(2)):
            out.add(m.group(1))
    return out


def lint_scene(path: Path, reserved: set, theme_css: str = "") -> list:
    src = _read(path)
    html = _scene_html(src)
    scene_css = "\n".join(re.findall(r"<style>(.*?)</style>", html, re.S))
    positioned = _positioned_classes(scene_css + "\n" + theme_css)
    issues = []

    def add(itype, msg, level="FAIL"):
        issues.append({"seg": path.stem, "type": itype, "level": level, "msg": msg})

    if not html:
        add("NO_HTML", "没找到 html: `…` 模板（场景写法见 06-motion.md）")
        return issues

    # ---- ids: duplicate / reserved
    ids = []
    for _, attrs in _tags(html):
        v = _attr(attrs, "id")
        if v:
            ids.append(v)
    seen = set()
    for v in ids:
        if v in reserved:
            add("RESERVED_ID", f'id="{v}" 与舞台保留 id 同名（player.html 的 #{v}），样式会串台——换个前缀，如 x-{v} 或业务名')
        if v in seen:
            add("DUP_ID", f'id="{v}" 在本场景里出现多次，querySelector 只会命中第一个')
        seen.add(v)

    # ---- inline style rules
    for tag, attrs in _tags(html):
        st = _style(attrs)
        cls = _attr(attrs, "class")
        toks = set(cls.split())
        if st:
            st_norm = st.replace(" ", "")
            css_abs = bool(toks & positioned) or "abs" in toks
            if re.search(r"(^|;)(left|top|right|bottom):", st_norm) and "position:" not in st_norm and not css_abs:
                add("ABS_MISSING", f'<{tag} class="{cls}"> 写了 left/top 但没 position:absolute（补 class="abs"，或在 inline style 里写 position:absolute）')
            if re.search(r"(^|;)transform:", st_norm) and _attr(attrs, "data-in"):
                add("DATA_IN_XFORM", f'<{tag}> 同时有 data-in 与 inline transform：缩放/位移会被舞台入场动画覆盖（11 §2.10）')
    # ---- font-size floor
    all_css = html + "\n" + _read(path).split("html:")[0]
    for m in re.finditer(r"font-size\s*:\s*([0-9]+(?:\.[0-9]+)?)px", all_css):
        if float(m.group(1)) < 28:
            add("SMALL_FONT", f"font-size:{m.group(1)}px < 28px（字幕带上方也要看得清；pills/标签 = 28px 起）")

    # ---- crossfade heuristic: same progress var drives 1-p out and p in
    m = re.search(r"update\s*\([^)]*\)\s*\{(.*)\n\s*\}\s*\n\};", src, re.S)
    upd = m.group(1) if m else ""
    if upd:
        for vm in re.finditer(r"(?:const|let)\s+(\w+)\s*=\s*U\.ep\([^;]*?U\.S\((\d+)\)[^;]*?\)", upd):
            var, k = vm.group(1), vm.group(2)
            out_used = re.search(r"1\s*-\s*[\d.]*\s*\*?\s*" + re.escape(var) + r"\b", upd)
            in_used = re.search(r"opacity\s*=\s*\(?\s*" + re.escape(var) + r"\b", upd)
            if out_used and in_used:
                add("CROSSFADE?", f"变量 {var}（S({k})）同时驱动淡出与淡入：两块同屏 0.3s 会叠字，改成「先 out 再 in」（11 §2.13）", "WARN")

    # ---- querySelector ids must exist in html
    for qm in re.finditer(r"querySelector(?:All)?\(\s*['\"]#([\w-]+)", src):
        if qm.group(1) not in ids:
            add("MISSING_TARGET", f'querySelector("#{qm.group(1)}") 在 html 里找不到对应 id（查空指针）')
    return issues


def lint_stage(path: Path) -> list:
    src = _read(path)
    issues = []
    if re.search(r"chapters\.findIndex\([^)]*g\s*>=\s*c\.start_ms\s*&&\s*g\s*<\s*c\.end_ms", src):
        issues.append({"seg": "stage.js", "type": "CHROME_FALLBACK", "level": "FAIL",
                       "msg": "章节条用区间命中查章：章间停顿（pause_chapter_ms）里 findIndex 落空会掉到最后一章，改成取「上一个已开始的章」（11 §2.14）"})
    return issues


def lint_project(project: Path) -> list:
    scenes_dir = project / "video" / "src" / "scenes"
    player = project / "video" / "src" / "player.html"
    reserved = set(DEFAULT_RESERVED)
    if player.exists():
        reserved |= set(re.findall(r'id="([\w-]+)"', _read(player)))
    issues = []
    stage = project / "video" / "src" / "stage.js"
    if stage.exists():
        issues += lint_stage(stage)
    theme_css = _read(project / "video" / "src" / "theme.css")
    if scenes_dir.exists():
        for f in sorted(scenes_dir.glob("seg-*.js")):
            issues += lint_scene(f, reserved, theme_css)
    return issues


def main() -> int:
    ap = argparse.ArgumentParser(description="场景静态 lint（秒级，写完场景就跑）")
    ap.add_argument("--project", default=".")
    ap.add_argument("--seg", default="", help="只查这些段（逗号分隔）")
    ap.add_argument("--json", default="")
    ap.add_argument("--strict", action="store_true", help="WARN 也算失败")
    a = ap.parse_args()

    p = Path(a.project).resolve()
    issues = lint_project(p)
    only = {x.strip() for x in a.seg.split(",") if x.strip()}
    if only:
        issues = [i for i in issues if i["seg"] in only]

    cur = None
    for it in issues:
        if it["seg"] != cur:
            cur = it["seg"]
            print(f"=== {cur}")
        print(f"  [{it['level']}] {it['type']}: {it['msg']}")
    fails = [i for i in issues if i["level"] == "FAIL" or a.strict]
    print(f"[scene_lint] {len(issues)} 条（FAIL {len([i for i in issues if i['level'] == 'FAIL'])}）")
    if a.json:
        out = Path(a.json)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(issues, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"[scene_lint] -> {out}")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
