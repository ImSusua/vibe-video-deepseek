#!/usr/bin/env python3
"""DeepSeek API 客户端（标准库实现）：chat / 视觉 / JSON / TTS / 批量 TTS / ASR / 成本统计。

环境变量: DEEPSEEK_API_KEY（必需）, DEEPSEEK_BASE_URL（可选，默认 https://api.deepseek.com）

示例:
  ds.py chat --model deepseek-flash --think high --system-file sys.txt --prompt-file p.txt --json --out r.json
  ds.py vision --image sheet-01.jpg --image sheet-02.jpg --prompt-file p.txt --json
  ds.py tts --text "一句话。" --voice stella --out clip.wav
  ds.py tts-batch --project /path/ep --voice stella --parallel 4 [--only c01-s001,c01-s002] [--force]
  ds.py asr --audio clip.wav
"""
from __future__ import annotations

import argparse
import base64
import hashlib
import json
import mimetypes
import os
import random
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.request
import wave
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from vvcommon import die, load_toml, project_paths, read_json, write_json  # noqa: E402

TZ = timezone(timedelta(hours=8))
PRICES_CNY_PER_M = {  # 空闲时段（元/百万 token），高峰 ×2
    "deepseek-flash": {"hit": 0.02, "miss": 1.0, "out": 4.0},
    "deepseek-v4-pro": {"hit": 0.15, "miss": 4.5, "out": 13.5},
}
LINKS = {"deepseek-flash": ("deepseek-flash", "deepseek-v4-flash", "deepseek-chat", "deepseek-reasoner"),
         "deepseek-v4-pro": ("deepseek-v4-pro",)}



def _ffmpeg() -> str:
    """优先用带 libx264 的 ffmpeg（与其它脚本一致；没有 vvcommon 时退回 PATH 上的 ffmpeg）。"""
    try:
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        from vvcommon import ffmpeg_bin  # type: ignore
        return ffmpeg_bin()
    except Exception:
        return shutil.which("ffmpeg") or "ffmpeg"


def _base() -> str:
    b = os.environ.get("DEEPSEEK_BASE_URL", "https://api.deepseek.com").rstrip("/")
    if b.endswith("/v1"):
        b = b[:-3]
    return b


def _key() -> str:
    k = os.environ.get("DEEPSEEK_API_KEY", "").strip()
    if not k:
        die("未设置 DEEPSEEK_API_KEY")
    return k


def _price_model(model: str) -> str:
    for canon, aliases in LINKS.items():
        if model in aliases:
            return canon
    return "deepseek-flash"


def _is_peak(now: datetime | None = None) -> bool:
    now = now or datetime.now(TZ)
    if now.weekday() >= 5:
        return False
    return (9 <= now.hour < 12) or (14 <= now.hour < 18)


def _cost(model: str, hit: int, miss: int, out: int) -> tuple[float, bool]:
    p = PRICES_CNY_PER_M[_price_model(model)]
    peak = _is_peak()
    mult = 2.0 if peak else 1.0
    cost = (hit * p["hit"] + miss * p["miss"] + out * p["out"]) / 1e6 * mult
    return cost, peak


def _post(path: str, payload: dict, timeout: int = 600):
    url = _base() + path
    data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(url, data=data, method="POST", headers={
        "Authorization": f"Bearer {_key()}",
        "Content-Type": "application/json",
    })
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.read()
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", "replace")[:800]
        raise RuntimeError(f"HTTP {e.code}: {body}") from None
    except urllib.error.URLError as e:
        raise RuntimeError(f"连接失败: {e}") from None


def _print_stats(model: str, usage: dict) -> None:
    hit = int(usage.get("prompt_cache_hit_tokens", 0) or 0)
    miss = int(usage.get("prompt_cache_miss_tokens", 0) or 0)
    if hit == 0 and miss == 0:
        miss = int(usage.get("prompt_tokens", 0) or 0)
    out = int(usage.get("completion_tokens", 0) or 0)
    total = hit + miss
    rate = (hit / total * 100) if total else 0.0
    cost, peak = _cost(model, hit, miss, out)
    print(f"[ds] model={model} hit={hit} miss={miss} hit_rate={rate:.1f}% out={out} "
          f"cost≈¥{cost:.4f} ({'peak' if peak else 'off-peak'})", file=sys.stderr)


