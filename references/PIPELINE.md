# PIPELINE · 文件契约、命令与排障

所有脚本只依赖 Python 3.9+ 标准库与 ffmpeg/ffprobe；`ds.py` 只依赖标准库（用 urllib 直连 DeepSeek API）。

## 1. 路径变量

```bash
T=/path/to/vibe-video-deepseek     # 本 skill 根（含 SKILL.md）
W=/path/to/workspace               # 工作区（含 series.json）
P=$W/episodes/<slug>               # 分集工程
S=<slug>
```

脚本都接受绝对路径，可在任意目录运行。

## 2. 文件契约

### `project.toml`

```toml
slug = "how-to-retire"
title = "攒多少钱才能不上班？"
lang = "zh"                 # zh | en | zh+en
target_seconds = 780        # 成片时长目标；校验窗 ±15%
engine = "remotion"         # remotion | hyperframes | manim | blender | canvas
style_skill = ""            # 可选：使用的画法 skill，如 chao-knowledge-video
resolution = "1920x1080"
fps = 30
voice_provider = "deepseek" # deepseek | edge | index | cosy
voice_id = "stella"
pause_sentence_ms = 250     # 句间停顿
pause_chapter_ms = 1200     # 章间停顿
```

### `script/narration.md`（SSOT）

```markdown
---
title: 标题
target_seconds: 780
---
## c01 · 章标题
c01-s001 | 第一句口播。 | [locked]
c01-s002 | 第二句口播。
```

解析规则（`build_timeline.py --script`）：
- `## c01 · 标题` 或 `## c01` 开新章；
- 句行：`^([a-z]?\d+[-_]s\d+)\s*\|\s*(.+?)\s*(?:\|\s*\[locked\])?\s*$`，id 建议 `c01-s001`；
- 空行、其他行忽略；句 id 必须唯一且章内递增；单句 ≤ 60 字（>40 告警，>60 FAIL）。

### `script/narration.json`（派生，勿手改）

```json
{
  "title": "...", "lang": "zh", "target_seconds": 780,
  "chapters": [{"id": "c01", "title": "章标题"}],
  "sentences": [{"id": "c01-s001", "chapter": "c01", "text": "...", "chars": 12, "locked": true, "est_ms": 2667}]
}
```

### `style/elements.yaml`

`build` 与 `check` 读它，必须是列表（或 `{elements: [...]}`），每项 `id` 唯一、`kind` ∈ `character|prop|chart|effect|background|typography`、`sample` 存在（文件或组件路径）。

### `storyboard/storyboard.yaml`

字段定义见 [05-storyboard.md](05-storyboard.md) §2。`check` 校验：
- 每句有且至少有 1 条 shot；`anchor` 非空；`element` 都在 elements 里；
- `keyframes[].at_sentence` 在 narration 里；`still` 文件存在（相对 `$P`）；
- 每章至少 1 个 kf；segments 的 `from`/`to` 引用 kf，且按 kf 顺序首位相接；
- 若无 segments（短片），`--timeline` 会按「每 kf 一段静帧」合成。

### `audio/manifest.json`

见 [04-voice.md](04-voice.md) §4。`file` 相对 `audio/`。

### `timeline.json`（派生）

```json
{
  "slug": "…", "fps": 30, "total_ms": 780000, "total_frames": 23400,
  "chapters": [{"id": "c01", "title": "…", "start_ms": 0, "end_ms": 120000}],
  "sentences": [{"id": "c01-s001", "chapter": "c01", "start_ms": 0, "end_ms": 4120, "estimated": false}],
  "segments": [{"id": "seg-001", "from_kf": "kf-001", "to_kf": "kf-002", "scene": "video/src/scenes/Seg001.tsx",
                "start_ms": 0, "end_ms": 5000, "sentences": ["c01-s001", "c01-s002"]}],
  "keyframes": [{"id": "kf-001", "start_ms": 0, "still": "storyboard/renders/kf-001.png"}]
}
```

### `review/board.jsonl`

