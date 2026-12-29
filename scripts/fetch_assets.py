#!/usr/bin/env python3
"""开源素材取用助手（零依赖，只用标准库 + 网络）。

子命令：
  list                                        打印精选开源素材库清单（许可 / 适用环节）
  search "brain" [--set lucide] [--limit 20]  搜索 Iconify 图标（200+ 图标集，按许可统一校验）
  icon lucide:brain lucide:smartphone --out assets/icons [--color "#FFC24B"] [--size 96]
                                              下载 SVG 图标并写 CREDITS.md（记录集、许可、作者、来源）

为什么是 Iconify：一套 API 覆盖 Lucide / Tabler / Phosphor / Material Symbols / Simple Icons 等
200+ 图标集，SVG 直接进 HTML/SVG 舞台（也可转 PNG）；每个集的许可由 API 返回，便于写入署名清单。
注意：各图标集许可不同（ISC / MIT / Apache-2.0 / CC-BY-4.0 等），CC-BY 类必须署名——CREDITS.md 会列出。

用法示例（在分集工程根目录）：
  python3 $T/scripts/fetch_assets.py search "slot machine" --set tabler
  python3 $T/scripts/fetch_assets.py icon lucide:brain lucide:smartphone --out video/assets/icons --color "#FFC24B"
"""
from __future__ import annotations

import argparse
import json
import sys
import urllib.parse
import urllib.request
from pathlib import Path

API = "https://api.iconify.design"
UA = "vibe-video-deepseek-assets/1.0 (+https://github.com/ImSusua/vibe-video-deepseek)"

