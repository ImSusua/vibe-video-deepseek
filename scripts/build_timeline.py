#!/usr/bin/env python3
"""构建剧本派生数据、时间轴、字幕、混音与拼接。

用法:
  build_timeline.py --project P --script            # narration.md -> narration.json
  build_timeline.py --project P --timeline --captions
  build_timeline.py --project P --captions          # 仅从已有 timeline.json 重出字幕
  build_timeline.py --project P --voice-mix         # 句级 wav -> out/narration.wav
  build_timeline.py --project P --concat --chapter 1
  build_timeline.py --project P --concat --all [--out out/review.mp4]
  build_timeline.py --project P --affected kf-012
"""
from __future__ import annotations

import argparse
import json
import math
import os
import shutil
import subprocess
import sys
import tempfile
import wave
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from vvcommon import (  # noqa: E402
    die, ffmpeg_bin, load_toml, load_yaml_file, parse_narration, project_paths, read_json,
    video_encoder_args, write_json,
)


# ---------------------------------------------------------------- script

def cmd_script(p: dict, args) -> int:
    res = parse_narration(p["narration_md"])
    if res["warnings"]:
        for w in res["warnings"]:
            print(f"[WARN] {w}")
    if res["errors"]:
        for e in res["errors"]:
            print(f"[FAIL] {e}")
        print(f"[result] FAIL: {len(res['errors'])} 个格式错误")
        return 1
    meta = res["meta"]
    out = {
        "title": meta.get("title", p["root"].name),
        "lang": meta.get("lang", "zh"),
        "target_seconds": int(meta.get("target_seconds", 0) or 0),
        "chapters": res["chapters"],
        "sentences": res["sentences"],
    }
    write_json(p["narration_json"], out)
    n = len(out["sentences"])
    print(f"[ok] narration.json: {len(out['chapters'])} 章 / {n} 句 / "
          f"估算 {sum(s['est_ms'] for s in out['sentences']) / 1000:.0f}s")
    return 0


# ---------------------------------------------------------------- timeline

def _sentence_index(sentences: list) -> dict:
    return {s["id"]: i for i, s in enumerate(sentences)}