一行一条（JSON）：`id, stage, target, sentence, type, note, status, owner, reply, created_by`。状态：`open|fixed|closed|wontfix`。

### `review/approvals.json`

```json
{"approvals": [{"node": "N2", "by": "用户原话", "at": "2026-10-20T12:00:00+08:00", "gate": "PASS"}]}
```

## 3. 命令参考

```bash
# 初始化
python3 scripts/init_project.py --workspace $W --slug $S --title "标题" [--lang zh] [--seconds 780] [--engine remotion]

# 剧本
python3 scripts/build_timeline.py --project $P --script
# 时间轴 + 分段 + 字幕（需要 narration.json、storyboard.yaml，可选 audio/manifest.json）
python3 scripts/build_timeline.py --project $P --timeline --captions
# 旁白混音（句级 wav 按时间轴拼成一条，含静音空隙）
python3 scripts/build_timeline.py --project $P --voice-mix
# 拼接：--chapter 1 或 --all（输出 out/chapter-01.mp4 / out/review.mp4；缺段会列出）
python3 scripts/build_timeline.py --project $P --concat --chapter 1

# 影响面分析（改前先跑）
python3 scripts/build_timeline.py --project $P --affected kf-012
python3 scripts/build_timeline.py --project $P --affected seg-003

# 门禁 / 点头 / 排障 / 终检
python3 scripts/check_project.py --project $P --node N1
python3 scripts/check_project.py --project $P --node N2 --approve --by "用户原话"
python3 scripts/check_project.py --project $P --doctor
python3 scripts/check_project.py --project $P --final

# 参考片拆解
python3 scripts/ref_extract.py --video ref.mp4 --out $P/style/ref-frames --sheet 15
python3 scripts/ref_extract.py --video ref.mp4 --dense 12-20 --out $P/style/ref-dense

# 对标基准扫描（参考片/成片 → 切点·镜头分位·LUFS/TP·停顿·hook与全片联系表）
python3 scripts/bench_scan.py $P/out/final.mp4 --out $P/out/bench
python3 scripts/bench_scan.py refA.mp4 refB.mp4 --out bench        # 多条一起比
python3 scripts/bench_scan.py $P/out/final.mp4 --no-sheets          # 只出数字

# 草渲体检
python3 scripts/qa_frames.py --video $P/out/chapter-01.mp4 --out $P/out/qa-01.json --fps 1
python3 scripts/motion_sync.py --project $P --json $P/out/motion-sync.json           # 画面-旁白同步率：静止句≥1/3 的段退回补动作（退出码 1）

# 场景静态 lint（写完场景 2 秒出结果，渲染前必跑）：id 撞舞台 / 缺 abs / data-in+transform / 小字号 / 交叉淡变 / 章节条兜底
python3 scripts/storyboard_lint.py --project $P --json $P/out/storyboard-lint.json   # 分镜闸（出静帧前）：一句≤60字/≥8汉字、一镜≤6句、屏幕字≤14字、总字数预算
python3 scripts/scene_lint.py --project $P --json $P/out/scene-lint.json
python3 scripts/scene_lint.py --project $P --seg seg-007                # 只查改过的段

# 卡点（外部配乐时）：测网格 → 铺床 → 时间轴量化（project.toml 开 quantize / beat_bpm；细节见 16）
python3 $T/scripts/beat_grid.py --audio $P/audio/bgm-source.mp3 --out $P/audio/beatgrid.json --print
python3 $T/scripts/bgm_bed.py --source $P/audio/bgm-source.mp3 --grid $P/audio/beatgrid.json --out $P/audio/bgm.wav \
        --total-ms <total_ms> --start-bar 1 --loop-start-bar 43 --loop-end-bar 66
python3 $T/scripts/build_timeline.py --project $P --timeline   # 自动量化，产出 out/beat-sync.json

# 排版体检（成片坐标）：字幕带侵入 / 文字互叠 / 小字号 / 贴边 / 主体块越界；改完场景就重跑
python3 scripts/layout_audit.py --project $P --json $P/out/layout-audit.json
python3 scripts/layout_audit.py --project $P --seg seg-014,seg-016     # 只查改过的段
python3 scripts/layout_audit.py --project $P --sweep 0.5               # 0.5s 密集扫：抓交叉淡变中途的叠字（验收口径）

# 反 PPT 门禁（只读成片 mp4）：快动帧占比 / 中段空画面 / 蓝紫底占比；知识片用 explainer 档
python3 scripts/film_gate.py $P/out/final.mp4 --profile explainer --json $P/out/film-gate.json
python3 scripts/film_gate.py $P/out/final.mp4 --profile explainer --allow-blue-purple "题材为赛博朋克"  # 豁免记理由
python3 scripts/film_gate.py $P/out/final.mp4 --no-gates               # 只出报告不拦

# 开源素材：清单 / 搜图标 / 下图标（自动写 CREDITS.md 记许可）
python3 scripts/fetch_assets.py list
python3 scripts/fetch_assets.py search "brain" --set lucide --limit 20
python3 scripts/fetch_assets.py icon lucide:brain lucide:smartphone --out $P/video/assets/icons --color "#FFC24B" --size 96

# 配乐/音效（可选，零外部素材）：在工程根运行；模板需按章改 CHAPTER_CFG / MEL / SFX 时间点
cd $P && python3 $T/scripts/synth_audio.py        # -> audio/bgm_raw.wav、audio/bgm.wav(-19 LUFS)、audio/sfx.wav

# 收尾：ASS 字幕 + 成片（混音/烧字幕/编码）
python3 scripts/make_ass.py --project $P
python3 scripts/build_final.py --project $P [--draft] [--no-burn-subs] [--crf 16] [--out out/final.mp4]

# edge-tts 句级配音（无 DEEPSEEK_API_KEY 的备选）
python3 scripts/tts_edge.py --project $P --voice zh-CN-YunxiNeural --rate +8% [--only c05-s006 --force]

# DeepSeek 客户端
python3 scripts/ds.py chat --model deepseek-flash --think high --system-file sys.txt --prompt-file p.txt --out out.json --json
python3 scripts/ds.py vision --image sheet.jpg --prompt-file p.txt --json --out r.json
python3 scripts/ds.py tts --text "一句话" --voice stella --out clip.wav
python3 scripts/ds.py tts-batch --project $P --voice stella --parallel 4 [--only c01-s001] [--force]
python3 scripts/ds.py asr --audio clip.wav
```

