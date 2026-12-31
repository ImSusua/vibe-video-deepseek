#!/usr/bin/env python3
"""节点门校验、点头记录、环境排障与发布前终检。

用法:
  check_project.py --project P --node N1..N6
  check_project.py --project P --node N2 --approve --by "用户原话" [--force]
  check_project.py --project P --final
  check_project.py --project P --doctor
  check_project.py --project P --board
"""
from __future__ import annotations

import argparse
import glob
import json
import os
import re
import shutil
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from scene_lint import lint_project as lint_scenes  # noqa: E402
from vvcommon import (  # noqa: E402
    die, ffmpeg_bin, load_toml, load_yaml_file, parse_narration, project_paths, read_board,
    read_json, write_json,
)

TZ = timezone(timedelta(hours=8))


class Report:
    def __init__(self, title: str):
        self.title = title
        self.lines: list = []
        self.fails = 0

    def ok(self, msg: str):
        self.lines.append(("PASS", msg))

    def fail(self, msg: str):
        self.lines.append(("FAIL", msg))
        self.fails += 1

    def warn(self, msg: str):
        self.lines.append(("WARN", msg))

    def info(self, msg: str):
        self.lines.append(("INFO", msg))

    def dump(self) -> int:
        print(f"== {self.title} ==")
        for lvl, msg in self.lines:
            print(f"[{lvl}] {msg}")
        all_fail = [m for lv, m in self.lines if lv == "FAIL"]
        print(f"[result] {'PASS' if self.fails == 0 else 'FAIL'} "
              f"（FAIL {self.fails} / 总检查 {len(self.lines)}）")
        return 0 if self.fails == 0 else 1


# ---------------------------------------------------------------- helpers

def _sections(md_text: str) -> dict:
    """Split markdown by '## ' headings into {number: content}."""
    out = {}
    cur = None
    buf = []
    for line in md_text.splitlines():
        if line.startswith("## "):
            if cur is not None:
                out[cur] = "\n".join(buf).strip()
            head = line[3:].strip()
            cur = head
            buf = []
        elif cur is not None:
            buf.append(line)
    if cur is not None:
        out[cur] = "\n".join(buf).strip()
    return out


def _has_placeholder(text: str) -> bool:
    return any(tag in text for tag in ("<具体的人>", "<常见误解>", "{{", "<年龄/身份", "<1–3 个>",
                                       "在这里写第一句口播", "TODO"))


def _load_yaml(p: Path):
    return load_yaml_file(p)


def _list_from_elements(data) -> list:
    if isinstance(data, dict) and "elements" in data:
        data = data["elements"]
    return data if isinstance(data, list) else []


def _critic_verdicts(path: Path):
    data = read_json(path)
    if data is None:
        return None, "文件不存在或不是合法 JSON"
    if isinstance(data, dict):
        items = data.get("results") or data.get("issues") or data.get("sentences")
        if items is None:
            return None, "缺少 results 数组"
        if not isinstance(items, list):
            return None, "results 不是数组"
    elif isinstance(data, list):
        items = data
    else:
        return None, "结构不支持"
    verdicts = []
    for it in items:
        if not isinstance(it, dict):
            continue
        verdicts.append(str(it.get("verdict", "")).strip())
    if not verdicts:
        return None, "没有 verdict 字段"
    return verdicts, None


def _board_open(board: list, types=None, stages=None) -> list:
    res = []
    for it in board:
        if it.get("status") != "open":
            continue
        if types and it.get("type") not in types:
            continue
        if stages and it.get("stage") not in stages:
            continue
        res.append(it)
    return res


def _load_timeline(p: dict):
    return read_json(p["timeline"])


def _ffprobe_duration(video: Path):
    if not shutil.which("ffprobe"):
        return None
    try:
        out = subprocess.run(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration",
             "-of", "default=nw=1:nk=1", str(video)],
            capture_output=True, text=True, check=True).stdout.strip()
        return float(out)
    except Exception:
        return None


