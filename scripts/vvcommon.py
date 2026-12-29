"""vibe-video-deepseek common helpers (stdlib only)."""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

try:  # Python 3.11+
    import tomllib
except Exception:  # pragma: no cover
    tomllib = None

ID_RE = re.compile(r"^[a-z]?\d+[-_]s\d+$")
CHAPTER_RE = re.compile(r"^##\s+(c\d+)(?:\s*[·:：\-—]\s*(.*))?$")
SENT_RE = re.compile(r"^([a-z]?\d+[-_]s\d+)\s*\|\s*(.*?)\s*(?:\|\s*\[locked\]\s*)?$")


def die(msg: str, code: int = 2) -> None:
    print(f"[ERROR] {msg}", file=sys.stderr)
    sys.exit(code)


def load_toml(path: Path) -> dict:
    if not path.exists():
        die(f"找不到 {path}")
    raw = path.read_text(encoding="utf-8")
    if tomllib is not None:
        try:
            return tomllib.loads(raw)
        except Exception as e:
            die(f"TOML 解析失败 {path}: {e}")
    # minimal fallback: key = "value" / key = 123
    out: dict = {}
    for line in raw.splitlines():
        line = line.split("#", 1)[0].strip()
        if not line or "=" not in line:
            continue
        k, v = line.split("=", 1)
        v = v.strip()
        if v.startswith('"') and v.endswith('"'):
            out[k.strip()] = v[1:-1]
        elif v in ("true", "false"):
            out[k.strip()] = v == "true"
        else:
            try:
                out[k.strip()] = int(float(v))
            except ValueError:
                out[k.strip()] = v
    return out


def project_paths(project: Path) -> dict:
    p = project.resolve()
    return {
        "root": p,
        "project_toml": p / "project.toml",
        "brief": p / "brief.md",
        "research": p / "research",
        "sources": p / "research" / "sources.md",
        "script": p / "script",
        "narration_md": p / "script" / "narration.md",
        "narration_json": p / "script" / "narration.json",
        "style": p / "style",
        "style_spec": p / "style" / "style-spec.md",
        "elements": p / "style" / "elements.yaml",
        "pilot": p / "style" / "pilot",
        "storyboard": p / "storyboard" / "storyboard.yaml",
        "renders": p / "storyboard" / "renders",
        "audio": p / "audio",
        "manifest": p / "audio" / "manifest.json",
        "clips": p / "audio" / "clips",
        "timeline": p / "timeline.json",
        "review": p / "review",
        "board": p / "review" / "board.jsonl",
        "approvals": p / "review" / "approvals.json",
        "out": p / "out",
        "compliance": p / "compliance.md",
        "publish": p / "out" / "publish.md",
    }


def read_json(path: Path, default=None):
    if not path.exists():
        return default
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return default


def write_json(path: Path, data, indent: int = 2) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=indent) + "\n", encoding="utf-8")


def parse_narration(md_path: Path) -> dict:
    """Parse narration.md -> {meta, chapters, sentences, errors, warnings}."""
    if not md_path.exists():
        die(f"找不到 {md_path}")
    text = md_path.read_text(encoding="utf-8")
    meta: dict = {}
    chapters: list = []
    sentences: list = []
    errors: list = []
    warnings: list = []

    lines = text.splitlines()
    body_start = 0
    if lines and lines[0].strip() == "---":
        for i in range(1, len(lines)):
            if lines[i].strip() == "---":
                for kv in lines[1:i]:
                    if ":" in kv:
                        k, v = kv.split(":", 1)
                        meta[k.strip()] = v.strip()
                body_start = i + 1
                break

    cur_ch = None
    seen = set()
    for raw in lines[body_start:]:
        line = raw.strip()
        if not line:
            continue
        m = CHAPTER_RE.match(line)
        if m:
            cur_ch = m.group(1)
            if cur_ch in [c["id"] for c in chapters]:
                errors.append(f"章 id 重复: {cur_ch}")
            chapters.append({"id": cur_ch, "title": (m.group(2) or "").strip()})
            continue
        m = SENT_RE.match(line)
        if m:
            sid, content = m.group(1), m.group(2).strip()
            locked = "[locked]" in raw
            if locked:
                content = content.replace("[locked]", "").strip()
                content = re.sub(r"\|\s*$", "", content).strip()
            if sid in seen:
                errors.append(f"句 id 重复: {sid}")
            seen.add(sid)
            if cur_ch is None:
                errors.append(f"句 {sid} 出现在任何章之前")
                cur_ch = "c00"
            elif not sid.startswith(cur_ch + "-"):
                warnings.append(f"句 {sid} 不在章 {cur_ch} 下（前缀不一致）")
            if not content:
                errors.append(f"句 {sid} 内容为空")
            chars = len(re.sub(r"\s+", "", content))
            if chars > 60:
                errors.append(f"句 {sid} 过长（{chars} 字 > 60），必须拆句")
            elif chars > 40:
                warnings.append(f"句 {sid} 偏长（{chars} 字 > 40）")
            sentences.append({
                "id": sid, "chapter": cur_ch, "text": content,
                "chars": chars, "locked": locked, "est_ms": int(chars / 4.5 * 1000),
            })
            continue
        if line.startswith("#"):
            continue
        warnings.append(f"未识别的行（已忽略）: {line[:40]}")

    if not sentences:
        errors.append("没有解析到任何句（格式：c01-s001 | 文本 | [locked]）")
    return {"meta": meta, "chapters": chapters, "sentences": sentences, "errors": errors, "warnings": warnings}