def _image_block(path: Path) -> dict:
    if not path.exists():
        die(f"图片不存在: {path}")
    size = path.stat().st_size
    if size > 2_000_000:
        print(f"[warn] {path.name} 有 {size / 1e6:.1f}MB，建议压到长边 ≤1024px 再传", file=sys.stderr)
    mime = mimetypes.guess_type(path.name)[0] or "image/jpeg"
    b64 = base64.b64encode(path.read_bytes()).decode("ascii")
    return {"type": "image_url", "image_url": {"url": f"data:{mime};base64,{b64}"}}


def cmd_chat(args) -> None:
    model = args.model
    if args.images and _price_model(model) == "deepseek-v4-pro":
        die("deepseek-v4-pro 不支持图像输入；图像任务请用 deepseek-flash")
    prompt = args.prompt or ""
    if args.prompt_file:
        prompt = Path(args.prompt_file).read_text(encoding="utf-8")
    system = args.system or ""
    if args.system_file:
        system = Path(args.system_file).read_text(encoding="utf-8")
    if not prompt and not args.images:
        die("需要 --prompt / --prompt-file（或 --image）")

    messages = []
    if system:
        messages.append({"role": "system", "content": system})
    if args.images:
        blocks = []
        if prompt:
            blocks.append({"type": "text", "text": prompt})
        for img in args.images:
            blocks.append(_image_block(Path(img).expanduser().resolve()))
        messages.append({"role": "user", "content": blocks})
    else:
        messages.append({"role": "user", "content": prompt})

    payload: dict = {
        "model": model,
        "messages": messages,
        "max_tokens": args.max_tokens,
        "stream": False,
    }
    think = args.think
    if think == "off":
        payload["thinking"] = {"type": "disabled"}
        if args.temperature is not None:
            payload["temperature"] = args.temperature
    else:
        payload["thinking"] = {"type": "enabled"}
        payload["reasoning_effort"] = think

    if args.json:
        if "json" not in (prompt + system).lower():
            print("[warn] 提示词里没有出现 \"json\" 字样：DeepSeek JSON Output 要求提示词含 json 并给示例，"
                  "否则可能返回空白。", file=sys.stderr)
        payload["response_format"] = {"type": "json_object"}

    raw = _post("/chat/completions", payload)
    data = json.loads(raw.decode("utf-8"))
    if "choices" not in data:
        die(f"响应异常: {json.dumps(data, ensure_ascii=False)[:400]}")
    msg = data["choices"][0]["message"]
    content = msg.get("content") or ""
    usage = data.get("usage", {})
    _print_stats(model, usage)

    if args.json:
        try:
            parsed = json.loads(content)
            content_out = json.dumps(parsed, ensure_ascii=False, indent=2)
        except Exception:
            print("[warn] 返回内容不是合法 JSON（可能被截断或模型未按格式）："
                  f"len={len(content)}", file=sys.stderr)
            content_out = content
    else:
        content_out = content

    if args.out:
        out = Path(args.out).expanduser().resolve()
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(content_out + "\n", encoding="utf-8")
        print(f"[ok] 已写入 {out}", file=sys.stderr)
    if not args.quiet:
        print(content_out)


def _normalize_wav(src: Path, dst: Path, rate: int = 24000) -> bool:
    """Convert to 24k mono s16 wav if ffmpeg available. Returns True if ffmpeg used."""
    if not shutil.which(_ffmpeg()):
        if src != dst:
            shutil.copyfile(src, dst)
        return False
    tmp = dst.with_suffix(".tmp.wav")
    subprocess.run([_ffmpeg(), "-y", "-loglevel", "error", "-i", str(src),
                    "-ar", str(rate), "-ac", "1", "-c:a", "pcm_s16le", str(tmp)],
                   check=True)
    tmp.replace(dst)
    return True


