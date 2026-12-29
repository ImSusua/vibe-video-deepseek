# Changelog

## v0.2.0 — 2026-12-29

按一次完整长片实战（208s / 6 章 / 53 句 / 21 段，hyperframes 自建 HTML 舞台，无 DeepSeek Key）回收的修复与补强。

### 新增
- `references/11-pitfalls.md`：实战踩坑手册（环境、字幕安全区、空窗、残影、巨型字符块、防 freeze 环境动效、响度链路、成片 4s 复检）。
- `scripts/tts_edge.py`：edge-tts 句级配音（`text_hash` 幂等 + WordBoundary 字级时间）。
- `scripts/make_ass.py`：`timeline.json` → 烧录用 `out/captions.ass`（1080p 安全边距，标点断行，按分辨率缩放）。
- `scripts/build_final.py`：分段直拼 + 旁白/配乐/音效混音（压缩 → 两遍 loudnorm → 侧链 → 限幅）+ 烧字幕 + 成片编码，`--draft` 出 720p 审阅版。

### 修复
- `vvcommon.ffmpeg_bin()`：自动挑选带 libx264 的 ffmpeg（`VV_FFMPEG` → PATH → imageio-ffmpeg）；`build_timeline.py`、`qa_frames.py`、`ref_extract.py`、`ds.py` 全部改用它（此前系统 ffmpeg 无 libx264 时拼接/成片直接失败）。
- `check_project.py --doctor`：新增 libx264 编码器检查与 edge-tts 可用性检查。
- `references/04-voice.md`：补充 `tts_edge.py` 用法与解释器坑。
- `references/05-storyboard.md`：写明字幕安全区（1080p 字幕占 y 870–1030，场景内容下沿 ≤ 840）。
- `references/06-motion.md`：新增「画面安全区与防冻结」（安全区、环境动效、无缝循环、SVG 图标、残影、片尾卡 2s）与成片复检步骤；补收尾命令。
- `references/07-finish.md`：写入实测混音链路（-14.0 LUFS / 真峰 -1.5 dBTP）与收尾脚本。
- `references/10-resources.md`：增补 2026 年相邻 skill 项目（awesome-claude-video-skills、brief2mp4、explainer-video-skills、video-spec-builder、animated-explainer-skills、guizang-product-video-skill 等）与可借鉴做法。
- `references/PIPELINE.md`：命令参考与排障表补充新脚本与常见坑。
- `SKILL.md` / `README.md`：路由表、脚本索引、版本号更新。

## v0.1.0 — 2026-12-28
- 初始开源：六节点门禁流水线、参考片拆解、抽帧 QA、分段渲染与影响面分析脚本；DeepSeek 适配（路由、前缀缓存、JSON、TTS 批量、视觉/ASR）。