def read_board(path: Path) -> list:
    items = []
    if not path.exists():
        return items
    for i, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        line = line.strip()
        if not line:
            continue
        try:
            items.append(json.loads(line))
        except Exception:
            print(f"[WARN] board.jsonl 第 {i} 行不是合法 JSON，已跳过", file=sys.stderr)
    return items


def append_board(path: Path, item: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(item, ensure_ascii=False) + "\n")


def _yaml_scalar(s: str):
    s = s.strip()
    if s == "" or s in ("null", "~", "None"):
        return None
    if s in ("true", "True"):
        return True
    if s in ("false", "False"):
        return False
    if s.startswith("[") and s.endswith("]"):
        inner = s[1:-1].strip()
        if not inner:
            return []
        return [_yaml_scalar(x) for x in inner.split(",")]
    if s.startswith("{") and s.endswith("}"):
        inner = s[1:-1].strip()
        out = {}
        if inner:
            for part in inner.split(","):
                if ":" in part:
                    k, v = part.split(":", 1)
                    out[k.strip().strip('"\'')] = _yaml_scalar(v)
        return out
    if len(s) >= 2 and s[0] == s[-1] and s[0] in ("'", '"'):
        return s[1:-1]
    try:
        return int(s)
    except ValueError:
        pass
    try:
        return float(s)
    except ValueError:
        pass
    return s


def _yaml_parse_block(lines, i, indent):
    """Parse a block of YAML subset. lines: [(indent, text)]."""
    if i >= len(lines):
        return None, i
    is_list = lines[i][0] == indent and lines[i][1].startswith("- ")
    if is_list:
        out = []
        while i < len(lines) and lines[i][0] == indent and lines[i][1].startswith("- "):
            rest = lines[i][1][2:].strip()
            item_indent = indent + 2
            if rest == "":
                val, i = _yaml_parse_block(lines, i + 1, lines[i + 1][0] if i + 1 < len(lines) else item_indent)
                out.append(val)
                continue
            if ":" in rest and not rest.startswith(("[", "{")):
                # inline map item: "- k: v" then continuation lines
                k, v = rest.split(":", 1)
                d = {}
                i += 1
                if v.strip() == "":
                    if i < len(lines) and lines[i][0] > indent:
                        val, i = _yaml_parse_block(lines, i, lines[i][0])
                        d[k.strip()] = val
                    else:
                        d[k.strip()] = None
                else:
                    d[k.strip()] = _yaml_scalar(v)
                # continuation entries belong to this map
                while i < len(lines) and lines[i][0] > indent and not (
                        lines[i][0] == indent and lines[i][1].startswith("- ")):
                    if lines[i][0] == indent:
                        break
                    ln_i, ln_t = lines[i]
                    if ln_t.startswith("- ") and ln_i > indent:
                        # nested list under the last key cannot be resolved generically -> attach raw
                        sub, i = _yaml_parse_block(lines, i, ln_i)
                        d.setdefault("_nested", []).append(sub)
                        continue
                    if ":" in ln_t:
                        kk, vv = ln_t.split(":", 1)
                        i += 1
                        if vv.strip() == "":
                            if i < len(lines) and lines[i][0] > indent:
                                val, i = _yaml_parse_block(lines, i, lines[i][0])
                                d[kk.strip()] = val
                            else:
                                d[kk.strip()] = None
                        else:
                            d[kk.strip()] = _yaml_scalar(vv)
                    else:
                        i += 1
                out.append(d)
            else:
                out.append(_yaml_scalar(rest))
                i += 1
        return out, i

    out_map = {}
    while i < len(lines) and lines[i][0] == indent and not lines[i][1].startswith("- "):
        content = lines[i][1]
        if ":" not in content:
            i += 1
            continue
        k, v = content.split(":", 1)
        k = k.strip().strip('"\'')
        i += 1
        if v.strip() == "":
            if i < len(lines) and lines[i][0] > indent:
                val, i = _yaml_parse_block(lines, i, lines[i][0])
                out_map[k] = val
            else:
                out_map[k] = None
        else:
            out_map[k] = _yaml_scalar(v)
    return out_map, i


