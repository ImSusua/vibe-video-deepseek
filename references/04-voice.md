# 04 · 配音与时间戳

配音处在 N3（风格冻结）之后、N4（关键静帧）之前。**决定配不配音，先想清楚改稿的代价**——有旁白的片子画面跟着声音走，改一句就动一片；无旁白的片子只改字幕。

## 1. 先做一个决策

| 情形 | 建议 | 理由 |
|---|---|---|
| 知识科普、口播型、观众听解说 | 配音 | 信息密度高，纯字幕看得累 |
| 短视频、文案即画面、追求可改 | 不配音（屏幕文字+配乐） | 改稿零成本；文章拆解的爆款很多是这种 |
| 中长片、不确定稿子会不会改 | 先配**草声**，稿子冻结后再定稿 | 草声秒级可重配；定稿克隆/真人很贵 |

**关键规则：稿子没冻结（N2 未过）不做定稿配音。** 草声随便改，定稿只在 N2 通过后做。

## 2. 音色选择的三个硬指标（文章）

1. **音色能不能固定**：一条长片一两百句要分多次合成，每次都必须是同一个声音。
2. **授权能不能商用**：免费档、克隆他人声音、开源模型权重（如 F5-TTS 权重 CC-BY-NC）常不许商用。
3. **能不能出时间戳**：有逐字时间最好；没有的话句级时间也够用（多数动画不需要字级精准踩点）。

## 3. 方案对照（2026 年现状）

| 方案 | 中文 | 价格 | 逐字时间 | 商用 | 备注 |
|---|---|---|---|---|---|
| **DeepSeek TTS**（本技能默认） | 支持，自动识别语种 | 每万字符 3 元（限时 1.5 元） | 无（句级自切） | 按 API 条款 | 两个音色：`stella`（女，默认）、`tide`（男）；`wav`/`pcm`；单次 ≤10000 字符、≤30 分钟；**不支持语速与断点续传** |
| edge-tts | 多音色 | 免费 | **WordBoundary 逐字** | 需确认平台标注 | 需联网；适合草声、快速试听 |
| CosyVoice v3.5 Flash | 中/多方言 | 0.8 元/万字符 | 部分音色 | 按音色及克隆授权 | 阿里云 |
| MiniMax speech-2.8 HD | 中/粤等 | 3.5 元/万字符 | 可设逐词 | 按合同 | 一个汉字算两个字符 |
| Gemini TTS | 多语言 | 约 0.0135 美元/分钟 | 无 | 按条款 | 需另做对齐 |
| ElevenLabs | 多语言 | 6 美元/月起 | 字符级 | 免费版不可商用 | 要先试听 |
| IndexTTS / 本人声音克隆 | 中英 | 本地 | 无 | 须本人书面授权 | 见 §7 |

## 4. 句级切分合成（推荐做法）

不要整篇合成——整篇合成一旦改一句就要全重配，而且拿不到句级时间。

```text
script/narration.md 的每一句 → 一个纯文本文件 audio/clips/c01-s001.txt
      ↓  逐句请求 TTS（可并行，注意 429/503 重试）
audio/clips/c01-s001.wav（建议 24kHz 单声道；或 pcm 24k 转 wav）
      ↓  用 ffprobe 读时长，写 manifest
audio/manifest.json
```

`audio/manifest.json` 格式：

```json
{
  "lang": "zh",
  "voice": {"provider": "deepseek", "voice_id": "stella", "speed": 1.0},
  "clips": [
    {"id": "c01-s001", "file": "clips/c01-s001.wav", "duration_ms": 4120, "text_hash": "sha1:…"}
  ]
}
```

- `text_hash` 用于幂等：改稿后只重配 hash 变了的句（缓存命中）。
- 句间停顿不写进 wav（由时间轴统一加，如 0.25s；段间 0.5s，章间 1.2s）。

用 `ds.py` 逐句合成（带并发与重试）：

```bash
python3 $T/scripts/ds.py tts-batch --project $P --voice stella --parallel 4
# 或单句 / 直接文本：
python3 $T/scripts/ds.py tts --text "一句话。" --out audio/clips/c01-s001.wav --voice stella
```

> TTS 没有语速参数。需要整体调速用 ffmpeg `atempo`（保持音色），建议范围 0.92–1.10；调完重新 ffprobe 时长。

