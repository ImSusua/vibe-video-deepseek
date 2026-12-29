# 07 · N6 成片放行：混音、看板、发布

## 1. 问题看板（贯穿全流程，不是到 N6 才有）

`review/board.jsonl`：一行一个问题，**所有阶段的批注都进这里**——这是文章踩过的坑：成片出完才发现一个事实错误没被修正，又回头改+渲+审。

```json
{"id": "r-0007", "stage": "N4", "target": "kf-012", "sentence": "c03-s007",
 "type": "meaning", "note": "画面讲复利，口播在讲亏损，曲线反过来。",
 "status": "open", "owner": "art", "reply": "", "created_by": "user", "created_at": "2026-10-20"}
```

- `stage`: N1–N6；`type`: `meaning|content|style|layout|motion|asset|voice|compliance`；`status`: `open|fixed|closed|wontfix`。
- agent 修完把 `status` 改 `fixed`，在 `reply` 写怎么改的；**用户复查后才 `closed`**。
- 任何 `type in (meaning, content, compliance)` 且 `status=open` 的条目都会拦住 N5/N6 门。
- 每周（或每章结束）把 board 汇总一次：open 数、各类型分布、平均关闭轮次；发布后回看哪类问题最多（文章：用来迭代流程本身）。

## 2. 混音

统一在时间轴上做（**不要各段带音轨**）：

| 轨 | 响度目标 | 处理 |
|---|---|---|
| 旁白（主） | -14 LUFS，真峰 ≤ -1 dBTP | 逐句拼接 + 句间静音；词间紧、句间 0.2–0.3s |
| 配乐 | 旁白下 -18 ~ -20 LUFS；无旁白段可提到 -16 | 旁白出现时自动侧链压低 4–6 dB，过渡 0.3s |
| 音效 | 比配乐高 3–6 dB，短促 | 只挂动作点（出现、切换、数字滚动、冲击）；一段 ≤2 个 |

ffmpeg 混音参考（完整时间轴：旁白 concat → 与配乐 sidechain → 混入音效）：

```bash
# 1) 旁白轨（按 timeline 的句起点放置）
python3 $T/scripts/build_timeline.py --project $P --voice-mix      # 产出 out/narration.wav
# 2) 配乐侧链压低后混合
ffmpeg -i out/narration.wav -i bgm.wav -filter_complex \
 "[1:a]volume=0.35[bg];[bg][0:a]sidechaincompress=threshold=0.05:ratio=6:attack=20:release=300[bgd];[0:a][bgd]amix=inputs=2:duration=first:normalize=0" \
 -c:a aac -b:a 192k out/mix_pre.wav
```

- 配乐**逐首核许可**（见 [08](08-compliance.md)），片尾按许可要求署名。
- 音效优先本地算法合成（正弦/噪声包络，零版权），避免第三方素材风险（chao-remotion 的做法）。

**本技能的收尾脚本（实测链路）**：

```bash
python3 $T/scripts/build_timeline.py --project $P --voice-mix   # out/narration.wav
python3 $T/scripts/make_ass.py --project $P                     # out/captions.ass（烧录用）
python3 $T/scripts/build_final.py --project $P                  # out/final.mp4（+out/mix_audio.wav）
```

`build_final.py` 内部：旁白 `acompressor` + 两遍 `loudnorm`（I=-14, TP=-1）→ 配乐（若 `audio/bgm.wav` 存在）先 -19 LUFS 再侧链压低 → `amix` 混入 `audio/sfx.wav` → 量综合响度并线性补到 -14 → `alimiter=limit=0.80` → 直拼分段 + 烧 ASS + libx264 编码。实测成片：**-14.0 LUFS / 真峰 -1.5 dBFS**。`--draft` 出 720p 审阅版，`--no-burn-subs` 可跳过烧字幕。
- **响度参照**（[12](12-benchmark.md) §1）：头部知识视频实测 −13.6 ~ −17.2 LUFS；−7 LUFS 的短平快素材流不要学（会被平台再压限、长听疲劳），−22 LUFS 偏轻观众要手动调音量。守住 **−14 ±1 / TP ≤ −1.0**。
- **成片对标自查**：`python3 $T/scripts/bench_scan.py out/final.mp4 --out out/bench` —— 输出响度/停顿/切点/镜头分位与联系表，可和任何本地参考片放一起比（`bench_scan.py a.mp4 b.mp4 --out bench`）。
- 烧字幕字体目录：`video/assets/fonts/` 或 `assets/fonts/`（放 Noto Sans CJK / 得意黑等 OFL 字体文件）。