# 精选清单：与 references/13-open-assets.md 同步维护（许可以站点实时页面为准）
SOURCES = [
    ("引擎", "Remotion", "https://github.com/remotion-dev/remotion", "个人/小团队免费；>3 人公司需商业授权", "React 帧驱动视频"),
    ("引擎", "Motion Canvas", "https://github.com/motion-canvas/motion-canvas", "MIT", "代码动画 / 时间线编辑器"),
    ("引擎", "Revideo", "https://github.com/redotvideo/revideo", "Apache-2.0", "Motion Canvas 的程序化视频分支"),
    ("引擎", "Theatre.js", "https://github.com/theatre-js/theatre", "Apache-2.0", "序列器 / 参数化动效"),
    ("引擎", "Motion (ex Framer Motion)", "https://github.com/motiondivision/motion", "MIT", "弹簧 / 时间线 / 布局动画"),
    ("引擎", "anime.js", "https://github.com/juliangarnier/anime", "MIT", "轻量时间线，可桥接 Remotion"),
    ("引擎", "GSAP", "https://github.com/greensock/GSAP", "免费但非开源（Webflow 许可，有限制）", "强时间线；注意许可"),
    ("引擎", "Lottie", "https://github.com/airbnb/lottie-web", "MIT（动画文件各自许可）", "AE 动画 JSON 播放"),
    ("引擎", "Rive", "https://github.com/rive-app/rive-wasm", "运行时 MIT；编辑器免费档", "交互式矢量动画"),
    ("引擎", "Manim", "https://github.com/ManimCommunity/manim", "MIT", "数学 / 公式动画"),
    ("引擎", "PixiJS", "https://github.com/pixijs/pixijs", "MIT", "WebGL 2D 粒子 / 着色器"),
    ("引擎", "Three.js", "https://github.com/mrdoob/three.js", "MIT", "3D / 景深 / 相机"),
    ("引擎", "rough-notation", "https://github.com/rough-stuff/rough-notation", "MIT", "手绘圈注 / 下划线（标注动画）"),
    ("引擎", "number-flow", "https://github.com/barvian/number-flow", "MIT", "数字滚动（tabular）"),
    ("技能", "video-talkcraft", "https://github.com/Vincentwei1021/video-talkcraft", "见仓库 LICENSE（学习其方法，不复制代码）", "口播解说视频 Agent Skill：109 张动效卡 + 反 PPT 镜头系统"),
    ("技能", "video-shotcraft", "https://github.com/Vincentwei1021/video-shotcraft", "Apache-2.0", "产品宣传片 Agent Skill：124 张镜头卡 / 150 镜"),
    ("技能", "remotion-dev/skills", "https://github.com/remotion-dev/skills", "见仓库", "Remotion 官方 skills"),
    ("技能", "BrewReel", "https://github.com/Finderchangchang/brewreel", "Apache-2.0", "竖版宣传片 skill（DeepSeek 写分镜）"),
    ("技能", "make.pictures", "https://github.com/make-pictures/make-pictures-studio", "MIT", "Video-as-Code 工作室 + Claude Code skills"),
    ("技能", "remotion-qa / audio-bed-check", "https://github.com/GroMarketing/remotion-qa", "MIT", "成片可读性 / 循环与电平门禁"),
    ("图标", "Iconify", "https://iconify.design/", "按图标集（ISC/MIT/Apache/CC-BY）", "200+ 图标集统一 API（本脚本使用）"),
    ("图标", "Lucide", "https://github.com/lucide-icons/lucide", "ISC", "线性图标 1900+"),
    ("图标", "Tabler Icons", "https://github.com/tabler/tabler-icons", "MIT", "7000+ 线性图标"),
    ("图标", "Phosphor", "https://github.com/phosphor-icons/core", "MIT", "多字重图标族"),
    ("图标", "Twemoji", "https://github.com/twitter/twemoji", "图形 CC-BY 4.0", "Emoji 矢量（需署名）"),
    ("图标", "OpenMoji", "https://github.com/hfg-gmuend/openmoji", "CC-BY-SA 4.0", "开放 Emoji（需署名+同许可）"),
    ("字体", "Google Fonts", "https://github.com/google/fonts", "OFL / Apache 等", "拉丁 + 多语种字体"),
    ("字体", "Smiley Sans 得意黑", "https://github.com/atelier-anchor/smiley-sans", "OFL-1.1", "中文标题斜体黑（本片使用）"),
    ("字体", "LXGW WenKai 霞鹜文楷", "https://github.com/lxgw/LxgwWenKai", "OFL-1.1", "中文楷体/人文题材"),
    ("字体", "Source Han Sans/Serif 思源黑/宋", "https://github.com/adobe-fonts/source-han-serif", "OFL-1.1", "中文正文/衬线标题"),
    ("字体", "Inter / JetBrains Mono", "https://github.com/rsms/inter", "OFL-1.1", "西文 / 等宽数字"),
    ("音频", "Freesound", "https://freesound.org/", "CC0 / CC-BY / CC-BY-NC（逐条看）", "70 万+ 音效；API 需 token"),
    ("音频", "Pixabay Music & SFX", "https://pixabay.com/music/", "Pixabay Content License", "配乐/音效；禁转售原件"),
    ("音频", "Mixkit", "https://mixkit.co/", "Mixkit License", "音效/配乐/视频模板，免署名商用"),
    ("音频", "Kenney Audio", "https://kenney.nl/assets", "CC0", "游戏风音效包"),
    ("音频", "Sonniss GDC Bundle", "https://sonniss.com/gameaudiogdc", "Sonniss 免版税许可", "每年几 GB 影视级音效"),
    ("音频", "Free Music Archive", "https://freemusicarchive.org/", "逐曲 CC 许可", "独立配乐"),
    ("音频", "Incompetech (K. MacLeod)", "https://incompetech.com/music/", "CC-BY 4.0", "配乐，需署名"),
    ("视觉", "Pexels", "https://www.pexels.com/", "Pexels License（免署名商用）", "照片 / 视频 B-roll"),
    ("视觉", "Unsplash", "https://unsplash.com/", "Unsplash License", "照片 / 纹理"),
    ("视觉", "Pixabay", "https://pixabay.com/", "Pixabay Content License", "图片 / 视频 / 插画"),
    ("视觉", "Coverr", "https://coverr.co/", "Coverr License（部分需署名）", "视频背景"),
    ("视觉", "Poly Haven", "https://polyhaven.com/", "CC0", "HDRI / 材质 / 3D 模型"),
    ("视觉", "NASA Image Library", "https://images.nasa.gov/", "Public Domain（标识受限）", "太空 / 地球素材"),
    ("视觉", "Wikimedia Commons", "https://commons.wikimedia.org/", "逐文件（CC-BY-SA 多）", "历史影像 / 图表"),
    ("生成", "Haikei", "https://haikei.app/", "免费生成（产出素材可用）", "Mesh/Blob/波浪 SVG 背景"),
    ("生成", "edge-tts", "https://github.com/rany2/edge-tts", "GPL-3.0（工具）；语音受微软条款约束", "免费 TTS，本 skill 已接入"),
    ("生成", "Kokoro", "https://github.com/hexgrad/kokoro", "Apache-2.0（权重另见）", "本地轻量 TTS"),
    ("生成", "CosyVoice / GPT-SoVITS / F5-TTS", "https://github.com/FunAudioLLM/CosyVoice", "各自许可（F5-TTS MIT）", "高拟真中文 TTS/克隆"),
    ("生成", "MusicGen (Audiocraft)", "https://github.com/facebookresearch/audiocraft", "代码 MIT；权重 CC-BY-NC 4.0（禁商用）", "配乐生成"),
    ("生成", "Stable Audio Tools", "https://github.com/Stability-AI/stable-audio-tools", "代码 MIT；权重 Stability 社区许可", "音频生成"),
    ("生成", "Whisper", "https://github.com/openai/whisper", "MIT", "ASR / 字幕对齐"),
    ("后期", "FFmpeg", "https://github.com/FFmpeg/FFmpeg", "LGPL/GPL（看编译选项）", "编码 / 混音 / 字幕"),
    ("后期", "auto-editor", "https://github.com/WyattBlue/auto-editor", "Unlicense", "静音剪辑"),
    ("后期", "MoviePy / editly", "https://github.com/Zulko/moviepy", "MIT", "脚本化剪辑"),
    ("后期", "Natron", "https://github.com/NatronGitHub/Natron", "GPL-2.0", "节点式合成（AE 替代）"),
    ("后期", "Blender", "https://github.com/blender/blender", "GPL", "3D / 2D 动画 / 合成"),
    ("后期", "rembg / Real-ESRGAN", "https://github.com/danielgatis/rembg", "MIT / BSD-3", "抠图 / 超分"),
    ("后期", "pyJianYingDraft / VideoLingo", "https://github.com/Huanshere/VideoLingo", "见仓库", "剪映草稿 / 字幕配音流水线"),
]


