#!/usr/bin/env python3
"""分镜硬校验（吸收自 DeepSeek Harness 插件 dsh-lovideo 的 lovideo_plan 退回规则）。

lovideo 的做法：分镜在出图之前就把「写不写得下、读不读得完」的硬指标卡住，不合格整版退回。
本脚本把这些指标移植到本 skill 的 storyboard.yaml + timeline.json + project.toml：

  FAIL（硬退回）
    - 一句口播 > 60 字符（长句在自然停顿处拆开）
    - 一镜（段）> 6 句
    - 口播总字数 > 目标片长 × 3.5 字/秒 × 1.15（塞不下）
    - shots 里有句子没有 keyframe 或没有 visual
  WARN（提醒，人工复核）
    - 一句 < 8 个汉字（凑数短句，并进相邻句）
    - 一条屏幕文字 > 14 字（观众读不完）
    - 一段 > 4 条屏幕文字（宁少勿多）
    - 一段 < 8 秒（信息密度偏高）
    - 首句钩子 > 10 汉字（npm vibe-knowledge-video：cps=5 → 2 秒内建立冲突）
    - style-spec.md 里没有「画面设定」段（≥60 字）：多段分开做时各段会画成几部片

用法：
  python3 storyboard_lint.py --project $P
  python3 storyboard_lint.py --project $P --json out/storyboard-lint.json
退出码：0 全过；1 有 FAIL；2 输入缺失。
"""
import argparse
import json
import os
import re
import sys

SENTENCE_MAX = 60        # 一句口播最多 60 字符（含标点）
SENTENCE_MIN_HAN = 8     # 一句最少 8 个汉字
SENTENCES_PER_SEG = 6    # 一镜最多 6 句
SCREEN_TEXT_MAX = 14     # 一条屏幕文字最多 14 字
SCREEN_TEXT_PER_SEG = 4  # 一段屏幕文字建议 ≤4 条
CHARS_PER_SEC = 3.5      # 中文口播估算：片长秒 × 3.5 字
OVER_EST = 1.15          # 估算超目标 15% 退回
MIN_SEG_S = 8.0          # 段时长提醒线
DIRECTION_MIN = 60       # 整片画面设定至少 60 字
HOOK_HAN_MAX = 10        # 首句钩子 ≤2 秒阅读预算（cps=5 × 2s）

HAN = re.compile(r"[\u4e00-\u9fff]")


def load_yaml(path):
    try:
        import yaml
    except Exception:
        print("[storyboard_lint] 需要 PyYAML：pip install pyyaml", file=sys.stderr)
        sys.exit(2)
    return yaml.safe_load(open(path, encoding="utf-8"))


