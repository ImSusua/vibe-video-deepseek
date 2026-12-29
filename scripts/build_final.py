#!/usr/bin/env python3
"""成片合成：分段直拼（避免多代编码）→ 旁白/配乐/音效混音 → 烧字幕 → out/final.mp4

前置：
  - out/seg-*.mp4 全部就绪（build_timeline.py --concat 前先渲染段）
  - out/narration.wav（build_timeline.py --voice-mix）
  - audio/bgm.wav、audio/sfx.wav（可选；没有就只混旁白）
  - out/captions.ass（scripts/make_ass.py 生成；没有则--no-burn-subs）

用法：
  python3 $T/scripts/build_final.py --project $P
  python3 $T/scripts/build_final.py --project $P --crf 16 --out out/final.mp4
  python3 $T/scripts/build_final.py --project $P --draft          # 720p 审阅版
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from vvcommon import ffmpeg_bin, load_toml, project_paths  # noqa: E402

COMP = "acompressor=threshold=0.05:ratio=3:attack=4:release=160:makeup=1.6:knee=2.5"


def run(cmd: list, quiet: bool = False) -> subprocess.CompletedProcess:
    if not quiet:
        print("$", " ".join(str(c)[:140] for c in cmd[:8]), "…" if len(cmd) > 8 else "")
    return subprocess.run([str(c) for c in cmd], check=True)


def measure(path: Path) -> tuple[float, float]:
    """返回 (integrated LUFS, true peak dBFS)。"""
    p = subprocess.run([ffmpeg_bin(), "-hide_banner", "-nostats", "-i", str(path),
                        "-filter_complex", "ebur128=peak=true", "-f", "null", "-"],
                       capture_output=True, text=True)
    tail = p.stderr.split("Summary:")[-1]
    i = float(re.search(r"I:\s+(-?[\d.]+)\s+LUFS", tail).group(1))
    tp = float(re.search(r"Peak:\s+(-?[\d.]+)\s+dBFS", tail).group(1))
    return i, tp


def build_audio(root: Path, out: Path, target_i: float) -> Path:
    nar = out / "narration.wav"
    if not nar.exists():
        sys.exit(f"缺少 {nar}（先跑 build_timeline.py --project $P --voice-mix）")
    bgm = root / "audio/bgm.wav"
    sfx = root / "audio/sfx.wav"
    work = root / "audio/.work"
    work.mkdir(parents=True, exist_ok=True)
    ff = ffmpeg_bin()

    # 1) 旁白：温和压缩 + 两遍 loudnorm（目标 target_i / TP -1）
    p = subprocess.run([ff, "-hide_banner", "-nostats", "-i", str(nar), "-af",
                        f"{COMP},loudnorm=I={target_i}:TP=-1:LRA=9:print_format=json",
                        "-f", "null", "-"], capture_output=True, text=True, check=True)
    m = json.loads(re.search(r"\{[^{}]+\}", p.stderr.split("Parsed_loudnorm_0")[-1]).group(0))
    aff = (f"{COMP},loudnorm=I={target_i}:TP=-1:LRA=9:measured_I={m['input_i']}:"
           f"measured_TP={m['input_tp']}:measured_LRA={m['input_lra']}:"
           f"measured_thresh={m['input_thresh']}:offset={m['target_offset']}:"
           "linear=true,aresample=48000")
    nar2 = work / "nar2.wav"
    run([ff, "-y", "-loglevel", "error", "-i", str(nar), "-af", aff, "-ar", "48000",
         "-ac", "2", "-c:a", "pcm_s16le", str(nar2)])
    print(f"[audio] 旁白 {measure(nar2)[0]:.1f} LUFS")

    # 2) 配乐：先线性归一到 -19 LUFS（已归一则≈0dB），再在旁白出现时侧链压低 4–6 dB
    bgd = None
    if bgm.exists():
        bgd = work / "bgd.wav"
        bg_gain = -19.0 - measure(bgm)[0]
        run([ff, "-y", "-loglevel", "error", "-i", str(bgm), "-i", str(nar2), "-filter_complex",
             f"[0:a]aresample=48000,volume={bg_gain:.2f}dB[bgm];[bgm][1:a]sidechaincompress="
             "threshold=0.05:ratio=5:attack=20:release=350[bgd]",
             "-map", "[bgd]", "-c:a", "pcm_s16le", str(bgd)])
        print(f"[audio] 配乐 原始 {measure(bgm)[0]:.1f} LUFS → 归一 {bg_gain:+.1f} dB → 侧链后 {measure(bgd)[0]:.1f} LUFS")

    # 3) 混音：旁白 + 配乐 + 音效（音效略高于配乐）
    if bgd or sfx.exists():
        inputs = ["-i", str(nar2)]
        labels = ["[0:a]"]
        n = 1
        if bgd:
            inputs += ["-i", str(bgd)]
            labels.append(f"[{n}:a]")
            n += 1
        if sfx.exists():
            inputs += ["-i", str(sfx)]
            labels.append(f"[{n}:a]")
            n += 1
        parts = []
        seq = []
        idx = 0
        parts.append("[0:a]aresample=48000[a0]")
        seq.append("[a0]")
        idx = 1
        if bgd:
            parts.append(f"[1:a]aresample=48000[a{idx}]")
            seq.append(f"[a{idx}]")
            idx += 1
        if sfx.exists():
            parts.append(f"[{2 if bgd else 1}:a]aresample=48000,volume=0.85[a{idx}]")
            seq.append(f"[a{idx}]")
            idx += 1
        parts.append(f"{''.join(seq)}amix=inputs={len(seq)}:duration=first:normalize=0[mix]")
        pm = work / "premix.wav"
        run([ff, "-y", "-loglevel", "error"] + inputs + ["-filter_complex", ";".join(parts),
             "-map", "[mix]", "-c:a", "pcm_s16le", str(pm)])
    else:
        pm = nar2
    i_mix, tp_mix = measure(pm)
    gain = target_i - i_mix
    print(f"[audio] 混合 {i_mix:.1f} LUFS / TP {tp_mix:.1f} → 校准 {gain:+.1f} dB")
    mix = out / "mix_audio.wav"
    run([ff, "-y", "-loglevel", "error", "-i", str(pm), "-af",
         f"volume={gain:.2f}dB,alimiter=limit=0.80:attack=5:release=60:level=disabled,aresample=48000",
         "-c:a", "pcm_s16le", "-ar", "48000", "-ac", "2", str(mix)])
    i_fin, tp_fin = measure(mix)
    print(f"[audio] 成片音轨 {i_fin:.1f} LUFS / 真峰 {tp_fin:.1f} dBFS -> {mix}")
    return mix


def main() -> None:
    ap = argparse.ArgumentParser(description="成片合成（直拼 + 混音 + 烧字幕）")
    ap.add_argument("--project", required=True)
    ap.add_argument("--out", default="", help="默认 out/final.mp4")
    ap.add_argument("--crf", type=int, default=16)
    ap.add_argument("--target-i", type=float, default=-14.0)
    ap.add_argument("--draft", action="store_true", help="720p 审阅版（更快）")
    ap.add_argument("--no-burn-subs", action="store_true")
    a = ap.parse_args()

    root = Path(a.project).resolve()
    p = project_paths(root)
    cfg = load_toml(p["project_toml"])
    out = p["out"]
    tl = json.loads(p["timeline"].read_text(encoding="utf-8"))
    segs = tl["segments"]
    missing = [s["id"] for s in segs if not (out / f"{s['id']}.mp4").exists()]
    if missing:
        sys.exit(f"缺少分段成片: {', '.join(missing)}（先渲染）")

    fps = int(cfg.get("fps", 30))
    mix = build_audio(root, out, a.target_i)

    lst = root / "video/.concat_segs.txt"
    lst.parent.mkdir(exist_ok=True)
    lst.write_text("".join(f"file '{(out / (s['id'] + '.mp4')).as_posix()}'\n" for s in segs),
                   encoding="utf-8")

    vf = [f"fps={fps}"]
    ass = out / "captions.ass"
    if not a.no_burn_subs and ass.exists():
        fonts_dir = None
        for cand in (root / "video/assets/fonts", root / "assets/fonts"):
            if cand.is_dir():
                fonts_dir = cand.as_posix()
                break
        vf.append(f"ass=filename='{ass.as_posix()}'" + (f":fontsdir='{fonts_dir}'" if fonts_dir else ""))
    if a.draft:
        vf.append("scale=1280:720:flags=lanczos")
    vf.append("format=yuv420p")

    final = Path(a.out).resolve() if a.out else (out / "final.mp4")
    run([ffmpeg_bin(), "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(lst),
         "-i", str(mix), "-filter_complex", f"[0:v]{','.join(vf)}[v]",
         "-map", "[v]", "-map", "1:a",
         "-c:v", "libx264", "-preset", "medium", "-crf", str(a.crf), "-pix_fmt", "yuv420p",
         "-r", str(fps), "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
         "-shortest", "-movflags", "+faststart", str(final)])

    probe = subprocess.run(["ffprobe", "-v", "error", "-show_entries",
                            "format=duration,size,bit_rate:stream=codec_name,width,height,"
                            "r_frame_rate,sample_rate,channels", "-of", "json", str(final)],
                           capture_output=True, text=True, check=True)
    print(probe.stdout)


if __name__ == "__main__":
    main()