def _video_size(video: Path):
    if not shutil.which("ffprobe"):
        return None
    try:
        out = subprocess.run(
            ["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
             "stream=width,height,r_frame_rate", "-of", "json", str(video)],
            capture_output=True, text=True, check=True).stdout
        info = json.loads(out)["streams"][0]
        return info.get("width"), info.get("height"), info.get("r_frame_rate")
    except Exception:
        return None


# ---------------------------------------------------------------- gates

def gate_n1(p: dict, cfg: dict) -> Report:
    r = Report("N1 立项（brief.md）")
    if not p["brief"].exists():
        r.fail("缺少 brief.md")
        return r
    text = p["brief"].read_text(encoding="utf-8")
    secs = _sections(text)
    mapped = {}
    for k, v in secs.items():
        if k.startswith("1"):
            mapped["1"] = v
        elif k.startswith("2"):
            mapped["2"] = v
        elif k.startswith("3"):
            mapped["3"] = v
        elif k.startswith("4"):
            mapped["4"] = v
        elif k.startswith("5"):
            mapped["5"] = v
    for n in ["1", "2", "3", "4", "5"]:
        if n not in mapped or len(mapped[n].strip()) < 4:
            r.fail(f"brief 第 {n} 节缺失或为空")
    if "1" in mapped:
        s1 = mapped["1"].strip()
        if _has_placeholder(s1):
            r.fail("一句话主张仍是模板占位，请填写")
        if len(s1) > 160:
            r.warn(f"一句话主张偏长（{len(s1)} 字）")
        if "以为" not in s1 and "其实" not in s1:
            r.warn("一句话主张建议用「……以为……其实……因为……」句式")
    if "2" in mapped and "主要" not in mapped["2"]:
        r.warn("第 2 节建议写「主要：」受众")
    if "3" in mapped:
        rows = [ln for ln in mapped["3"].splitlines() if ln.strip().startswith("|")]
        data_rows = max(0, len(rows) - 2)
        if data_rows < 3:
            r.fail(f"钩子候选不足 3 条（当前 {data_rows} 条）")
    if "4" in mapped:
        rows = [ln for ln in mapped["4"].splitlines() if ln.strip().startswith("|")]
        data_rows = max(0, len(rows) - 2)
        if data_rows < 2:
            r.fail(f"结构至少 2 章（当前 {data_rows} 行）")
        if "|" in mapped["4"] and "预估时长" not in mapped["4"] and "时长" not in mapped["4"]:
            r.warn("第 4 节建议含预估时长列")
    if "5" in mapped:
        if "时长" not in mapped["5"]:
            r.fail("第 5 节未写时长目标/上限")
    if not r.fails:
        r.ok("brief 五节齐、必填项在")
    return r


def gate_n2(p: dict, cfg: dict) -> Report:
    r = Report("N2 剧本冻结（narration + 双检）")
    if not p["narration_md"].exists():
        r.fail("缺少 script/narration.md")
        return r
    res = parse_narration(p["narration_md"])
    if res["errors"]:
        for e in res["errors"]:
            r.fail(f"narration 格式: {e}")
    else:
        r.ok(f"narration.md 格式合法：{len(res['sentences'])} 句")
    for w in res["warnings"]:
        r.warn(f"narration: {w}")

    nar = read_json(p["narration_json"])
    if not nar:
        r.fail("缺少 script/narration.json（先运行 build_timeline.py --script）")
    elif nar.get("sentences") and len(nar["sentences"]) != len(res["sentences"]):
        r.fail("narration.json 与 narration.md 句数不一致，需要重新 --script")
    else:
        r.ok("narration.json 与 md 同步")

    locked = sum(1 for s in res["sentences"] if s.get("locked"))
    if locked == 0:
        r.fail("没有任何 [locked] 句：请先锁定已确认/引用事实的句子")
    else:
        r.ok(f"已锁定 {locked} 句")

    # critic files
    for fname, label in (("critic-fact.json", "事实校验"), ("critic-easy.json", "易懂性校验")):
        path = p["review"] / fname
        verdicts, err = _critic_verdicts(path)
        if err:
            r.fail(f"{label}报告缺失/非法（review/{fname}）：{err}")
            continue
        bad = [v for v in verdicts if v.upper() != "OK"]
        if bad:
            r.fail(f"{label}存在非 OK 判定 {len(bad)} 条：{', '.join(sorted(set(bad))[:5])}")
        else:
            r.ok(f"{label}：{len(verdicts)} 句全部 OK")

    # sources references
    text = p["narration_md"].read_text(encoding="utf-8")
    import re
    refs = set(re.findall(r"\[(S\d+)\]", text))
    if refs:
        if not p["sources"].exists():
            r.fail(f"稿件引用了 {len(refs)} 个来源编号，但缺少 research/sources.md")
        else:
            s_text = p["sources"].read_text(encoding="utf-8")
            miss = [x for x in sorted(refs) if x not in s_text]
            if miss:
                r.fail(f"以下来源编号在 sources.md 中不存在：{', '.join(miss)}")
            else:
                r.ok(f"来源编号 {len(refs)} 个均可在 sources.md 找到")
    else:
        r.warn("稿件未使用 [Sxx] 来源标注（数据类视频建议逐条标注）")
    return r