## 3. 全片审阅版与交付版

| 版本 | 分辨率 | 用途 |
|---|---|---|
| 草渲（N5） | 720p 或半分辨率 | 按章审，快 |
| 全片审阅版 | 720p，带旁白+配乐+音效 | N6 从头到尾看一遍；给 GPT/另一模型挑错 |
| 交付版 | 1080p（或 4K）30/60fps | 发布；发完不再改 |

```bash
python3 $T/scripts/build_timeline.py --project $P --concat --all --video out/review.mp4   # 审阅版
# 交付版：按项目设置渲染并封装音轨
```

**N6 看什么**：整片连起来顺不顺、前后有没有对不上、明显的渲染异常、音画是否同步、事实与来源是否一致（再看一遍关键数字）、片尾署名是否齐。

## 4. 通过门（N6）

```bash
python3 $T/scripts/check_project.py --project $P --final
```

- 六节点 `approvals.json` 全部有记录（快车道除外）。
- `board.jsonl`：`meaning/content/compliance` 无 open；其他类型 open 需注明「可带病发布」。
- `qa_frames.py` 对全片无 FAIL；`check_project.py` 的合规清单全 PASS。
- 成片 `out/final.*.mp4` 存在，`ffprobe` 的分辨率/帧率/时长与 `project.toml` 一致（±15% 时长窗）。
- 字幕 srt/vtt 与成片同目录同名；封面、标题、描述、章节时间点已备好 `out/publish.md`。
- **成片复检做过一遍**（见 [11 §3.5](11-pitfalls.md)）：每 4s 抽帧扫全片 + 可疑点原分辨率复核；修完重跑 `qa-*.json` 与 `--final`。
- 用户点头后才执行发布动作。

## 5. 发布

`out/publish.md` 模板：

```markdown
# 标题候选（3 个）
1. …
# 简介（含章节时间点）
00:00 钩子
01:20 第二章…
# 标签 / 封面
# 平台差异
- B 站：…（封面 16:9、分P/合集、简介换行）
- 抖音/视频号：…（竖屏裁切安全区、标题更口语）
- YouTube：…（章节必须从 00:00、英文标题）
```

- 上传、填表、存草稿可以交给 agent（Computer Use 或平台 API），**点发布由人做**。
- 多平台发布前对齐：竖屏版需要单独做「居中裁切 + 安全区」版本，不要拿横屏硬裁。
- 发布后 72 小时看数据：点击率、前 30 秒留存、平均播放百分比；把「哪一段流失最多」记回 board，作为下一集立项输入。

## 6. 归档

- 目录按 `series/<系列>/vN/` 或 `out/final.<lang>.vN.mp4` 命名；`v` 号在每次发布后 +1。
- 归档包应含：成片、字幕、封面、publish.md、`timeline.json`、`storyboard.yaml`、`style-spec.md`、`elements.yaml`、来源清单 `research/sources.md`、许可清单。
- 写 `CHANGELOG.md`：这一版改了什么（哪句、哪段）、数据源变化、合规变化。

## 7. DeepSeek 用法

- 全片终审：换一个干净会话，给 `final.mp4` 的抽帧联系表（每 5–10 秒一帧，分批发）+ narration，让它找「音画不一致 / 数字打架 / 字幕错字」，输出 JSON 问题表；**人复核**后写 board。
- 审阅不能代替人：模型看不到节奏快慢和情绪，只看得到帧与字。
- 发布文案：flash 思考 medium/high 各出 3 个标题候选；别用夸张标题党（误导性标题会伤长期账号权重）。