def _get(url: str, timeout: int = 20) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def cmd_list(_a) -> int:
    w = max(len(s[1]) for s in SOURCES) + 2
    cur = ""
    for cat, name, url, lic, use in SOURCES:
        if cat != cur:
            print(f"\n## {cat}")
            cur = cat
        print(f"  {name:<{w}} {lic:<42} {use}")
        print(f"  {'':<{w}} {url}")
    print("\n许可红线：CC-BY 必须署名；CC-BY-SA 署名+同许可；CC-BY-NC 禁商用；"
          "OFL 字体可商用但改字需换名；GSAP 非开源；Remotion/edge-tts 商用看条款。\n"
          "逐条登记到 references/13-open-assets.md / 工程 compliance.md。")
    return 0


def cmd_search(a) -> int:
    q = {"query": a.query, "limit": str(a.limit)}
    if a.set:
        q["prefix"] = a.set
    d = json.loads(_get(API + "/search?" + urllib.parse.urlencode(q)))
    icons = d.get("icons", [])
    if not icons:
        print("(未找到图标；换关键词或去掉 --set)")
        return 1
    print(f"共 {d.get('total', len(icons))} 个匹配，显示 {len(icons)} 个：")
    for i in icons:
        print("  " + i)
    print("\n下载：python3 scripts/fetch_assets.py icon <集:名> ... --out <目录> --color '#FFC24B'")
    return 0