## 4. 脚本行为细节

- **ffmpeg 选择**：`vvcommon.ffmpeg_bin()` 统一解析（`VV_FFMPEG` → PATH 上带 libx264 的 ffmpeg → `imageio-ffmpeg` 自带二进制 → 任意 ffmpeg）；`--doctor` 会报当前选中的 ffmpeg 是否含 libx264。不要在各脚本里硬编码 `"ffmpeg"`。
- `build_timeline.py --timeline`：句时长优先取 `audio/manifest.json`，不在 manifest 的按 `chars / 4.5` 字每秒估算并标 `estimated: true`（N5 门前必须消除 estimated）。
- 字幕：句级 cue，起点 = 句起点，终点 = 句终点（**不含句间停顿**）；每行 ≤16 字，超过按标点断两行。
- `--concat`：读取 `timeline.json`，每段找 `out/seg-<id>.mp4`（`id` 去 `seg-` 前缀的 3 位数字：`out/seg-001.mp4`）；`scene: null` 的段用 `storyboard/renders/<from-kf>.png` 生成静态视频；段缺失则失败并列出。使用 ffmpeg concat demuxer + 重编码（H.264, 30fps, yuv420p, 无音轨），保证各段时长以 timeline 为准。
- `--voice-mix`：用 `wave` 拼接 16-bit PCM wav；各 clip 采样率/声道不一致时用 ffmpeg 先转 24k mono 16-bit 临时文件。输出 `out/narration.wav`。
- `check_project.py --approve`：先跑该节点门，PASS 才写 `approvals.json`；`--force` 可越过（会记 `gate: "FORCED"`，终检时会告警）。
- `check_project.py --node N4/N5` 会自动读 `storyboard/renders` 与 `out/chapter-*.mp4`；没有 `qa-*.json` 时 N5 FAIL。
- `qa_frames.py` 的 FAIL 项：连续黑帧 > 0.5s、连续冻结帧 > 3s、时长偏离 `--expect` > 1s（若给）；warning：孤立黑帧、轻微冻结。
- `ds.py` 所有调用都会输出缓存命中统计：`hit/miss/total` 命中率与估算成本（按当前是否为高峰期自动取价）。