def _scene_lint_check(p: dict, r: "Report", tag: str = "") -> None:
    """写场景阶段的静态 lint（秒级）：把 RESERVED_ID / ABS_MISSING / DATA_IN_XFORM / SMALL_FONT 等
    拦在渲染之前，而不是渲完 40 分钟再靠排版体检返工。"""
    scenes_dir = p["root"] / "video" / "src" / "scenes"
    files = sorted(scenes_dir.glob("seg-*.js")) if scenes_dir.exists() else []
    if not files:
        return
    issues = lint_scenes(p["root"])
    hard = [x for x in issues if x.get("level") != "WARN"]
    if hard:
        for x in hard[:8]:
            r.fail(f"scene_lint({tag}) {x['seg']} {x['type']}: {x['msg']}")
        if len(hard) > 8:
            r.fail(f"... scene_lint 另有 {len(hard) - 8} 条（跑 scene_lint.py --project . 看全量）")
    else:
        r.ok(f"scene_lint：{len(files)} 个场景 0 FAIL（渲染前静态检查）")

def _motion_sync_check(p: dict, r: "Report") -> None:
    """画面-旁白同步率（out/motion-sync.json，motion_sync.py 产出）：
    静止句时长占本段旁白 ≥1/3 的段必须为 0；没跑过只提醒，不拦历史工程。"""
    f = p["out"] / "motion-sync.json"
    if not f.exists():
        segs = sorted(p["out"].glob("seg-*.mp4")) if p["out"].exists() else []
        if segs:
            r.warn("还没跑 motion_sync.py（画面-旁白同步率）：python3 $T/scripts/motion_sync.py --project .")
        return
    try:
        d = json.loads(f.read_text(encoding="utf-8"))
    except Exception as e:
        r.fail(f"out/motion-sync.json 读不了：{e}")
        return
    rej = d.get("rejected") or []
    if rej:
        r.fail(f"motion_sync：{len(rej)} 段旁白在说时画面停着（{', '.join(rej)}）——补持续动作后重渲再跑")
    else:
        r.ok(f"motion_sync：{len(d.get('segments') or [])} 段无静止句退回（画面跟着旁白动）")

def _audio_fingerprint_check(p: dict, r: "Report") -> None:
    """音频指纹连锁失效（npm vibe-knowledge-video 的 sound→board 纪律）：
    换曲/换旁白后，旧 beatgrid.json 与 beat-sync.json 必须作废重算，
    否则会出现「新曲配旧卡点」。只在 beatgrid.json 带 source_sha256 时启用。
    """
    import hashlib
    grid = p["out"] / "beatgrid.json"
    if not grid.exists():
        return
    try:
        g = json.loads(grid.read_text(encoding="utf-8"))
    except Exception:
        return
    want = g.get("source_sha256")
    if not want:
        return
    src = (g.get("source") or "").strip()
    if not src:
        return
    f = (p["root"] / src) if not os.path.isabs(src) else Path(src)
    if not f.exists():
        f = p["root"] / "audio" / os.path.basename(src)
    if not f.exists():
        r.warn(f"beatgrid.json 记的源音频找不到：{src}")
        return
    h = hashlib.sha256()
    with f.open("rb") as fp:
        for chunk in iter(lambda: fp.read(262144), b""):
            h.update(chunk)
    if h.hexdigest() != want:
        r.fail("音频指纹变了：换曲后必须重跑 beat_grid → bgm_bed → build_timeline --timeline，不能沿用旧 beat-sync.json")
    else:
        r.ok("音频指纹一致：beatgrid 与当前 BGM 同源")

