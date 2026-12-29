#!/usr/bin/env python3
"""edge-tts 句级配音（备选后端）：无 DEEPSEEK_API_KEY 或做草声时使用。

特性：
  - 逐句合成（按 narration.json 的句子），句级幂等：text_hash 没变就跳过（改稿只重配改过的句）
  - 同时产出字级时间戳 audio/word-timings.json（edge-tts 的 WordBoundary，毫秒）
  - 输出 24k 单声道 16-bit wav 到 audio/clips/<id>.wav，更新 audio/manifest.json
  - 依赖：pip install edge-tts；需要 ffmpeg（自动选择带 libx264/可用的 ffmpeg）

用法：
  python3 $T/scripts/tts_edge.py --project $P                       # 全量（幂等）
  python3 $T/scripts/tts_edge.py --project $P --only c05-s006 --force
  python3 $T/scripts/tts_edge.py --project $P --voice zh-CN-YunxiNeural --rate +8%

注意：
  - 绑定 system python 与 pyenv python 的 site-packages 可能不同；
    哪个解释器装了 edge-tts 就用哪个跑（如 /usr/bin/python3 scripts/tts_edge.py ...）。
  - 商用/发布前确认平台对 AI 合成语音的标注要求（见 references/08-compliance.md）。
"""
from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import os
import subprocess
import sys
import tempfile
import wave
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
try:
    from vvcommon import ffmpeg_bin
except Exception:  # pragma: no cover
    import shutil

    def ffmpeg_bin() -> str:
        return shutil.which("ffmpeg") or "ffmpeg"


def sha1(t: str) -> str:
    return "sha1:" + hashlib.sha1(t.encode("utf-8")).hexdigest()[:16]


async def synth_one(text: str, voice: str, rate: str, out_wav: Path, retries: int = 4):
    try:
        import edge_tts  # type: ignore
    except Exception as e:  # pragma: no cover
        raise SystemExit("缺少 edge-tts：pip install edge-tts（并确认用的是装了它的解释器）") from e

    for attempt in range(retries):
        try:
            com = edge_tts.Communicate(text, voice, rate=rate, boundary="WordBoundary")
            audio = bytearray()
            words = []
            async for ch in com.stream():
                if ch["type"] == "audio":
                    audio.extend(ch["data"])
                elif ch["type"] == "WordBoundary":
                    words.append({"w": ch["text"],
                                  "t": int(ch["offset"] / 10000),
                                  "d": int(ch["duration"] / 10000)})
            if len(audio) < 1000:
                raise RuntimeError("empty audio")
            with tempfile.NamedTemporaryFile(suffix=".mp3", delete=False) as f:
                f.write(bytes(audio))
                mp3 = f.name
            try:
                subprocess.run([ffmpeg_bin(), "-y", "-loglevel", "error", "-i", mp3,
                                "-ar", "24000", "-ac", "1", "-c:a", "pcm_s16le", str(out_wav)],
                               check=True)
            finally:
                os.unlink(mp3)
            with wave.open(str(out_wav), "rb") as w:
                dur_ms = int(round(w.getnframes() * 1000 / w.getframerate()))
            return dur_ms, words
        except Exception:
            if attempt == retries - 1:
                raise
            await asyncio.sleep(1.5 * (attempt + 1))


def main() -> None:
    ap = argparse.ArgumentParser(description="edge-tts 句级配音（备选后端）")
    ap.add_argument("--project", required=True)
    ap.add_argument("--voice", default="zh-CN-YunxiNeural")
    ap.add_argument("--rate", default="+8%")
    ap.add_argument("--parallel", type=int, default=4)
    ap.add_argument("--only", default="", help="逗号分隔的句 id；只重配这些句")
    ap.add_argument("--force", action="store_true", help="忽略 text_hash 缓存强制重配")
    a = ap.parse_args()

    p = Path(a.project).resolve()
    nar_path = p / "script/narration.json"
    if not nar_path.exists():
        raise SystemExit(f"缺少 {nar_path}（先跑 build_timeline.py --script）")
    nar = json.loads(nar_path.read_text(encoding="utf-8"))
    clips_dir = p / "audio/clips"
    clips_dir.mkdir(parents=True, exist_ok=True)
    man_path = p / "audio/manifest.json"
    man = json.loads(man_path.read_text(encoding="utf-8")) if man_path.exists() else {"clips": []}
    old = {c["id"]: c for c in man.get("clips", [])}
    only = {x.strip() for x in a.only.split(",") if x.strip()}

    todo = []
    for s in nar["sentences"]:
        sid, text = s["id"], s["text"]
        h = sha1(text)
        c = old.get(sid)
        if not a.force and sid not in only and c and c.get("text_hash") == h and (p / "audio" / c["file"]).exists():
            continue
        todo.append((s, h))

    def work(item):
        s, h = item
        wav = clips_dir / f"{s['id']}.wav"
        dur, words = asyncio.run(synth_one(s["text"], a.voice, a.rate, wav))
        (clips_dir / f"{s['id']}.txt").write_text(s["text"] + "\n", encoding="utf-8")
        return {"id": s["id"], "file": f"clips/{s['id']}.wav", "duration_ms": dur,
                "text_hash": h, "words": words}

    results = {}
    if todo:
        with ThreadPoolExecutor(max_workers=a.parallel) as ex:
            for r in ex.map(work, todo):
                results[r["id"]] = r
                print(f"[tts] {r['id']} {r['duration_ms']}ms words={len(r['words'])}", flush=True)

    wt_path = p / "audio/word-timings.json"
    wt = json.loads(wt_path.read_text(encoding="utf-8")) if wt_path.exists() else {}
    new_clips = []
    for s in nar["sentences"]:
        sid = s["id"]
        c = results.get(sid) or old.get(sid)
        if not c:
            print(f"[FAIL] missing clip {sid}")
            sys.exit(1)
        words = c.get("words")
        if words is None and sid not in wt and (p / "audio" / c["file"]).exists():
            pass  # 旧片段没有字级时间：可选补配该句重新拿 WordBoundary
        elif words is not None:
            wt[sid] = words
        new_clips.append({k: c[k] for k in ("id", "file", "duration_ms", "text_hash")})

    wt_path.write_text(json.dumps(wt, ensure_ascii=False, indent=1), encoding="utf-8")
    man = {"lang": nar.get("lang", "zh"),
           "voice": {"provider": "edge", "voice_id": a.voice, "rate": a.rate},
           "clips": new_clips}
    man_path.write_text(json.dumps(man, ensure_ascii=False, indent=2), encoding="utf-8")
    total = sum(c["duration_ms"] for c in new_clips)
    print(f"[done] clips={len(new_clips)} speech={total / 1000:.1f}s (new={len(results)})")


if __name__ == "__main__":
    main()