def cmd_tts(args) -> None:
    text = args.text or ""
    if args.text_file:
        text = Path(args.text_file).read_text(encoding="utf-8")
    text = text.strip()
    if not text:
        die("文本为空")
    if len(text) > 10000:
        die(f"文本 {len(text)} 字符超过单次 10000 字符上限，请按句切分")
    raw = _post("/v1/tools/tts", {"text": text, "voice_id": args.voice, "format": "wav"})
    out = Path(args.out).expanduser().resolve()
    out.parent.mkdir(parents=True, exist_ok=True)
    tmp = out.with_suffix(".raw.wav")
    tmp.write_bytes(raw)
    if shutil.which(_ffmpeg()):
        _normalize_wav(tmp, out)
        tmp.unlink(missing_ok=True)
    else:
        tmp.replace(out)
    dur_ms = ""
    try:
        with wave.open(str(out), "rb") as w:
            dur_ms = f"{w.getnframes() / w.getframerate() * 1000:.0f}ms"
    except Exception:
        pass
    print(f"[ok] {out} ({len(raw) // 1024} KB, {dur_ms}) voice={args.voice}")


def _sha1(text: str) -> str:
    return "sha1:" + hashlib.sha1(text.encode("utf-8")).hexdigest()[:16]


def _tts_one(text: str, voice: str, dest: Path, retries: int = 4) -> int:
    """Synthesize one clip with retry; returns duration ms."""
    last = None
    for attempt in range(1, retries + 1):
        try:
            raw = _post("/v1/tools/tts", {"text": text, "voice_id": voice, "format": "wav"}, timeout=300)
            if len(raw) < 100:
                raise RuntimeError("响应过短")
            tmp = dest.with_suffix(".raw.wav")
            tmp.parent.mkdir(parents=True, exist_ok=True)
            tmp.write_bytes(raw)
            if shutil.which(_ffmpeg()):
                _normalize_wav(tmp, dest)
                tmp.unlink(missing_ok=True)
            else:
                tmp.replace(dest)
            with wave.open(str(dest), "rb") as w:
                return int(round(w.getnframes() * 1000 / w.getframerate()))
        except RuntimeError as e:
            last = e
            msg = str(e)
            if "429" in msg or "503" in msg or "504" in msg or "连接失败" in msg:
                time.sleep(1.5 * attempt + random.random())
                continue
            raise
    raise RuntimeError(f"重试 {retries} 次仍失败: {last}")


def cmd_tts_batch(args) -> None:
    p = project_paths(Path(args.project))
    cfg = load_toml(p["project_toml"]) if p["project_toml"].exists() else {}
    nar = read_json(p["narration_json"])
    if not nar:
        die("缺少 script/narration.json，先运行 build_timeline.py --script")
    voice = args.voice or cfg.get("voice_id") or "stella"
    manifest = read_json(p["manifest"]) or {}
    manifest["lang"] = nar.get("lang", "zh")
    manifest["voice"] = {"provider": "deepseek", "voice_id": voice}
    clips = {c["id"]: c for c in manifest.get("clips", []) if c.get("id")}
    only = set(args.only.split(",")) if args.only else None

    todo = []
    skipped = 0
    for s in nar["sentences"]:
        sid, text = s["id"], s["text"]
        if only and sid not in only:
            continue
        h = _sha1(text)
        entry = clips.get(sid)
        dest = p["clips"] / f"{sid}.wav"
        if not args.force and entry and entry.get("text_hash") == h and dest.exists():
            skipped += 1
            continue
        todo.append((sid, text, h, dest))

    if not todo:
        print(f"[ok] 无需合成（跳过 {skipped} 句，全部命中缓存/manifest）")
        return

    print(f"[tts-batch] voice={voice} 待合成 {len(todo)} 句，跳过 {skipped} 句，并发 {args.parallel}")
    lock = threading.Lock()
    done, failed = [], []

    def work(item):
        sid, text, h, dest = item
        dur = _tts_one(text, voice, dest)
        return sid, h, dur

    with ThreadPoolExecutor(max_workers=args.parallel) as ex:
        futs = {ex.submit(work, it): it for it in todo}
        for fut in as_completed(futs):
            sid, text, h, dest = futs[fut]
            try:
                _, h, dur = fut.result()
                with lock:
                    clips[sid] = {"id": sid, "file": f"clips/{sid}.wav",
                                  "duration_ms": dur, "text_hash": h}
                    done.append((sid, dur))
                print(f"  ok {sid} ({dur}ms)")
            except Exception as e:
                with lock:
                    failed.append((sid, str(e)[:120]))
                print(f"  FAIL {sid}: {str(e)[:160]}")

    order = [s["id"] for s in nar["sentences"]]
    manifest["clips"] = [clips[i] for i in order if i in clips]
    write_json(p["manifest"], manifest)
    print(f"[done] 成功 {len(done)} / 失败 {len(failed)} / 跳过 {skipped}")
    if failed:
        for sid, err in failed:
            print(f"  - {sid}: {err}")
        sys.exit(1)