def gate_n3(p: dict, cfg: dict) -> Report:
    r = Report("N3 风格冻结（style-spec + elements + 试镜）")
    if not p["style_spec"].exists():
        r.fail("缺少 style/style-spec.md")
    else:
        t = p["style_spec"].read_text(encoding="utf-8")
        if _has_placeholder(t) or len(t) < 200:
            r.fail("style-spec.md 仍是模板或内容过短")
        else:
            need = ["色板", "字体", "动效", "安全区"]
            missing = [n for n in need if n not in t]
            if missing:
                r.fail(f"style-spec.md 缺少必要小节：{', '.join(missing)}")
            else:
                r.ok("style-spec.md 存在且含色板/字体/动效/字幕安全区")

    elems, err = _load_yaml(p["elements"])
    elems = _list_from_elements(elems)
    if err or not elems:
        r.fail(f"elements.yaml 非法或为空：{err or '空'}")
    else:
        ids = []
        bad = []
        for e in elems:
            if not isinstance(e, dict):
                bad.append(str(e)[:20])
                continue
            eid = e.get("id")
            if not eid:
                bad.append("(缺 id)")
                continue
            ids.append(eid)
            if e.get("kind") not in {"character", "prop", "chart", "effect", "background", "typography"}:
                bad.append(f"{eid}(kind 非法)")
            sample = e.get("sample")
            if not sample:
                bad.append(f"{eid}(缺 sample)")
            else:
                cand = p["root"] / str(sample)
                if ("/" in str(sample) or "." in str(sample).split("/")[-1]) and not cand.exists():
                    bad.append(f"{eid}(sample 不存在: {sample})")
        if len(set(ids)) != len(ids):
            r.fail("elements.yaml 存在重复 id")
        if bad:
            r.fail(f"elements 问题 {len(bad)} 项：{', '.join(bad[:6])}")
        else:
            r.ok(f"elements.yaml：{len(ids)} 个元素，id/kind/sample 合法")

    pilot = p["pilot"]
    pilot_files = [x for x in pilot.glob("*") if x.is_file()] if pilot.exists() else []
    if not pilot_files:
        r.fail("style/pilot/ 没有试镜片段或静帧")
    else:
        r.ok(f"试镜产物：{len(pilot_files)} 个文件")

    if not cfg.get("engine"):
        r.fail("project.toml 未声明 engine")
    else:
        r.ok(f"engine = {cfg.get('engine')}")

    if not p["compliance"].exists():
        r.fail("缺少 compliance.md（合规预检）")
    else:
        ct = p["compliance"].read_text(encoding="utf-8")
        if ct.count("- [x]") + ct.count("- [X]") < 5:
            r.fail("compliance.md 勾选项不足 5 条（模板见 references/08-compliance.md）")
        else:
            r.ok("compliance.md 已填 ≥5 条")
    return r