def build_timeline(p: dict, cfg: dict) -> tuple[dict, list]:
    nar = read_json(p["narration_json"])
    if not nar:
        die("缺少 script/narration.json，先运行 --script")
    sentences = nar["sentences"]
    chapters = nar["chapters"]
    if not sentences:
        die("narration.json 没有句子")

    manifest = read_json(p["manifest"]) or {}
    clip_ms = {c["id"]: int(c["duration_ms"]) for c in manifest.get("clips", []) if c.get("duration_ms")}

    pause_s = int(cfg.get("pause_sentence_ms", 250))
    pause_c = int(cfg.get("pause_chapter_ms", 1200))
    warnings: list = []
    est_ids = [s["id"] for s in sentences if s["id"] not in clip_ms]

    # ---- sentence timing
    t = 0
    sent_times = {}
    chap_times = []
    for ci, ch in enumerate(chapters):
        ch_sents = [s for s in sentences if s["chapter"] == ch["id"]]
        if not ch_sents:
            warnings.append(f"章 {ch['id']} 没有句子")
            continue
        if ci > 0:
            t += pause_c
        c_start = t
        for si, s in enumerate(ch_sents):
            dur = clip_ms.get(s["id"])
            estimated = dur is None
            if dur is None:
                dur = s.get("est_ms") or int(s.get("chars", 0) / 4.5 * 1000)
            sent_times[s["id"]] = {
                "id": s["id"], "chapter": ch["id"], "text": s.get("text", ""),
                "start_ms": t, "end_ms": t + dur, "dur_ms": dur,
                "estimated": estimated, "locked": s.get("locked", False),
            }
            t += dur
            if si < len(ch_sents) - 1:
                t += pause_s
        chap_times.append({"id": ch["id"], "title": ch.get("title", ""),
                           "start_ms": c_start, "end_ms": t})
    total_ms = t
    if total_ms <= 0:
        die("时间轴总时长为 0")
    if chap_times:
        chap_times[-1]["end_ms"] = total_ms

    # ---- storyboard
    sb, sb_err = load_yaml_file(p["storyboard"])
    if sb_err:
        die(f"读取 storyboard 失败: {sb_err}")
    if not isinstance(sb, dict):
        die("storyboard.yaml 顶层应为映射")
    kfs_in = sb.get("keyframes") or []
    if not kfs_in:
        die("storyboard.yaml 没有 keyframes")
    for k in kfs_in:
        if k.get("at_sentence") not in sent_times:
            die(f"关键帧 {k.get('id')} 的 at_sentence={k.get('at_sentence')} 不在 narration 里")
    kfs = sorted(kfs_in, key=lambda k: _sentence_index(sentences)[k["at_sentence"]])
    kf_by_id = {}
    for k in kfs:
        kf_by_id[k["id"]] = {
            "id": k["id"], "at_sentence": k["at_sentence"],
            "start_ms": sent_times[k["at_sentence"]]["start_ms"],
            "still": k.get("still", ""), "screen_text": k.get("screen_text", ""),
        }

    explicit = {}
    for seg in (sb.get("segments") or []):
        k_ids = seg.get("keyframes") or []
        if isinstance(k_ids, str):
            k_ids = [k_ids]
        if len(k_ids) != 2:
            warnings.append(f"段 {seg.get('id')} 的 keyframes 应为 [from, to]，已忽略")
            continue
        explicit[(k_ids[0], k_ids[1])] = seg

    segments = []
    ordered = kfs
    for i in range(len(ordered)):
        a = ordered[i]
        b = ordered[i + 1] if i + 1 < len(ordered) else None
        key = (a["id"], b["id"] if b else "__END__")
        exp = explicit.pop(key, None) or explicit.pop((a["id"], b["id"] if b else None), None)
        if exp:
            seg_id = exp.get("id") or f"seg-{i + 1:03d}"
            scene = exp.get("scene")
            motion = exp.get("motion", "")
            auto = False
        else:
            seg_id = f"seg-hold" if b is None else f"seg-auto{i + 1:02d}"
            scene = None
            motion = "静帧停留" if b is None else ""
            auto = True
        start_ms = kf_by_id[a["id"]]["start_ms"]
        end_ms = kf_by_id[b["id"]]["start_ms"] if b else total_ms
        if end_ms <= start_ms:
            warnings.append(f"段 {seg_id} 时长 <= 0（关键帧顺序有误）")
            continue
        sents_in = [sid for sid, st in sent_times.items() if start_ms <= st["start_ms"] < end_ms]
        segments.append({
            "id": seg_id, "from_kf": a["id"], "to_kf": (b["id"] if b else None),
            "scene": scene, "motion": motion, "auto": auto,
            "start_ms": start_ms, "end_ms": end_ms, "dur_ms": end_ms - start_ms,
            "sentences": sents_in,
        })

    if explicit:
        warnings.append(f"storyboard 中有 {len(explicit)} 条 segments 的 keyframes 与关键帧顺序对不上，已忽略")
    if [k["id"] for k in ordered][0] != kfs[0]["id"]:
        warnings.append("第一个关键帧不在第一句")

    # chapter boundary check (needed for --concat --chapter)
    first_sentence_of_chapter = {}
    for ch in chapters:
        ch_sents = [s["id"] for s in sentences if s["chapter"] == ch["id"]]
        if ch_sents:
            first_sentence_of_chapter[ch["id"]] = ch_sents[0]
    kf_at = {k["at_sentence"] for k in ordered}
    for ch in chapters:
        fs = first_sentence_of_chapter.get(ch["id"])
        if fs and fs not in kf_at:
            warnings.append(f"章 {ch['id']} 的第一句 {fs} 没有对应关键帧：按章拼接会跨段（建议在章首加一个 keyframe）")

    kf_list = [{"id": k["id"], "start_ms": kf_by_id[k["id"]]["start_ms"],
                "still": kf_by_id[k["id"]]["still"]} for k in ordered]

    timeline = {
        "slug": cfg.get("slug", ""), "title": cfg.get("title", ""),
        "fps": int(cfg.get("fps", 30)),
        "resolution": cfg.get("resolution", "1920x1080"),
        "total_ms": total_ms,
        "total_frames": math.ceil(total_ms * int(cfg.get("fps", 30)) / 1000),
        "chapters": chap_times,
        "sentences": [sent_times[s["id"]] for s in sentences if s["id"] in sent_times],
        "keyframes": kf_list,
        "segments": segments,
        "estimated_sentences": est_ids,
    }
    return timeline, warnings