**没有 `DEEPSEEK_API_KEY`（或做草声）：用 `scripts/tts_edge.py`**。同样是句级、`text_hash` 幂等，并且因为 edge-tts 带 WordBoundary，额外产出 `audio/word-timings.json`（毫秒级字级时间）：

```bash
python3 $T/scripts/tts_edge.py --project $P --voice zh-CN-YunxiNeural --rate +8%
python3 $T/scripts/tts_edge.py --project $P --only c05-s006 --force   # 事后只重配改过的句
```

- 产出 `audio/clips/<id>.wav`（24k 单声道 s16）、同目录 `<id>.txt`、`audio/manifest.json`（`"voice": {"provider": "edge", ...}`）、`audio/word-timings.json`。
- **解释器坑**：`edge-tts` 常被装在系统 Python 而非当前 pyenv/venv 里。报 `ModuleNotFoundError: edge_tts` 就换解释器跑（`/usr/bin/python3 $T/scripts/tts_edge.py ...`）。
- 发布前记得勾选平台的「AI 合成语音」声明（见 [08](08-compliance.md)）。

## 5. 时间戳

### 5.1 句级（必需，100% 可得到）

合成后 ffprobe 每句时长 → `build_timeline.py` 按「句时长 + 停顿」排全片：

```bash
python3 $T/scripts/build_timeline.py --project $P --timeline --captions
```

输出 `timeline.json`：章/句/段的起止、总时长、`captions.srt` / `captions.vtt`。
字幕规则（文章）：**cue 终点不含句间停顿**——句结束即收，避免外挂字幕在静默期残留；一行 ≤ 16 字，超长自动折两句（按标点优先切）。

### 5.2 字级（可选，需要精准踩字时）

优先级：
1. 用 edge-tts 生成草声时它有 WordBoundary，可直接拿到逐词时间。
2. 用本地 ASR（faster-whisper / whisper.cpp）对已合成音频逐句强制对齐——DeepSeek ASR 只返回整段文本与总时长（≤120 秒/次），**没有逐字时间戳**。
3. 不想装 ASR：按字符数线性插值（中文按字、英文按词）；误差约 ±0.15s，多数动画够用。
4. 实在没有：只用句级，动画做「整句内渐变」而非逐词跳字，视觉上无违和。

字级结果写 `audio/word-timings.json`：`{"c01-s001":[{"w":"频繁","t":1.23},{"w":"看盘","t":1.61}]}`，供字幕卡拉 OK 与逐词强调使用。

## 6. 响度与音质验收

- 旁白目标 **-14 LUFS**（±1），真峰 ≤ -1 dBTP；配乐在旁白下压到 -18 ~ -20 LUFS。
- 每句开头结尾不要有爆音/截断；静音段不要长于 0.6s（句内）。
- **全片停顿占比 0.5–2%**（`silencedetect noise=-35dB d=0.35s` 口径，头部知识视频实测 0.5–1.8%，见 [12](12-benchmark.md) §1）：只在章节切换处留 0.8–1.5s 呼吸，句间不留 ≥0.35s 空白；连成一片 0% 会让 3 分钟以上长片显得赶。
- 试听一遍：用 `ds.py asr` 或人工抽 5 句确认「合成没念错字」（专名、数字、多音字）。专名读音词典写进 `style/pronunciation.yaml`，重配时只跑 `--only c03-s007` 这类局部句。

## 7. 声音克隆的红线

- 只克隆**本人**声音，且需要有本人书面授权；样本目录整目录 `.gitignore`，仓库只存指纹。
- 克隆样本 10–14 秒干净录音，风格档控制语气；整集评审通过后才做，**由用户显式点名**（如 `--final-voice`），agent 不得主动提议。
- 换声器：`IndexTTS-2.5` 个人/研究可用，商用需联系授权；`F5-TTS` 代码 MIT 但权重 CC-BY-NC。
- 复刻他人音色、模仿名人声线一律不做。

## 8. 通过条件

- `audio/clips/` 覆盖 narration 里所有句，manifest 齐全；改稿后 hash 失配的句已重配。
- 总时长落在 `project.toml` 的 `target_seconds` ±15% 内（超了回 N2 删句）。
- 字幕 srt/vtt 已生成；抽 3 句核对字幕与音频不脱节。
- 若启用克隆：授权记录、指纹、用户显式点名指令三者存档。
