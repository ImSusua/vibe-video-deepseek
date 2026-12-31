#!/usr/bin/env python3
"""画面-旁白同步率检查（吸收自 DeepSeek Harness 插件 dsh-lovideo 的 quality.js / stillSentences）。

量法：把每段视频缩成小灰度图，每 0.2 秒取一帧（5 fps），相邻两帧有一小块像素变了就算「这一步在动」。
一句旁白说话期间，在动的步数不到四分之一，就是「话在说、画面停着」。
这种静止句的时长占到本段旁白三分之一以上 → 该段 FAIL（退回补动作）。

用法：
  python3 motion_sync.py --project $P                 # 用 $P/timeline.json + $P/out/seg-XXX.mp4
  python3 motion_sync.py --project $P --video out/final.mp4   # 用成片按段区间切
  python3 motion_sync.py --project $P --json out/motion-sync.json
  python3 motion_sync.py --project $P --min-share 0.25 --reject 0.34   # 调阈值

退出码：0 全过；1 有段被退回；2 输入缺失。
"""
import argparse
import json
import os
import shutil
import subprocess
import sys

MOTION_FPS = 5          # 每 0.2 秒一帧
MOTION_EDGE = 160       # 长边缩到 160
MOTION_PIXEL = 8        # 像素差 > 8 算变了
MOTION_AREA = 0.0005    # 变了的像素占画面 > 0.05% 算「在动」
MOTION_MIN_SHARE = 0.25  # 句内动步占比 < 25% 算静止句
MOTION_MIN_SENTENCE_S = 1.5  # 短于 1.5 秒的句子不判
MOTION_REJECT_SHARE = 1 / 3  # 静止句时长 / 本段旁白 ≥ 1/3 → 退回

FF = None


def ffmpeg_bin():
    global FF
    if FF:
        return FF
    FF = shutil.which("ffmpeg")
    if not FF:
        try:
            import imageio_ffmpeg
            FF = imageio_ffmpeg.get_ffmpeg_exe()
        except Exception:
            pass
    return FF


def gray_frames(video, start_s=None, dur_s=None, w=160, h=90):
    """抽 5fps 灰度小图，返回 numpy (n, h*w) uint8。"""
    import numpy as np
    cmd = [ffmpeg_bin(), "-v", "error"]
    if start_s is not None:
        cmd += ["-ss", f"{start_s:.3f}"]
    if dur_s is not None:
        cmd += ["-t", f"{dur_s:.3f}"]
    cmd += ["-i", video, "-vf", f"fps={MOTION_FPS},scale={w}:{h}", "-f", "rawvideo", "-pix_fmt", "gray", "-"]
    raw = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if raw.returncode != 0:
        raise RuntimeError("ffmpeg 抽帧失败: " + raw.stderr.decode("utf-8", "ignore")[-200:])
    buf = np.frombuffer(raw.stdout, dtype=np.uint8)
    n = buf.size // (w * h)
    return buf[: n * w * h].reshape(n, w * h)


def motion_steps(gray):
    """相邻两帧之间画面动没动：返回 bool 列表。"""
    import numpy as np
    if gray.shape[0] < 2:
        return []
    a = gray[:-1].astype(np.int16)
    b = gray[1:].astype(np.int16)
    changed = (np.abs(a - b) > MOTION_PIXEL).sum(axis=1)
    floor = gray.shape[1] * MOTION_AREA
    return [bool(x > floor) for x in changed]


def still_sentences(steps, sentences, seg_start_s, seg_dur_s, min_share, min_len):
    """段内静止句：句内动步占比 < min_share 且句长 ≥ min_len。返回 (still, spoken, frozen)。"""
    still = []
    spoken = 0.0
    frozen = 0.0
    for s in sentences:
        begin = max(0.0, s["start_ms"] / 1000.0 - seg_start_s)
        end = min(seg_dur_s, s["end_ms"] / 1000.0 - seg_start_s)
        if end - begin < min_len:
            continue
        i0 = int(begin * MOTION_FPS)
        i1 = int(end * MOTION_FPS) + 1
        span = steps[i0:i1]
        if not span:
            continue
        spoken += end - begin
        share = sum(1 for x in span if x) / len(span)
        if share < min_share:
            still.append({"id": s.get("id"), "text": s.get("text", ""), "share": round(share, 3),
                          "start_s": round(s["start_ms"] / 1000.0, 2), "end_s": round(s["end_ms"] / 1000.0, 2)})
            frozen += end - begin
    return still, spoken, frozen