def gate_n4(p: dict, cfg: dict) -> Report:
    r = Report("N4 关键静帧（storyboard + 静帧）")
    nar = read_json(p["narration_json"])
    if not nar:
        r.fail("缺少 narration.json")
        return r
    sent_ids = [s["id"] for s in nar["sentences"]]
    sent_set = set(sent_ids)

    elems, err = _load_yaml(p["elements"])
    elem_ids = {e["id"] for e in _list_from_elements(elems) if isinstance(e, dict) and e.get("id")}
    sb, err = _load_yaml(p["storyboard"])
    if err or not isinstance(sb, dict):
        r.fail(f"storyboard.yaml 非法：{err or '顶层不是映射'}")
        return r

    kfs = sb.get("keyframes") or []
    kf_ids = [k.get("id") for k in kfs if isinstance(k, dict)]
    if not kfs:
        r.fail("storyboard 没有 keyframes")
    else:
        for k in kfs:
            at = k.get("at_sentence")
            if at not in sent_set:
                r.fail(f"关键帧 {k.get('id')} 的 at_sentence={at} 不在 narration")
            still = k.get("still")
            if not still:
                r.fail(f"关键帧 {k.get('id')} 缺 still")
            elif not (p["root"] / still).exists():
                r.fail(f"关键帧 {k.get('id')} 静帧不存在: {still}")
        r.info(f"keyframes: {len(kfs)} 个")

    shots = sb.get("shots") or []
    by_sent = {}
    shot_issues = []
    for sh in shots:
        if not isinstance(sh, dict):
            continue
        sid = sh.get("sentence")
        if sid not in sent_set:
            shot_issues.append(f"shot 指向未知句 {sid}")
            continue
        by_sent.setdefault(sid, []).append(sh)
        anchors = sh.get("anchor") or []
        if isinstance(anchors, dict):
            anchors = [anchors]
        if not anchors:
            shot_issues.append(f"{sid} 无 anchor")
        for a in anchors:
            eid = a.get("element") if isinstance(a, dict) else a
            if eid not in elem_ids:
                shot_issues.append(f"{sid} anchor 元素未在 elements.yaml: {eid}")
        if sh.get("keyframe") and sh["keyframe"] not in kf_ids:
            shot_issues.append(f"{sid} keyframe={sh['keyframe']} 不存在")
    missing = [s for s in sent_ids if s not in by_sent]
    if missing:
        r.fail(f"{len(missing)} 句没有分镜: {', '.join(missing[:10])}{' ...' if len(missing) > 10 else ''}")
    if shot_issues:
        for x in shot_issues[:10]:
            r.fail(f"shot 问题: {x}")
        if len(shot_issues) > 10:
            r.fail(f"... 另有 {len(shot_issues) - 10} 条 shot 问题")
    if not missing and not shot_issues:
        r.ok(f"{len(sent_ids)} 句分镜全覆盖，anchor 均落在 elements 上")

    # segments coverage
    segs = sb.get("segments") or []
    if len(kfs) > 1:
        if not segs:
            r.fail("有多个关键帧但未定义 segments（相邻关键帧之间的段）")
        else:
            covered = set()
            for s in segs:
                ks = s.get("keyframes") or []
                if isinstance(ks, str):
                    ks = [ks]
                if len(ks) == 2:
                    covered.add((ks[0], ks[1]))
            missing_pairs = []
            for i in range(len(kfs) - 1):
                pair = (kf_ids[i], kf_ids[i + 1])
                if pair not in covered:
                    missing_pairs.append(f"{pair[0]}→{pair[1]}")
            if missing_pairs:
                r.fail(f"segments 未覆盖的相邻关键帧: {', '.join(missing_pairs[:6])}")
            else:
                r.ok(f"segments 覆盖全部 {len(kfs) - 1} 个相邻关键帧")

    board = read_board(p["board"])
    blocking = _board_open(board, types=["meaning", "content"])
    if blocking:
        r.fail(f"仍有 {len(blocking)} 条 meaning/content 批注未关闭")
    else:
        r.ok("meaning/content 批注已清零")

    _scene_lint_check(p, r, "N4")
    return r