def cmd_icon(a) -> int:
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    prefixes = sorted({i.split(":")[0] for i in a.icons if ":" in i})
    coll = {}
    if prefixes:
        try:
            d = json.loads(_get(API + "/collections?" + urllib.parse.urlencode({"prefix": ",".join(prefixes)})))
            coll = d.get("collections", d if all(p in d for p in prefixes) else {})
        except Exception as e:  # 许可查询失败不阻塞下载，但要在 CREDITS 标记
            print(f"[warn] 许可查询失败：{e}", file=sys.stderr)
    rows, ok = [], 0
    for spec in a.icons:
        if ":" not in spec:
            print(f"[skip] 需要 集:名 形式：{spec}", file=sys.stderr)
            continue
        prefix, name = spec.split(":", 1)
        q = {}
        if a.color:
            q["color"] = a.color
        if a.size:
            q["height"] = str(a.size)
        url = f"{API}/{prefix}/{name}.svg" + ("?" + urllib.parse.urlencode(q) if q else "")
        try:
            svg = _get(url)
            dest = out / (prefix + "-" + name + ".svg")
            dest.write_bytes(svg)
            c = coll.get(prefix, {})
            lic = (c.get("license") or {}).get("title", "见图标集页面")
            author = (c.get("author") or {}).get("name", "")
            rows.append((dest.name, prefix, name, lic, author, c.get("license", {}).get("url", ""), url))
            print(f"[ok] {dest}  ({prefix} · {lic})")
            ok += 1
        except Exception as e:
            print(f"[fail] {spec}: {e}", file=sys.stderr)
    if rows:
        cred = out / "CREDITS.md"
        old = cred.read_text(encoding="utf-8").splitlines() if cred.exists() else []
        seen = {l.split("|")[1].strip() for l in old if l.startswith("| ") and l.count("|") >= 4}
        lines = list(old)
        if not lines:
            lines = ["# 素材署名清单（fetch_assets.py 生成）", "",
                     "| 文件 | 集 | 图标 | 许可 | 作者 | 许可链接 | 来源 |",
                     "|---|---|---|---|---|---|---|"]
        for fn, prefix, name, lic, author, licurl, url in rows:
            if fn in seen:
                continue
            lines.append(f"| {fn} | {prefix} | {name} | {lic} | {author} | {licurl} | {url} |")
        cred.write_text("\n".join(lines) + "\n", encoding="utf-8")
        print(f"\n署名清单：{cred}（CC-BY 系列必须保留署名；OFL 字体另记字体名）")
    return 0 if ok else 1


def main() -> int:
    ap = argparse.ArgumentParser(description="开源素材取用助手（清单 / 图标搜索 / 图标下载）")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("list", help="打印精选开源素材库清单").set_defaults(fn=cmd_list)
    s = sub.add_parser("search", help="搜索 Iconify 图标")
    s.add_argument("query")
    s.add_argument("--set", default="", help="限定图标集前缀，如 lucide / tabler / mdi")
    s.add_argument("--limit", type=int, default=20)
    s.set_defaults(fn=cmd_search)
    i = sub.add_parser("icon", help="下载 Iconify 图标 SVG 并记入 CREDITS.md")
    i.add_argument("icons", nargs="+", help="集:名，例如 lucide:brain")
    i.add_argument("--out", default="video/assets/icons")
    i.add_argument("--color", default="", help="填充/描边色，如 '#FFC24B'")
    i.add_argument("--size", type=int, default=0, help="输出高度（px），0=保持 24 视口")
    i.set_defaults(fn=cmd_icon)
    a = ap.parse_args()
    return a.fn(a)


if __name__ == "__main__":
    sys.exit(main())