def main():
    ap = argparse.ArgumentParser(description="画面-旁白同步率检查（静止句占比）")
    ap.add_argument("--project", default=".", help="分集工程目录")
    ap.add_argument("--timeline", default=None, help="默认 <project>/timeline.json")
    ap.add_argument("--video", default=None, help="成片；不给则用 <project>/out/seg-XXX.mp4")
    ap.add_argument("--json", default=None, help="输出 JSON 路径")
    ap.add_argument("--min-share", type=float, default=MOTION_MIN_SHARE)
    ap.add_argument("--reject", type=float, default=MOTION_REJECT_SHARE)
    ap.add_argument("--min-len", type=float, default=MOTION_MIN_SENTENCE_S)
    a = ap.parse_args()

    P = os.path.abspath(a.project)
    tl_path = a.timeline or os.path.join(P, "timeline.json")
    if not os.path.exists(tl_path):
        print(f"[motion_sync] 找不到 {tl_path}", file=sys.stderr)
        return 2
    if not ffmpeg_bin():
        print("[motion_sync] 没有 ffmpeg", file=sys.stderr)
        return 2
    tl = json.load(open(tl_path, encoding="utf-8"))
    by_id = {s["id"]: s for s in tl.get("sentences", [])}

    out = {"video": a.video, "fps": MOTION_FPS, "edge": MOTION_EDGE,
           "thresholds": {"pixel": MOTION_PIXEL, "area": MOTION_AREA, "min_share": a.min_share,
                          "reject_share": a.reject, "min_sentence_s": a.min_len},
           "segments": [], "rejected": []}
    failed = 0
    for seg in tl["segments"]:
        sid = seg["id"]
        start_s, end_s = seg["start_ms"] / 1000.0, seg["end_ms"] / 1000.0
        dur = end_s - start_s
        if a.video:
            if not os.path.exists(a.video):
                print(f"[motion_sync] 找不到成片 {a.video}", file=sys.stderr)
                return 2
            gray = gray_frames(a.video, start_s, dur)
        else:
            seg_path = os.path.join(P, "out", f"{sid}.mp4")
            if not os.path.exists(seg_path):
                print(f"[motion_sync] 跳过 {sid}：没有 {seg_path}")
                continue
            gray = gray_frames(seg_path)
        steps = motion_steps(gray)
        sents = [by_id[x] for x in seg.get("sentences", []) if x in by_id]
        still, spoken, frozen = still_sentences(steps, sents, start_s, dur, a.min_share, a.min_len)
        ratio = (frozen / spoken) if spoken else 0.0
        reject = bool(still) and ratio >= a.reject
        rec = {"seg": sid, "dur_s": round(dur, 2), "motion_share": round(sum(steps) / max(1, len(steps)), 3),
               "spoken_s": round(spoken, 2), "frozen_s": round(frozen, 2), "frozen_ratio": round(ratio, 3),
               "still": still, "reject": reject}
        out["segments"].append(rec)
        if reject:
            failed += 1
            out["rejected"].append(sid)
            print(f"=== {sid}  ❌ 静止句占比 {ratio:.0%}（{len(still)} 句）")
            for x in still:
                print(f"    {x['start_s']:6.2f}s 动步 {x['share']:.0%}  「{x['text']}」")
        elif still:
            print(f"=== {sid}  ⚠️ 静止句 {len(still)} 句，占比 {ratio:.0%}（未到退回线）")
            for x in still:
                print(f"    {x['start_s']:6.2f}s 动步 {x['share']:.0%}  「{x['text']}」")

    total = len(out["segments"])
    print(f"[motion_sync] 检查 {total} 段，退回 {failed} 段；阈值 句内动步<{a.min_share:.0%} 且 静止句占比≥{a.reject:.0%}")
    if a.json:
        os.makedirs(os.path.dirname(os.path.abspath(a.json)), exist_ok=True)
        json.dump(out, open(a.json, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        print(f"[motion_sync] -> {a.json}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