def gate_n5(p: dict, cfg: dict) -> Report:
    r = Report("N5 动画初版（按章成片 + 抽帧 QA）")
    tl = _load_timeline(p)
    if not tl:
        r.fail("缺少 timeline.json（先 build_timeline.py --timeline）")
        return r
    chapters = tl.get("chapters", [])
    missing_ch = []
    for ch in chapters:
        num = "".join(c for c in ch["id"] if c.isdigit()) or "01"
        f = p["out"] / f"chapter-{int(num):02d}.mp4"
        if not f.exists():
            missing_ch.append(f.name)
    if missing_ch:
        r.fail(f"缺少章成片: {', '.join(missing_ch)}")
    else:
        r.ok(f"章成片齐全：{len(chapters)} 个 chapter-*.mp4")

    qa_files = sorted((p["out"]).glob("qa-*.json"))
    if not qa_files:
        r.fail("没有抽帧 QA 报告（先跑 qa_frames.py，输出 out/qa-*.json）")
    else:
        bad = []
        for qf in qa_files:
            data = read_json(qf) or {}
            fails = data.get("fails") or []
            if fails:
                bad.append(f"{qf.name}({len(fails)} FAIL)")
        if bad:
            r.fail(f"QA 报告有 FAIL：{', '.join(bad)}")
        else:
            r.ok(f"QA 报告 {len(qa_files)} 份，零 FAIL")

    est = tl.get("estimated_sentences") or []
    if est:
        r.fail(f"{len(est)} 句没有配音（estimated），N5 前必须完成配音并重跑 --timeline")
    else:
        r.ok("时间轴无估算句（全部有配音）")

    board = read_board(p["board"])
    blocking = _board_open(board, types=["meaning", "content", "motion"])
    if blocking:
        r.fail(f"仍有 {len(blocking)} 条 meaning/content/motion 批注未关闭")
    else:
        r.ok("meaning/content/motion 批注已清零")

    if not (p["root"] / "video" / ".tsc-ok").exists():
        r.warn("未见 video/.tsc-ok：请在改完场景后跑 npx tsc --noEmit 并写入该标记文件")
    else:
        r.ok("tsc 检查标记存在")

    _scene_lint_check(p, r, "N5")
    _motion_sync_check(p, r)
    _audio_fingerprint_check(p, r)

    sweep = p["out"] / "layout-audit-sweep.json"
    if not sweep.exists():
        r.fail("缺少 out/layout-audit-sweep.json：渲染前必须跑 layout_audit.py --project . --sweep 0.5 --json out/layout-audit-sweep.json")
    else:
        try:
            items = json.loads(sweep.read_text(encoding="utf-8")) or []
        except Exception:
            items = None
        if items is None:
            r.fail("out/layout-audit-sweep.json 不是合法 JSON")
        elif items:
            r.fail(f"0.5s 密集排版体检仍有 {len(items)} 条（修完再渲；见 out/layout-audit-sweep.json）")
        else:
            r.ok("0.5s 密集排版体检 0 条")

    # 卡点（v0.5.0）：开了节拍量化就必须有 out/beat-sync.json 且切点全在小节线上
    if cfg.get("quantize") or cfg.get("beat_bpm"):
        bs = p["out"] / "beat-sync.json"
        if not bs.exists():
            r.fail("开了 beat_bpm/quantize 但缺少 out/beat-sync.json：请用 build_timeline.py --timeline（会读 project.toml 的 beat_bpm 自动量化）")
        else:
            try:
                rep = json.loads(bs.read_text(encoding="utf-8"))
            except Exception:
                rep = None
            if not rep:
                r.fail("out/beat-sync.json 不是合法 JSON")
            else:
                off = [x for x in rep.get("segments", []) if abs(x.get("off_bar_ms", 0)) >= 2]
                if off:
                    r.fail(f"{len(off)} 个切点没落在小节线上（先修量化，再渲）: " + ", ".join(x["id"] for x in off[:6]))
                else:
                    r.ok(f"卡点：{len(rep.get('segments', []))} 个切点全部落在小节线上（{rep.get('grid', {}).get('bpm')} BPM，"
                         f"{rep.get('grid', {}).get('bars')} 小节）")
                bg = p["root"] / "audio" / "beatgrid.json"
                if cfg.get("bgm_source") and not bg.exists():
                    r.fail("bgm_source 已配置但缺 audio/beatgrid.json：先跑 beat_grid.py --audio <曲目> --out audio/beatgrid.json")
                elif cfg.get("bgm_source") and bg.exists():
                    if not (p["root"] / "audio" / "bgm.wav").exists():
                        r.fail("缺 audio/bgm.wav：先跑 bgm_bed.py 按小节线铺床")
                    else:
                        r.ok("外部 BGM 床存在（audio/bgm.wav + beatgrid.json）")
    return r