def _parse_pre_bars(raw) -> dict:
    """'c03-s006:2,c05-s002:2' 或 {id: 2} → {id: int}（在这些句前插入 N 小节静默，用来放「现场小测」）"""
    if not raw:
        return {}
    if isinstance(raw, dict):
        return {str(k): int(v) for k, v in raw.items()}
    out = {}
    for part in str(raw).split(","):
        part = part.strip()
        if not part:
            continue
        sid, _, n = part.partition(":")
        try:
            out[sid.strip()] = int(n or 1)
        except ValueError:
            continue
    return out


def quantize_timeline(tl: dict, bpm: float, bar_beats: int = 4, sent_div: int = 2,
                       min_gap_ms: int = 60, pre_bars: dict | None = None,
                       tail_bars: int = 0) -> tuple[dict, dict]:
    """把时间轴吸附到 113 这类 BPM 的拍/小节网格（卡点）。

    - 每个**段首句**（= 镜头切点 / 章首）→ 吸到小节线（bar = bar_beats 拍）；
    - 其余句子 → 吸到 sent_div 分音符（默认 1/8 音符），让每句字幕都踩拍出现；
    - 只往后推不往前拉（不会切掉配音），因此总时长会略增；结束时补齐到整小节。

    返回 (新时间轴, 报告)。报告里 seg_offset_ms 全为 0 才算「切点全部落在小节线上」。
    """
    beat = 60000.0 / bpm
    bar = beat * bar_beats
    unit_s = beat / max(1, sent_div)
    order = [s["id"] for s in tl["sentences"]]
    sents = {s["id"]: s for s in tl["sentences"]}
    seg_first = {sg["sentences"][0] for sg in tl["segments"] if sg.get("sentences")}

    pre = pre_bars or {}
    prev_end = 0.0
    report_rows = []
    quiz_rows = []
    for i, sid in enumerate(order):
        s = sents[sid]
        dur = s["dur_ms"]
        nb = int(pre.get(sid, 0))
        if i == 0:
            target = 0.0
        elif nb:
            target = prev_end + nb * bar          # 前置静默：整小节，给「小测／投票」留画面
        else:
            target = prev_end + min_gap_ms
        unit = bar if sid in seg_first else unit_s
        snapped = math.ceil((target - 1e-6) / unit) * unit if target > 0 else 0.0
        if nb:
            quiz_rows.append({"sentence": sid, "bars": nb, "silence_ms": int(round(snapped - prev_end))})
        s["_nat_start"] = s["start_ms"]
        s["start_ms"] = int(round(snapped))
        s["end_ms"] = int(round(snapped + dur))
        report_rows.append({"id": sid, "unit": "bar" if sid in seg_first else f"1/{sent_div}",
                            "start_ms": s["start_ms"], "shift_ms": s["start_ms"] - s["_nat_start"]})
        prev_end = snapped + dur

    total = int(round(math.ceil(prev_end / bar) * bar + max(0, int(tail_bars)) * bar))

    for ch in tl["chapters"]:
        ids = [sid for sid in order if sents[sid]["chapter"] == ch["id"]]
        if ids:
            ch["start_ms"] = int(round(sents[ids[0]]["start_ms"] - int(pre.get(ids[0], 0)) * bar))
            ch["end_ms"] = sents[ids[-1]]["end_ms"]
    kf_start = {}
    for sg in tl.get("segments", []):
        if sg.get("from_kf") and sg.get("sentences"):
            kf_start[sg["from_kf"]] = sents[sg["sentences"][0]]["start_ms"]
    for kf in tl.get("keyframes", []):
        if kf["id"] in kf_start:
            kf["start_ms"] = kf_start[kf["id"]]
    segs = tl["segments"]
    for sg in segs:  # 先全部改起点，再算终点，否则会用到还没更新的下一段起点
        if sg.get("sentences"):
            lead = int(pre.get(sg["sentences"][0], 0)) * bar  # 段首小测：场景从静默的第 1 小节起
            sg["start_ms"] = int(round(sents[sg["sentences"][0]]["start_ms"] - lead))
    for i, sg in enumerate(segs):
        sg["end_ms"] = segs[i + 1]["start_ms"] if i + 1 < len(segs) else total
        sg["dur_ms"] = sg["end_ms"] - sg["start_ms"]
        if sg["dur_ms"] <= 0:
            print(f"[WARN] 量化后段 {sg['id']} 时长 <= 0，请检查段顺序/首句映射")

    tl["total_ms"] = total
    tl["total_frames"] = math.ceil(total * int(tl.get("fps", 30)) / 1000)
    grid = {"bpm": bpm, "beat_ms": round(beat, 2), "bar_beats": bar_beats, "bar_ms": round(bar, 2),
            "sent_div": sent_div, "min_gap_ms": min_gap_ms, "total_ms": total,
            "bars": round(total / bar, 3)}
    seg_report = []
    for sg in segs:
        off = sg["start_ms"] - round(sg["start_ms"] / bar) * bar
        seg_report.append({"id": sg["id"], "start_ms": sg["start_ms"],
                           "bar": round(sg["start_ms"] / bar, 3), "off_bar_ms": int(round(off))})
    for s in tl["sentences"]:
        s.pop("_nat_start", None)
    report = {"ok": all(abs(r["off_bar_ms"]) < 2 for r in seg_report), "grid": grid,
              "segments": seg_report, "sentences": report_rows,
              "quiz_pauses": quiz_rows, "tail_bars": int(tail_bars)}
    return tl, report


