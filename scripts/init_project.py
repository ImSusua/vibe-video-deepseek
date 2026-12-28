#!/usr/bin/env python3
"""初始化工作区与分集工程骨架。

用法:
  python3 init_project.py --workspace /path/ws --slug my-ep --title "标题" [--lang zh] [--seconds 480] [--engine remotion]
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from vvcommon import die, project_paths, read_json, write_json  # noqa: E402

TEMPLATE_DIR = Path(__file__).resolve().parent.parent / "assets"


def render_tmpl(name: str, mapping: dict) -> str:
    text = (TEMPLATE_DIR / name).read_text(encoding="utf-8")
    for k, v in mapping.items():
        text = text.replace("{{" + k + "}}", str(v))
    return text


def main() -> None:
    ap = argparse.ArgumentParser(description="初始化 vibe-video-deepseek 工作区与分集")
    ap.add_argument("--workspace", required=True, help="工作区目录（$W）")
    ap.add_argument("--slug", required=True, help="分集 slug（小写连字符）")
    ap.add_argument("--title", required=True, help="本集标题")
    ap.add_argument("--lang", default="zh")
    ap.add_argument("--seconds", type=int, default=480, help="目标时长（秒）")
    ap.add_argument("--engine", default="remotion",
                    help="remotion | hyperframes | manim | blender | canvas")
    ap.add_argument("--force", action="store_true", help="覆盖已有文件（默认跳过）")
    args = ap.parse_args()

    if not args.slug.replace("-", "").isalnum() or args.slug != args.slug.lower():
        die("slug 只能用小写字母、数字与连字符")

    ws = Path(args.workspace).expanduser().resolve()
    ws.mkdir(parents=True, exist_ok=True)

    # series.json（保留已有）
    series_path = ws / "series.json"
    series = read_json(series_path) or {
        "name": ws.name,
        "engine": args.engine,
        "defaults": {"fps": 30, "resolution": "1920x1080", "voice_provider": "deepseek", "voice_id": "stella"},
        "episodes": [],
    }
    if args.slug not in [e.get("slug") for e in series.get("episodes", [])]:
        series.setdefault("episodes", []).append({
            "slug": args.slug, "title": args.title, "status": "active",
        })
        write_json(series_path, series)
        print(f"[ok] series.json 登记 {args.slug}")
    else:
        print(f"[skip] series.json 已有 {args.slug}")

    p = project_paths(ws / "episodes" / args.slug)
    for key in ("research", "script", "style", "pilot", "renders", "audio", "clips",
                "review", "out"):
        p[key].mkdir(parents=True, exist_ok=True)

    mapping = {
        "slug": args.slug, "title": args.title, "lang": args.lang,
        "seconds": args.seconds, "engine": args.engine,
    }

    created, skipped = [], []

    def put(path: Path, content: str):
        if path.exists() and not args.force:
            skipped.append(str(path.relative_to(p["root"])))
            return
        path.write_text(content, encoding="utf-8")
        created.append(str(path.relative_to(p["root"])))

    put(p["project_toml"], render_tmpl("project.toml.tmpl", mapping))
    put(p["brief"], render_tmpl("brief.md.tmpl", mapping))
    put(p["narration_md"], render_tmpl("narration.md.tmpl", mapping))
    put(p["style_spec"], render_tmpl("style-spec.md.tmpl", mapping))
    put(p["elements"], (TEMPLATE_DIR / "elements.yaml.tmpl").read_text(encoding="utf-8"))
    put(p["storyboard"], (TEMPLATE_DIR / "storyboard.yaml.tmpl").read_text(encoding="utf-8"))
    if not p["board"].exists() or args.force:
        p["board"].write_text("", encoding="utf-8")
        created.append("review/board.jsonl")
    if not p["approvals"].exists() or args.force:
        write_json(p["approvals"], {"approvals": []})
        created.append("review/approvals.json")

    (p["research"]).mkdir(exist_ok=True)

    print(f"[ok] 工程: {p['root']}")
    for c in created:
        print(f"  + {c}")
    for s in skipped:
        print(f"  = {s}（已存在，跳过）")
    print("\n下一步：")
    print(f"  1) 填 {p['brief']} → check_project.py --project {p['root']} --node N1")
    print(f"  2) 写 script/narration.md → build_timeline.py --project {p['root']} --script")
    print(f"  3) 新窗口/新会话说：按 vibe-video-deepseek 流程继续 {args.slug}")


if __name__ == "__main__":
    main()