def gate_n6(p: dict, cfg: dict) -> Report:
    r = Report("N6 成片放行（final）")
    approvals = (read_json(p["approvals"]) or {}).get("approvals", [])
    have = {a.get("node") for a in approvals}
    missing_nodes = [n for n in ["N1", "N2", "N3", "N4", "N5"] if n not in have]
    if missing_nodes:
        r.fail(f"缺少节点点头记录：{', '.join(missing_nodes)}")
    else:
        r.ok("N1–N5 点头记录齐全")
    forced = [a for a in approvals if a.get("gate") == "FORCED"]
    if forced:
        r.warn(f"{len(forced)} 条点头为 --force 通过，请确认")

    board = read_board(p["board"])
    blocking = _board_open(board, types=["meaning", "content", "compliance"])
    if blocking:
        r.fail(f"仍有 {len(blocking)} 条 meaning/content/compliance 批注 open")
    else:
        r.ok("阻塞类批注已清零")

    finals = sorted(p["out"].glob("final*.mp4"))
    if not finals:
        r.fail("out/ 下没有 final*.mp4")
    else:
        f = finals[0]
        target = cfg.get("target_seconds") or 0
        dur = _ffprobe_duration(f)
        if dur is None:
            r.warn(f"无法用 ffprobe 读时长: {f.name}")
        elif target:
            lo, hi = target * 0.85, target * 1.15
            if not (lo <= dur <= hi):
                r.fail(f"成片时长 {dur:.1f}s 不在目标 {target}s ±15% 窗内")
            else:
                r.ok(f"成片时长 {dur:.1f}s 落在目标 {target}s ±15% 内")
        sz = _video_size(f)
        if sz:
            r.info(f"成片分辨率 {sz[0]}x{sz[1]} @ {sz[2]}")
            res = str(cfg.get("resolution", "1920x1080")).lower()
            if res and f"{sz[0]}x{sz[1]}" != res:
                r.warn(f"成片分辨率与 project.toml ({res}) 不一致")

    for fn, label in (("captions.srt", "字幕"), ("publish.md", "发布文案")):
        if not (p["out"] / fn).exists():
            r.fail(f"缺少 out/{fn}（{label}）")
        else:
            r.ok(f"out/{fn} 存在")
    if not p["compliance"].exists():
        r.fail("缺少 compliance.md")
    else:
        r.ok("compliance.md 存在")

    qa_files = sorted((p["out"]).glob("qa-*.json"))
    bad = [q.name for q in qa_files if (read_json(q) or {}).get("fails")]
    if not qa_files:
        r.fail("没有 QA 报告")
    elif bad:
        r.fail(f"QA 报告仍有 FAIL：{', '.join(bad)}")
    else:
        r.ok(f"{len(qa_files)} 份 QA 报告零 FAIL")
    return r


GATES = {"N1": gate_n1, "N2": gate_n2, "N3": gate_n3, "N4": gate_n4, "N5": gate_n5, "N6": gate_n6}


# ---------------------------------------------------------------- commands

def cmd_doctor(p: dict, cfg: dict) -> int:
    r = Report("doctor 环境检查")
    v = sys.version_info
    if v.major == 3 and v.minor >= 9:
        r.ok(f"Python {v.major}.{v.minor}.{v.micro}")
    else:
        r.fail(f"Python {v.major}.{v.minor} 过低，需要 3.9+")
    for tool in ("ffmpeg", "ffprobe", "node", "npx"):
        path = shutil.which(tool)
        if path:
            r.ok(f"{tool}: {path}")
        elif tool in ("ffmpeg", "ffprobe"):
            r.fail(f"缺少 {tool}")
        else:
            r.warn(f"缺少 {tool}（渲染阶段才需要）")
    # H.264 编码器：不少发行版 ffmpeg 没编进 libx264，拼接/成片会直接失败
    ff = ffmpeg_bin()
    try:
        enc = subprocess.run([ff, "-hide_banner", "-encoders"],
                             capture_output=True, text=True, timeout=20).stdout or ""
    except Exception:
        enc = ""
    if re.search(r"\blibx264\b", enc):
        r.ok(f"ffmpeg 可用 libx264: {ff}")
    else:
        r.fail(f"当前 ffmpeg 没有 libx264（{ff}）：拼接/成片会失败。"
               "可 pip install imageio-ffmpeg，或设 VV_FFMPEG=/path/to/ffmpeg")
    # 可选 TTS 后端
    try:
        import edge_tts  # noqa: F401
        r.ok("edge-tts 可用（可做草声/无 DEEPSEEK_API_KEY 时的句级配音）")
    except Exception:
        r.warn("未安装 edge-tts：pip install edge-tts（无 DEEPSEEK_API_KEY 时的备选配音）")
    try:
        import yaml  # noqa: F401
        r.ok("PyYAML 可用")
    except Exception:
        r.warn("未安装 PyYAML：脚本会用内置简化 YAML 解析（建议 pip install pyyaml）")
    if os.environ.get("DEEPSEEK_API_KEY"):
        r.ok("DEEPSEEK_API_KEY 已设置")
    else:
        r.warn("DEEPSEEK_API_KEY 未设置（scripts/ds.py 需要它）")
    if p["root"].exists():
        r.ok(f"工程目录: {p['root']}")
        for key, label in (("brief", "brief"), ("narration_md", "narration"),
                           ("style_spec", "style-spec"), ("elements", "elements"),
                           ("storyboard", "storyboard")):
            (r.ok if p[key].exists() else r.warn)(f"{label}: {'存在' if p[key].exists() else '尚未创建'}")
    else:
        r.fail(f"工程目录不存在: {p['root']}")
    if shutil.which("claude"):
        r.ok("claude CLI 可用")
    return r.dump()