def cmd_timeline(p: dict, cfg: dict, args) -> int:
    tl, warnings = build_timeline(p, cfg)
    bpm = float(getattr(args, "quantize_bpm", 0) or cfg.get("beat_bpm", 0) or 0)
    if (getattr(args, "quantize", False) or cfg.get("quantize", False)) and bpm > 0:
        tl, qrep = quantize_timeline(tl, bpm, int(cfg.get("beat_bar_beats", 4)),
                                     int(cfg.get("beat_sent_div", 2)),
                                     int(cfg.get("beat_min_gap_ms", 60)),
                                     _parse_pre_bars(cfg.get("beat_pre_bars")),
                                     int(cfg.get("beat_tail_bars", 0) or 0))
        write_json(p["root"] / "out" / "beat-sync.json", qrep)
        bad = [r for r in qrep["segments"] if abs(r["off_bar_ms"]) >= 2]
        print(f"[beat] {bpm} BPM → {qrep['grid']['bars']} 小节 / {tl['total_ms'] / 1000:.1f}s；"
              f"切点离线 {len(bad)} 个" + ("" if not bad else "（异常）"))
    write_json(p["timeline"], tl)
    for w in warnings:
        print(f"[WARN] {w}")
    est = tl["estimated_sentences"]
    print(f"[ok] timeline.json: {len(tl['chapters'])} 章 / {len(tl['sentences'])} 句 / "
          f"{len(tl['segments'])} 段 / {tl['total_ms'] / 1000:.1f}s / {tl['total_frames']} 帧")
    if est:
        print(f"[WARN] {len(est)} 句没有配音（按字数估算）：{', '.join(est[:8])}"
              f"{' ...' if len(est) > 8 else ''}（N5 前必须消除）")
    # 改稿后检查 manifest hash
    manifest = read_json(p["manifest"]) or {}
    hashes = {c["id"]: c.get("text_hash") for c in manifest.get("clips", [])}
    stale = []
    for s in tl["sentences"]:
        h = hashes.get(s["id"])
        if h and h != _sha1(s.get("text", "")):
            stale.append(s["id"])
    if stale:
        print(f"[WARN] {len(stale)} 句文案已变但配音未重配（text_hash 不符）：{', '.join(stale[:8])}")
    if args.captions:
        cmd_captions(p, tl)
    return 0


def _sha1(text: str) -> str:
    import hashlib
    return "sha1:" + hashlib.sha1(text.encode("utf-8")).hexdigest()[:16]


# ---------------------------------------------------------------- captions

def _fmt_ts(ms: int, sep: str = ",") -> str:
    ms = max(0, int(ms))
    h, ms = divmod(ms, 3600000)
    m, ms = divmod(ms, 60000)
    s, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{s:02d}{sep}{ms:03d}"