## 5. 状态与接手

没有隐藏状态机。任何会话接手，读这四个文件就能恢复全貌：

1. `review/approvals.json` —— 走到哪个节点、谁点的头；
2. `review/board.jsonl` —— 哪些问题还开着；
3. `timeline.json` —— 当前时间轴与段（与 `manifest.json` 的 `text_hash` 对照可发现改稿未重配）；
4. `out/` 与 `storyboard/renders/` 的文件修改时间 —— 最近动过哪里。

## 6. 排障

| 症状 | 检查 | 处理 |
|---|---|---|
| `build --script` 报解析失败 | 句行是否有两个 ` | `、id 是否重复、章头是否 `## cXX` | 按 §2 格式修 |
| `check N2` 报 critic 缺失 | `review/critic-fact.json` / `critic-easy.json` 是否存在且 verdict 全 OK | 重跑审校（`ds.py` 输出 JSON） |
| `timeline` 中 estimated=true 很多 | 是否跑了 `ds.py tts-batch` / manifest 是否覆盖全部句 | 补配音；N5 前必须清零 |
| `concat` 报缺段 | `out/seg-NNN.mp4` 缺失列表 | 按缺口渲染；用 `--affected` 只重渲需要的 |
| 渲染慢 | 是否每章整章重渲；段是否过大（>10 秒） | 拆段、并行、先渲低分辨率 |
| 视频黑帧/冻结 | `qa-*.json` 的 fails | 定位到段重渲；检查素材加载（字体/图片未 ready 会黑） |
| 缓存命中率低 | 前缀是否被改写/重排/含时间戳 | 按 [09 §4](09-deepseek.md) 固定消息布局 |
| 中文标点导致 JSON 解析失败 | 是否开启 `response_format` + 提示词带 "json" | 重试并校验；仍失败分小批 |
| `check N6` 系数值不符 | 时长与 `target_seconds` 偏差 >15% | 回 N2 删句/补句重走时间轴 |
| 编码报 `Unknown encoder 'libx264'` | `check_project.py --doctor` 的 libx264 行 | `pip install imageio-ffmpeg` 或 `export VV_FFMPEG=…`；脚本会自动选带 x264 的 ffmpeg |
| `ModuleNotFoundError: edge_tts` | 当前解释器 | 换装了解释器跑 `scripts/tts_edge.py`（常见是 `/usr/bin/python3`） |
| WebSearch 403 / PubMed 打不开 | — | 用 Europe PMC REST API + WebFetch 取证（[11 §1.3](11-pitfalls.md)） |
| 手机/列表滚动到后面变空白 | 滚动周期是否 > 内容高、是否渲染两轮 | 两轮内容 + 周期 = 单轮高度（[11 §2.4](11-pitfalls.md)） |
| 成片里文字压字幕 | 场景内容下沿是否 > 840（1080p） | 提到 y ≤ 840；字幕占 870–1030（[11 §2.1](11-pitfalls.md)） |
| 大字/图标变成灰色方块 | 是否用字符（❚❚/emoji）画大图形 | 换 SVG 形状（[11 §2.3](11-pitfalls.md)） |
| QA freeze WARN 偏多 | 静物段是否有持续环境动效 | 柔光带/三角波漂移/舞台微呼吸（[11 §3.1](11-pitfalls.md)） |