def _yaml_strip_comment(line: str) -> str:
    # remove trailing comments not inside quotes (simple approach)
    in_s = None
    for idx, ch in enumerate(line):
        if ch in ("'", '"'):
            in_s = None if in_s == ch else (in_s or ch)
        elif ch == "#" and in_s is None and (idx == 0 or line[idx - 1] in " \t"):
            return line[:idx].rstrip()
    return line.rstrip()


def mini_yaml_load(text: str):
    lines = []
    for raw in text.splitlines():
        cleaned = _yaml_strip_comment(raw)
        if not cleaned.strip():
            continue
        if cleaned.strip() in ("---", "..."):
            continue
        indent = len(cleaned) - len(cleaned.lstrip(" "))
        lines.append((indent, cleaned.strip()))
    if not lines:
        return {}
    val, _ = _yaml_parse_block(lines, 0, lines[0][0])
    return val


def load_yaml_file(path: Path):
    """Return (data, error). Prefer PyYAML; fallback to built-in subset parser."""
    if not path.exists():
        return None, "missing"
    text = path.read_text(encoding="utf-8")
    try:
        import yaml  # type: ignore
        return yaml.safe_load(text), None
    except ImportError:
        try:
            return mini_yaml_load(text), None
        except Exception as e:  # pragma: no cover
            return None, f"mini yaml error: {e}"
    except Exception as e:
        return None, f"yaml error: {e}"


def load_yaml_file_force_mini(text: str):
    return mini_yaml_load(text)


_FFMPEG_BIN = None
_ENCODERS_OUT = None
_ENCODER_ARGS = None


def _encoders_of(binary: str) -> str:
    try:
        return subprocess.run([binary, "-hide_banner", "-encoders"],
                              capture_output=True, text=True, timeout=20).stdout or ""
    except Exception:
        return ""


def ffmpeg_bin() -> str:
    """Return an ffmpeg binary that can encode H.264 (prefer one with libx264).

    Some distro builds of ffmpeg ship without libx264 (the encoder is licensed
    separately).  Resolution order:
      1. $VV_FFMPEG (explicit override)
      2. `ffmpeg` on PATH, if it reports libx264
      3. imageio-ffmpeg's bundled binary (`pip install imageio-ffmpeg`)
      4. `ffmpeg` on PATH (whatever it is)
    The chosen path is cached for the process.
    """
    global _FFMPEG_BIN, _ENCODERS_OUT
    if _FFMPEG_BIN:
        return _FFMPEG_BIN
    cands: list = []
    env = os.environ.get("VV_FFMPEG")
    if env:
        cands.append(env)
    sys_ff = shutil.which("ffmpeg")
    if sys_ff:
        cands.append(sys_ff)
    try:
        import imageio_ffmpeg  # type: ignore
        cands.append(imageio_ffmpeg.get_ffmpeg_exe())
    except Exception:
        pass
    first = None
    for b in cands:
        if not b or not Path(b).exists():
            continue
        if first is None:
            first = b
        out = _encoders_of(b)
        if re.search(r"\blibx264\b", out):
            _FFMPEG_BIN = b
            _ENCODERS_OUT = out
            return b
    _FFMPEG_BIN = first or "ffmpeg"
    _ENCODERS_OUT = _encoders_of(_FFMPEG_BIN)
    return _FFMPEG_BIN


def video_encoder_args() -> list:
    """Pick an available H.264 encoder (libx264 > libopenh264 > mpeg4 fallback)."""
    global _ENCODER_ARGS
    if _ENCODER_ARGS is not None:
        return _ENCODER_ARGS
    out = _ENCODERS_OUT if _ENCODERS_OUT is not None else _encoders_of(ffmpeg_bin())
    candidates = [
        ("libx264", ["-c:v", "libx264", "-preset", "veryfast", "-crf", "18"]),
        ("libopenh264", ["-c:v", "libopenh264", "-b:v", "8000000"]),
        ("mpeg4", ["-c:v", "mpeg4", "-q:v", "3"]),
    ]
    for name, args in candidates:
        if re.search(r"\b" + re.escape(name) + r"\b", out):
            _ENCODER_ARGS = args
            break
    else:
        _ENCODER_ARGS = ["-c:v", "libx264", "-preset", "veryfast", "-crf", "18"]
    return _ENCODER_ARGS