def cmd_asr(args) -> None:
    audio = Path(args.audio).expanduser().resolve()
    if not audio.exists():
        die(f"音频不存在: {audio}")
    size = audio.stat().st_size
    if size > 8 * 1024 * 1024:
        die(f"音频 {size / 1e6:.1f}MB 超过 8MiB 上限；DeepSeek ASR 单次 ≤120 秒，请切段")
    boundary = "----vvdeepseek" + hashlib.md5(os.urandom(8)).hexdigest()
    mime = mimetypes.guess_type(audio.name)[0] or "audio/wav"
    body = bytearray()
    body += f"--{boundary}\r\n".encode()
    body += f'Content-Disposition: form-data; name="file"; filename="{audio.name}"\r\n'.encode()
    body += f"Content-Type: {mime}\r\n\r\n".encode()
    body += audio.read_bytes()
    body += f"\r\n--{boundary}--\r\n".encode()
    req = urllib.request.Request(_base() + "/v1/tools/asr", data=bytes(body), method="POST", headers={
        "Authorization": f"Bearer {_key()}",
        "Content-Type": f"multipart/form-data; boundary={boundary}",
    })
    try:
        with urllib.request.urlopen(req, timeout=600) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        die(f"HTTP {e.code}: {e.read().decode('utf-8', 'replace')[:400]}")
    print(f"[asr] {data.get('duration_ms', '?')}ms: {data.get('text', '')}")
    if args.out:
        write_json(Path(args.out).expanduser().resolve(), data)


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(description="DeepSeek 客户端（vibe-video-deepseek）")
    sub = ap.add_subparsers(dest="cmd", required=True)

    def add_chat(sp):
        sp.add_argument("--model", default=os.environ.get("DS_MODEL", "deepseek-flash"))
        sp.add_argument("--think", choices=["off", "low", "high", "max"], default="high",
                        help="思考强度；off=关闭思考（此时可用 temperature）")
        sp.add_argument("--system", default="")
        sp.add_argument("--system-file")
        sp.add_argument("--prompt", default="")
        sp.add_argument("--prompt-file")
        sp.add_argument("--image", dest="images", action="append", default=[],
                        help="图片路径，可多次；仅 deepseek-flash 支持")
        sp.add_argument("--json", action="store_true", help="response_format=json_object")
        sp.add_argument("--max-tokens", type=int, default=8192)
        sp.add_argument("--temperature", type=float, default=None)
        sp.add_argument("--out")
        sp.add_argument("--quiet", action="store_true")

    sp = sub.add_parser("chat", help="文本对话")
    add_chat(sp)
    sp.set_defaults(func=cmd_chat)

    sp = sub.add_parser("vision", help="看图对话（deepseek-flash）")
    add_chat(sp)
    sp.set_defaults(func=cmd_chat, model="deepseek-flash")

    sp = sub.add_parser("tts", help="单次文本转语音")
    sp.add_argument("--text", default="")
    sp.add_argument("--text-file")
    sp.add_argument("--voice", default="stella", choices=["stella", "tide"])
    sp.add_argument("--out", required=True)
    sp.set_defaults(func=cmd_tts)

    sp = sub.add_parser("tts-batch", help="按 narration 句级批量合成并更新 manifest")
    sp.add_argument("--project", required=True)
    sp.add_argument("--voice", default="", help="stella | tide（默认读 project.toml）")
    sp.add_argument("--parallel", type=int, default=4)
    sp.add_argument("--only", default="", help="只合成指定句 id（逗号分隔）")
    sp.add_argument("--force", action="store_true")
    sp.set_defaults(func=cmd_tts_batch)

    sp = sub.add_parser("asr", help="语音转文字（≤120s / ≤8MiB）")
    sp.add_argument("--audio", required=True)
    sp.add_argument("--out")
    sp.set_defaults(func=cmd_asr)
    return ap


def main() -> None:
    ap = build_parser()
    args = ap.parse_args()
    try:
        args.func(args)
    except RuntimeError as e:
        die(str(e))
    except KeyboardInterrupt:
        die("已中断", 130)


if __name__ == "__main__":
    main()