def _wrap(text: str, max_chars: int, max_lines: int = 2) -> list:
    text = " ".join(text.split())
    if len(text) <= max_chars:
        return [text]
    puncts = "，。、；：！？,.;:!?"
    if len(text) <= max_chars * max_lines:
        mid = len(text) // 2
        best, best_d = None, 10 ** 9
        for i, ch in enumerate(text):
            if ch in puncts and i < len(text) - 1:
                d = abs(i + 1 - mid)
                if d < best_d:
                    best, best_d = i + 1, d
        if best:
            return [text[:best].strip(), text[best:].strip()]
        return [text[:max_chars], text[max_chars:]]
    lines = []
    while len(text) > max_chars and len(lines) < max_lines - 1:
        cut = max_chars
        for i in range(max_chars, max(1, max_chars // 2), -1):
            if text[i - 1] in puncts:
                cut = i
                break
        lines.append(text[:cut].strip())
        text = text[cut:].strip()
    if text:
        lines.append(text)
    return lines[:max_lines]


def cmd_captions(p: dict, tl: dict | None = None) -> int:
    tl = tl or read_json(p["timeline"])
    if not tl:
        die("缺少 timeline.json，先运行 --timeline")
    lang = "zh"
    nar = read_json(p["narration_json"]) or {}
    if nar.get("lang"):
        lang = nar["lang"]
    max_chars = 16 if lang.startswith("zh") else 42
    out_dir = p["out"]
    out_dir.mkdir(parents=True, exist_ok=True)
    srt_lines, vtt_lines = [], ["WEBVTT", ""]
    for i, s in enumerate(tl["sentences"], 1):
        lines = _wrap(s["text"], max_chars)
        body = "\n".join(lines)
        # 字幕终点不含停顿：end_ms 即句音频终点
        srt_lines += [str(i), f"{_fmt_ts(s['start_ms'])} --> {_fmt_ts(s['end_ms'])}", body, ""]
        vtt_lines += [f"{_fmt_ts(s['start_ms'], '.')} --> {_fmt_ts(s['end_ms'], '.')}", body, ""]
    (out_dir / "captions.srt").write_text("\n".join(srt_lines) + "\n", encoding="utf-8")
    (out_dir / "captions.vtt").write_text("\n".join(vtt_lines) + "\n", encoding="utf-8")
    print(f"[ok] 字幕: {out_dir / 'captions.srt'} ({len(tl['sentences'])} 条) / captions.vtt")
    return 0


# ---------------------------------------------------------------- voice mix

def _normalize_wav(src: Path, dst: Path, rate: int = 24000) -> None:
    """Ensure dst is 24k mono 16-bit s16 wav."""
    try:
        with wave.open(str(src), "rb") as w:
            if (w.getframerate() == rate and w.getnchannels() == 1 and w.getsampwidth() == 2):
                if src != dst:
                    shutil.copyfile(src, dst)
                return
    except Exception:
        pass
    if not ffmpeg_bin():
        die(f"{src} 不是 24k 单声道 16-bit wav，且没有 ffmpeg 可转换")
    subprocess.run([ffmpeg_bin(), "-y", "-loglevel", "error", "-i", str(src),
                    "-ar", str(rate), "-ac", "1", "-c:a", "pcm_s16le", str(dst)], check=True)


def cmd_voice_mix(p: dict, cfg: dict) -> int:
    tl = read_json(p["timeline"])
    if not tl:
        die("缺少 timeline.json，先运行 --timeline")
    manifest = read_json(p["manifest"]) or {}
    files = {c["id"]: c.get("file") for c in manifest.get("clips", [])}
    out_path = p["out"] / "narration.wav"
    p["out"].mkdir(parents=True, exist_ok=True)
    rate = 24000
    tmp = Path(tempfile.mkdtemp(prefix="vv-mix-"))
    try:
        with wave.open(str(out_path), "wb") as out:
            out.setnchannels(1)
            out.setsampwidth(2)
            out.setframerate(rate)
            cur = 0  # ms written
            missing = []
            for s in tl["sentences"]:
                gap = s["start_ms"] - cur
                if gap > 0:
                    out.writeframes(b"\x00\x00" * int(round(gap * rate / 1000)))
                    cur += gap
                rel = files.get(s["id"])
                if not rel:
                    missing.append(s["id"])
                    frames = int(round((s["end_ms"] - s["start_ms"]) * rate / 1000))
                    out.writeframes(b"\x00\x00" * frames)
                    cur = s["end_ms"]
                    continue
                src = (p["audio"] / rel).resolve()
                if not src.exists():
                    missing.append(s["id"])
                    frames = int(round((s["end_ms"] - s["start_ms"]) * rate / 1000))
                    out.writeframes(b"\x00\x00" * frames)
                    cur = s["end_ms"]
                    continue
                norm = tmp / f"{s['id']}.wav"
                _normalize_wav(src, norm, rate)
                with wave.open(str(norm), "rb") as w:
                    data = w.readframes(w.getnframes())
                    dur_ms = int(round(w.getnframes() * 1000 / rate))
                out.writeframes(data)
                cur = s["start_ms"] + dur_ms
            if cur < tl["total_ms"]:
                out.writeframes(b"\x00\x00" * int(round((tl["total_ms"] - cur) * rate / 1000)))
        print(f"[ok] {out_path} ({tl['total_ms'] / 1000:.1f}s, {rate}Hz mono)")
        if missing:
            print(f"[WARN] {len(missing)} 句缺配音，以静音填充: {', '.join(missing[:8])}")
        return 0
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


# ---------------------------------------------------------------- concat

def _res_of(cfg: dict):
    res = str(cfg.get("resolution", "1920x1080")).lower().replace("×", "x")
    try:
        w, h = res.split("x")
        return int(w), int(h)
    except Exception:
        return 1920, 1080


def _make_still_video(still: Path, dur_ms: int, out: Path, cfg: dict) -> None:
    if not still.exists():
        die(f"静帧不存在: {still}")
    w, h = _res_of(cfg)
    fps = int(cfg.get("fps", 30))
    dur = max(dur_ms / 1000.0, 0.04)
    cmd = [ffmpeg_bin(), "-y", "-loglevel", "error", "-loop", "1", "-framerate", str(fps),
           "-t", f"{dur:.3f}", "-i", str(still), "-vf",
           f"scale={w}:{h}:force_original_aspect_ratio=decrease,pad={w}:{h}:(ow-iw)/2:(oh-ih)/2,setsar=1,fps={fps},format=yuv420p",
           *video_encoder_args(), "-pix_fmt", "yuv420p", "-an", str(out)]
    subprocess.run(cmd, check=True)


def cmd_concat(p: dict, cfg: dict, args) -> int:
    if not ffmpeg_bin():
        die("需要 ffmpeg")
    tl = read_json(p["timeline"])
    if not tl:
        die("缺少 timeline.json")
    chapters = tl["chapters"]
    if args.all:
        target_chapters = chapters
        out_file = Path(args.out).resolve() if args.out else (p["out"] / "review.mp4")
    else:
        if not args.chapter:
            die("需要 --chapter N 或 --all")
        target_chapters = [c for c in chapters if c["id"] in (f"c{int(args.chapter):02d}", str(args.chapter))]
        if not target_chapters:
            die(f"找不到章 {args.chapter}（现有: {[c['id'] for c in chapters]}）")
        out_file = Path(args.out).resolve() if args.out else (p["out"] / f"chapter-{int(args.chapter):02d}.mp4")

    segs = []
    for ch in target_chapters:
        selected = [s for s in tl["segments"] if ch["start_ms"] - 1 <= s["start_ms"] < ch["end_ms"]]
        if not selected:
            die(f"章 {ch['id']} 没有可用段")
        # boundary check
        if selected[0]["start_ms"] > ch["start_ms"] + 1:
            die(f"章 {ch['id']} 起始处没有段起点（需在该章首句放一个 keyframe）")
        if selected[-1]["end_ms"] < ch["end_ms"] - 1 and ch is not chapters[-1]:
            die(f"章 {ch['id']} 结束处与下一章不对齐（需在下一章首句放一个 keyframe）")
        segs.extend(selected)

    kf_still = {k["id"]: k.get("still", "") for k in tl.get("keyframes", [])}
    files, missing = [], []
    for s in segs:
        f = p["out"] / f"{s['id']}.mp4"
        if not f.exists():
            if s.get("scene"):
                missing.append(f"{s['id']} (scene: {s['scene']})")
                continue
            still_rel = kf_still.get(s["from_kf"], "")
            still = p["root"] / still_rel if still_rel else None
            if not still or not still.exists():
                missing.append(f"{s['id']} (缺静帧 {still_rel or '未声明'})")
                continue
            _make_still_video(still, s["dur_ms"], f, cfg)
        files.append(f)

    if missing:
        print("[FAIL] 以下段缺少成片，请先渲染（--affected 可查影响面）:")
        for m in missing:
            print("  -", m)
        return 1

    w, h = _res_of(cfg)
    fps = int(cfg.get("fps", 30))
    inputs = []
    fparts = []
    for i, f in enumerate(files):
        inputs += ["-i", str(f)]
        fparts.append(
            f"[{i}:v]fps={fps},scale={w}:{h}:force_original_aspect_ratio=decrease,"
            f"pad={w}:{h}:(ow-iw)/2:(oh-ih)/2,setsar=1,format=yuv420p[v{i}]"
        )
    concat_in = "".join(f"[v{i}]" for i in range(len(files)))
    filt = ";".join(fparts) + f";{concat_in}concat=n={len(files)}:v=1:a=0[outv]"
    out_file.parent.mkdir(parents=True, exist_ok=True)
    cmd = [ffmpeg_bin(), "-y", "-loglevel", "error"] + inputs + [
        "-filter_complex", filt, "-map", "[outv]", "-r", str(fps),
        *video_encoder_args(), "-pix_fmt", "yuv420p",
        "-an", str(out_file),
    ]
    subprocess.run(cmd, check=True)
    print(f"[ok] {out_file} ← {len(files)} 段")
    return 0


# ---------------------------------------------------------------- affected

def cmd_affected(p: dict, args) -> int:
    tl = read_json(p["timeline"])
    if not tl:
        die("缺少 timeline.json")
    target = args.affected
    segs = tl["segments"]
    hits = []
    advice = ""
    if target.startswith("kf-"):
        if target not in [k["id"] for k in tl["keyframes"]]:
            die(f"找不到关键帧 {target}")
        hits = [s for s in segs if s["from_kf"] == target or s["to_kf"] == target]
        advice = "改的是关键帧：重渲它相邻的段（静帧段若 scene 为空会自动重生成）。"
    elif target.startswith("seg-"):
        hits = [s for s in segs if s["id"] == target]
        if not hits:
            die(f"找不到段 {target}")
        advice = "改的是段本身：只重渲该段；若时长变了，重跑 --timeline 后重拼。"
    else:
        hits = [s for s in segs if target in (s.get("sentences") or [])]
        if not hits:
            die(f"找不到 {target}（支持 kf-* / seg-* / 句 id）")
        advice = "改的是句子：若只改文案，重配该句 + --timeline --captions + 重拼（不重渲段）；若句时长变了，后续推进、无需重渲画面。"

    print(f"[affected] {target}")
    for s in hits:
        print(f"  - {s['id']}  {s['start_ms']}ms–{s['end_ms']}ms  scene={s.get('scene') or '静帧'}")
    print(advice)
    return 0


# ---------------------------------------------------------------- main

def main() -> None:
    ap = argparse.ArgumentParser(description="vibe-video-deepseek timeline builder")
    ap.add_argument("--project", required=True)
    ap.add_argument("--script", action="store_true")
    ap.add_argument("--timeline", action="store_true")
    ap.add_argument("--captions", action="store_true")
    ap.add_argument("--voice-mix", action="store_true")
    ap.add_argument("--concat", action="store_true")
    ap.add_argument("--chapter", type=int)
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--out")
    ap.add_argument("--affected", metavar="ID")
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--quantize", action="store_true", help="时间轴吸附到拍/小节网格（卡点）")
    ap.add_argument("--quantize-bpm", type=float, default=0.0)
    args = ap.parse_args()

    p = project_paths(Path(args.project))
    if not p["root"].exists():
        die(f"工程不存在: {p['root']}")
    cfg = load_toml(p["project_toml"]) if p["project_toml"].exists() else {}

    if args.script:
        sys.exit(cmd_script(p, args))
    if args.timeline:
        sys.exit(cmd_timeline(p, cfg, args))
    if args.captions:
        sys.exit(cmd_captions(p, None))
    if args.voice_mix:
        sys.exit(cmd_voice_mix(p, cfg))
    if args.concat:
        sys.exit(cmd_concat(p, cfg, args))
    if args.affected:
        sys.exit(cmd_affected(p, args))
    ap.print_help()


if __name__ == "__main__":
    main()