def main():
    ap = argparse.ArgumentParser(description="分镜硬校验（字数/句数/屏幕文字/时长估算）")
    ap.add_argument("--project", default=".")
    ap.add_argument("--json", default=None)
    a = ap.parse_args()
    P = os.path.abspath(a.project)
    sb_path = os.path.join(P, "storyboard", "storyboard.yaml")
    tl_path = os.path.join(P, "timeline.json")
    if not os.path.exists(sb_path):
        print(f"[storyboard_lint] 找不到 {sb_path}", file=sys.stderr)
        return 2
    sb = load_yaml(sb_path)
    tl = json.load(open(tl_path, encoding="utf-8")) if os.path.exists(tl_path) else None
    sents = {s["id"]: s for s in (tl.get("sentences", []) if tl else [])}
    segs = sb.get("segments", [])
    kfs = {k["id"]: k for k in sb.get("keyframes", [])}
    shots = sb.get("shots", [])

    fails, warns, infos = [], [], []

    # 目标片长
    target = None
    pt = os.path.join(P, "project.toml")
    if os.path.exists(pt):
        m = re.search(r"target_seconds\s*=\s*([0-9.]+)", open(pt, encoding="utf-8").read())
        if m:
            target = float(m.group(1))

    total_chars = 0
    for seg in segs:
        sid = seg.get("id", "?")
        ids = seg.get("sentences", [])
        if len(ids) > SENTENCES_PER_SEG:
            fails.append(f"{sid} 有 {len(ids)} 句，一镜最多 {SENTENCES_PER_SEG} 句：合并短句")
        texts = []
        for x in ids:
            s = sents.get(x)
            if not s:
                warns.append(f"{sid} 的句子 {x} 不在 timeline.json 里")
                continue
            t = (s.get("text") or "").strip()
            texts.append((x, t))
            n = len(t)
            total_chars += n
            if n > SENTENCE_MAX:
                fails.append(f"{sid} {x} 口播 {n} 字符，超过 {SENTENCE_MAX}：在自然停顿处拆成两句（「{t[:18]}…」）")
            han = len(HAN.findall(t))
            if han < SENTENCE_MIN_HAN and n > 0:
                warns.append(f"{sid} {x} 只有 {han} 个汉字，像凑数短句：并进相邻句（「{t}」）")
        # 屏幕文字
        kf_list = seg.get("keyframes", [])
        kf_txt = []
        for k in kf_list:
            st = (kfs.get(k, {}).get("screen_text") or "").strip()
            if st:
                kf_txt.append((k, st))
                if len(st) > SCREEN_TEXT_MAX:
                    warns.append(f"{sid} {k} 屏幕文字 {len(st)} 字（> {SCREEN_TEXT_MAX}）：「{st}」")
        if len(kf_txt) > SCREEN_TEXT_PER_SEG:
            warns.append(f"{sid} 有 {len(kf_txt)} 条屏幕文字（建议 ≤{SCREEN_TEXT_PER_SEG}）：宁少勿多，一句口播最多配一两条")
        # 段时长
        if tl:
            ts = next((x for x in tl.get("segments", []) if x.get("id") == sid), None)
            if ts and ts["dur_ms"] / 1000.0 < MIN_SEG_S:
                warns.append(f"{sid} 只有 {ts['dur_ms'] / 1000.0:.1f}s（< {MIN_SEG_S:.0f}s）：段太短，信息密度偏高")

    # 首句钩子：2 秒内建立冲突（cps=5 → ≤10 汉字）
    # 兼容两种工程布局：segments[].sentences 或 shots[0]，再回退 timeline.json 第一句
    first_sid = (segs[0].get("sentences") or [None])[0] if segs else None
    t0 = (sents.get(first_sid, {}).get("text") or "").strip() if first_sid else ""
    if not t0 and shots:
        sid0 = str(shots[0].get("sentence") or "").strip()
        t0 = (sents.get(sid0, {}).get("text") or shots[0].get("text") or "").strip()
    if not t0 and tl and tl.get("sentences"):
        t0 = (tl["sentences"][0].get("text") or "").strip()
    if t0:
        nh = len(HAN.findall(t0))
        if nh > HOOK_HAN_MAX:
            warns.append(f"首句钩子 {nh} 汉字（>{HOOK_HAN_MAX}，2 秒阅读预算）：前两秒先把冲突抛出来（「{t0[:18]}…」）")

    # 总字数 vs 目标片长
    if target and total_chars:
        est = total_chars / CHARS_PER_SEC
        infos.append(f"口播 {total_chars} 字 ≈ {est:.1f}s（按 {CHARS_PER_SEC} 字/秒）；目标 {target:.0f}s")
        if total_chars > target * CHARS_PER_SEC * OVER_EST:
            fails.append(f"口播 {total_chars} 字，超过目标 {target:.0f}s 的 {OVER_EST:.0%}（约 {int(target * CHARS_PER_SEC * OVER_EST)} 字以内）：删信息量最少的句子")

    # shots 覆盖
    shot_sents = {s.get("sentence") for s in shots}
    for seg in segs:
        for x in seg.get("sentences", []):
            if x not in shot_sents:
                warns.append(f"{seg.get('id')} 的 {x} 没有 shot（缺 visual/anchor）")
    for s in shots:
        if not (s.get("visual") or "").strip():
            warns.append(f"shot {s.get('sentence')} 缺 visual 画面描述")

    # 整片画面设定
    spec = os.path.join(P, "style", "style-spec.md")
    if os.path.exists(spec):
        txt = open(spec, encoding="utf-8").read()
        m = re.search(r"##\s*[^\n]*(画面设定|视觉设定|Direction)[^\n]*\n([\s\S]{0,4000}?)(?=\n## |\Z)", txt)
        body = (m.group(2) if m else "")
        if len(re.sub(r"\s+", "", body)) < DIRECTION_MIN:
            warns.append(f"style-spec.md 没有 ≥{DIRECTION_MIN} 字的「画面设定」段：多段分开做时，各段会画成几部片（主体/位置/主色/字位/镜头）")
    else:
        warns.append("没有 style/style-spec.md")

    for x in fails:
        print("  [FAIL]", x)
    for x in warns:
        print("  [WARN]", x)
    for x in infos:
        print("  [INFO]", x)
    print(f"[storyboard_lint] {len(segs)} 段 / {len(shots)} 句 / {len(kfs)} 关键帧：FAIL {len(fails)} · WARN {len(warns)}")
    if a.json:
        os.makedirs(os.path.dirname(os.path.abspath(a.json)), exist_ok=True)
        json.dump({"segments": len(segs), "sentences": len(shots), "chars": total_chars,
                   "target_seconds": target, "fails": fails, "warns": warns, "infos": infos},
                  open(a.json, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