def cmd_board(p: dict) -> int:
    board = read_board(p["board"])
    if not board:
        print("看板为空")
        return 0
    from collections import Counter
    st = Counter(x.get("status", "?") for x in board)
    tp = Counter(x.get("type", "?") for x in board)
    print(f"看板：{len(board)} 条 | " + " ".join(f"{k}={v}" for k, v in st.items()))
    print("类型：" + " ".join(f"{k}={v}" for k, v in tp.items()))
    opens = [x for x in board if x.get("status") == "open"]
    if opens:
        print("open 条目：")
        for x in opens[:30]:
            print(f"  - [{x.get('id')}] {x.get('stage')} {x.get('target', '')} "
                  f"({x.get('type')}) {str(x.get('note', ''))[:60]}")
        if len(opens) > 30:
            print(f"  ... 另有 {len(opens) - 30} 条")
    return 0


def main() -> None:
    ap = argparse.ArgumentParser(description="vibe-video-deepseek 门禁与终检")
    ap.add_argument("--project", required=True)
    ap.add_argument("--node", choices=["N1", "N2", "N3", "N4", "N5", "N6"])
    ap.add_argument("--approve", action="store_true")
    ap.add_argument("--by", default="")
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--final", action="store_true")
    ap.add_argument("--doctor", action="store_true")
    ap.add_argument("--board", action="store_true")
    args = ap.parse_args()

    p = project_paths(Path(args.project))
    cfg = load_toml(p["project_toml"]) if p["project_toml"].exists() else {}

    if args.doctor:
        sys.exit(cmd_doctor(p, cfg))
    if args.board:
        sys.exit(cmd_board(p))
    if args.final:
        rep = gate_n6(p, cfg)
        code = rep.dump()
        sys.exit(code)
    if not args.node:
        ap.print_help()
        sys.exit(0)

    rep = GATES[args.node](p, cfg)
    code = rep.dump()
    if not args.approve:
        sys.exit(code)

    if not args.by.strip():
        die("--approve 需要 --by '用户原话/批注'（记录谁点的头）")
    if code != 0 and not args.force:
        print("[拒绝] 门未通过，不允许记录点头。修完重跑；确需越过用 --force（会留痕）。")
        sys.exit(1)
    approvals_path = p["approvals"]
    data = read_json(approvals_path) or {"approvals": []}
    data.setdefault("approvals", []).append({
        "node": args.node,
        "by": args.by.strip(),
        "at": datetime.now(TZ).isoformat(timespec="seconds"),
        "gate": "PASS" if code == 0 else "FORCED",
    })
    write_json(approvals_path, data)
    print(f"[ok] 已记录 {args.node} 点头：{args.by.strip()}"
          f"{'（FORCED）' if code != 0 else ''}")
    sys.exit(0)


if __name__ == "__main__":
    main()
