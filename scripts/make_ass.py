#!/usr/bin/env python3
"""timeline.json → out/captions.ass（烧录用字幕，与 captions.srt 同步）。

样式默认按 1080p 设计（底部居中、安全边距、粗体描边），按分辨率等比缩放。
字幕最大两行、每行 ≤16 字（中文），在标点处断行。

用法：
  python3 $T/scripts/make_ass.py --project $P
  python3 $T/scripts/make_ass.py --project $P --font "Noto Sans CJK SC" --size 54
"""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

PUNCT = "，。、；：！？,.;:!?）】》」』"


def wrap(text: str, max_chars: int = 16) -> list[str]:
    text = " ".join(text.split())
    if len(text) <= max_chars:
        return [text]
    mid = len(text) // 2
    best, best_d = None, 10 ** 9
    for i, ch in enumerate(text):
        if ch in PUNCT and i < len(text) - 1:
            d = abs(i + 1 - mid)
            if d < best_d:
                best, best_d = i + 1, d
    if best:
        return [text[:best].strip(), text[best:].strip()]
    return [text[:max_chars], text[max_chars:]]


NUM_RE = re.compile(r"\d+(?:\.\d+)?%?")
C_GOLD = "&H54B4FF&"   # #FFB454
C_RED = "&H3F56E2&"    # #E2563F
C_BASE = "&HF6F1F5&"


def highlight(line: str, words: list[str]) -> str:
    """字幕关键词上色：数字/百分比 → 金色，概念词 → 朱红（参考 Vibe 知识大赏的字幕强调）。"""
    out = NUM_RE.sub(lambda m: "{\\c" + C_GOLD + "}" + m.group(0) + "{\\c" + C_BASE + "}", line)
    for w in sorted(words, key=len, reverse=True):
        if w and w in out:
            out = out.replace(w, "{\\c" + C_RED + "}" + w + "{\\c" + C_BASE + "}")
    return out


def ts(ms: int) -> str:
    ms = max(0, int(ms))
    h, ms = divmod(ms, 3600000)
    m, ms = divmod(ms, 60000)
    s, ms = divmod(ms, 1000)
    c = int(round(ms / 10.0))
    if c == 100:
        s += 1
        c = 0
    return f"{h}:{m:02d}:{s:02d}.{c:02d}"


def _res(cfg: dict) -> tuple[int, int]:
    raw = str(cfg.get("resolution", "1920x1080")).lower().replace("×", "x")
    try:
        w, h = raw.split("x")
        return int(w), int(h)
    except Exception:
        return 1920, 1080


def main() -> None:
    ap = argparse.ArgumentParser(description="timeline.json → out/captions.ass")
    ap.add_argument("--project", required=True)
    ap.add_argument("--font", default="Noto Sans CJK SC")
    ap.add_argument("--size", type=int, default=54, help="1080p 下的字号（其它分辨率自动缩放）")
    ap.add_argument("--hl-words", default="", help="字幕里标红的概念词，逗号分隔（数字自动标金）")
    ap.add_argument("--wrap", type=int, default=16, help="每行最大字符数")
    ap.add_argument("--margin-v", type=int, default=58, help="距底部安全距离（1080p 像素）")
    a = ap.parse_args()

    root = Path(a.project).resolve()
    tl = json.loads((root / "timeline.json").read_text(encoding="utf-8"))
    title = tl.get("title", "")
    cfg = {}
    try:
        import sys
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        from vvcommon import load_toml, project_paths
        cfg = load_toml(project_paths(root)["project_toml"]) or {}
    except Exception:
        pass
    w, h = _res(cfg)
    k = h / 1080.0
    size = int(round(a.size * k))
    margin_v = int(round(a.margin_v * k))
    margin_lr = int(round(120 * k))
    outline = max(2, int(round(4 * k)))
    shadow = max(1, int(round(2 * k)))

    header = f"""[Script Info]
Title: {title}
ScriptType: v4.00+
PlayResX: {w}
PlayResY: {h}
WrapStyle: 2
ScaledBorderAndShadow: yes
YCbCr Matrix: TV.709

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Sub,{a.font},{size},&H00F6F1F5,&H00F6F1F5,&H14070B16,&H8C070B16,-1,0,0,0,100,100,1,0,1,{outline},{shadow},2,{margin_lr},{margin_lr},{margin_v},1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    sents = tl["sentences"]
    hl = [w.strip() for w in (a.hl_words or "").split(",") if w.strip()]
    lines = [header]
    for i, s in enumerate(sents):
        nxt = sents[i + 1]["start_ms"] if i + 1 < len(sents) else 10 ** 9
        start = max(0, s["start_ms"] - 40)
        end = min(s["end_ms"] + 140, nxt - 20)
        rows = [x.replace("{", "（").replace("}", "）") for x in wrap(s["text"], a.wrap)]
        if a.hl_words:
            rows = [highlight(x, hl) for x in rows]
        body = "\\N".join(rows)
        lines.append(f"Dialogue: 0,{ts(start)},{ts(end)},Sub,,0,0,0,,{body}\n")
    out = root / "out" / "captions.ass"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("".join(lines), encoding="utf-8")
    print(f"[ass] {len(sents)} cues -> {out} ({w}x{h}, {size}px)")


if __name__ == "__main__":
    main()
