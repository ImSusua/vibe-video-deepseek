# 09 · DeepSeek 深度适配手册

本技能默认用 DeepSeek API 跑全流程。所有参数以 2026-12 的官方文档为准（[api-docs.deepseek.com](https://api-docs.deepseek.com)），价格与模型名会变，**开工前扫一眼「模型 & 价格」页**。

## 1. 现状速记（2026-12）

| | **deepseek-flash**（默认，推荐主力） | **deepseek-v4-pro**（旗舰） |
|---|---|---|
| 版本 | DeepSeek-V4.1-Flash-1214 | DeepSeek-V4-Pro-0813 |
| 上下文 / 最大输出 | 1M / 384K | 1M / 384K |
| 思考模式 | 默认开，effort 默认 high | 默认开，effort 默认 high |
| 图像理解 | **支持** | 不支持 |
| JSON / Tool Calls / strict | 支持 | 支持 |
| Anthropic / Responses API 兼容 | 支持 | 支持 |
| 前缀缓存命中价（元/M） | 空闲 0.02 / 高峰 0.04 | 0.15 / 0.30 |
| 未命中价（元/M） | 1 / 2 | 4.5 / 9 |
| 输出价（元/M） | 4 / 8 | 13.5 / 27 |
| 并发上限 | 2500 | 500 |

- 高峰时段 = 北京时间工作日（不含法定节假日）9:00–12:00、14:00–18:00，**价格为空闲时段 2 倍**。大批量任务（整章改写、批量审、批量渲染重试）排到夜间/周末/节假日。
- 旧模型名 `deepseek-chat` / `deepseek-reasoner` 已于 2026-07-24 弃用；旧名 `deepseek-v4-flash` 现由 V4.1-Flash 接管（同名计费）。
- `deepseek-flash-vision-exp` 已退役并自动路由到 V4.1-Flash。

## 2. 角色 → 模型路由表（写进 `assets/deepseek/models.yaml`）

| 工序 | 模型 | 思考 | 说明 |
|---|---|---|---|
| 立项/选题、脚本写作 | flash | high | 中文长文是其强项；一次一章 |
| 事实校验 / 易懂性校验 | flash | high（大批量可 low） | 独立会话，输出 JSON |
| 拆参考片（看帧） | flash | high | 必须带图；pro 不能看图 |
| 风格规范、元素表 | flash → **pro** 终稿 | high | 风格规范是一次性架构活，可升 pro 做终稿 |
| 逐句分镜 | flash | high | 按章批量，一次 20–40 句 |
| 关键静帧评审 | flash | low/high | 低风险筛选用 low 省时；定稿评审用 high |
| 场景编码（常规段） | flash | high | 带 tsc 报错迭代 |
| 最难镜头（3D/质感/复杂推导） | **pro** | high | 一次性少数段；成像后再回 flash 维护 |
| 批量格式活（拆句、转 yaml、清字幕） | flash | **关闭思考** | 关思考可用 temperature，快且省；输出≤4K token/次 |
| 全片终审、标题候选 | flash | high | 独立会话 |
| TTS / ASR | 模型自带工具 | — | 见 §6 |

判断口诀：**需要「想清楚再写」用 flash+high；需要「写对但不用想」关思考；只有架构级/最难镜头才动 pro。**

## 3. 思考模式参数（各协议写法不同）

**OpenAI 兼容（`/chat/completions`）**

```json
{
  "model": "deepseek-flash",
  "thinking": {"type": "enabled"},
  "reasoning_effort": "high",
  "messages": [...]
}
```
- 选项：`thinking.type` = `enabled|disabled`；`reasoning_effort` = `low|high|max`。默认 `enabled` + `high`。
- 关闭：`{"thinking":{"type":"disabled"}}` 或 `reasoning_effort` 不传且 thinking disabled。
- **思考模式不支持 `temperature` / `presence_penalty` / `frequency_penalty`**（传了不报错但不生效）；关闭思考后可用。
- `top_p`：flash 思考模式有效范围 0.95–1.0（更低按 0.95 处理）；非思考恒 1.0。pro 思考模式忽略。
- 思考强度映射：你传 `minimal`→`low`，`medium`→`high`，`xhigh`→`high`，`ultra`→`max`。

**Anthropic 兼容（`/anthropic`，Claude Code 用）**：`{"reasoning":{"effort":"low|high|max|none"}}`；`none` = 关。`output_config.effort` 亦可。

**reasoning_content**：响应里与 `content` 同级；**请求带 tools 时历史轮次的 `reasoning_content` 要回传**，否则上下文缺思维链；不带 tools 时不用回传、传了也忽略。

工具：`scripts/ds.py` 已封装 `--think low|high|max|off`。

## 4. 上下文硬盘缓存（省钱的第一杠杆）

- 自动开启，无需改代码；**前缀完全匹配**才命中（整块 cache prefix unit）。命中价是未命中价的 **1/50**（flash 空闲 0.02 vs 1 元/M）。
- 返回字段 `usage.prompt_cache_hit_tokens` / `prompt_cache_miss_tokens`，`ds.py` 每次会打印命中率与折算成本。
- 落盘时机：请求的用户输入结束位置、模型输出结束位置、公共前缀检测、长输入按固定间隔切块——**秒级落盘**，不保证 100%。

### 本技能的固定消息布局（务必照做）

```text
[system]  角色 + 本阶段任务 + 输出契约（JSON 格式/验收标准）        ← 永不变
[user]    <project_block>                                        ← 永不变（同一集）
            style-spec.md + elements.yaml + theme 令牌 + 参考拆解摘要 + 全片分镜索引
[user]    <chapter_block>                                        ← 同一章内不变
            本章 narration + 本章分镜 + 上一章摘要
[user]    <task>  本轮要改/要写的具体内容（易变）                  ← 只有这里变
```

- **只追加，不重排**：多轮修改不要把新内容插到中间，也不要改 system。
- **一批同类请求共享前缀**：先发 1 个请求让公共前缀落盘（或任一请求结束后），再并发扇出；所有子请求的前缀顺序、空白、标点都要一致（生成的文本不能带随机时间戳之类）。
- 跨章：chapter_block 变，但 system + project_block 不变 → 仍能命中前两级。
- 审片/改代码：同一段连续修改放在**同一会话**里追加；换段才开新会话（复用相同前缀）。
- 便宜≠免费：缓存以「请求前缀完全相同」为条件，不要为了命中把大段无关内容塞进上下文。

### 估算（用文章实测的 token 结构代入）

文章 46 分钟长片：约 38.9 亿 token（缓存读 36.9 亿、缓存写 1.9 亿、无缓存输入 0.02 亿、输出 0.13 亿）。按 DeepSeek flash 空闲价粗算：

| 项 | 量 | 单价(元/M) | 小计 |
|---|---|---|---|
| 缓存读 | 36.9 亿 | 0.02 | ≈ 74 元 |
| 缓存写（按未命中计） | 1.9 亿 | 1 | ≈ 190 元 |
| 无缓存输入 | 0.02 亿 | 1 | ≈ 2 元 |
| 输出 | 0.13 亿 | 4 | ≈ 52 元 |
| **合计** | | | **≈ 320 元（高峰约 640 元）** |

同样结构若全用 pro，约 3,000+ 元。2.5 分钟短片（约 5,800 万 token）约 8–15 元。**真正贵的不是模型，是返工**——见 00 §6。

## 5. 结构化输出（JSON / Tool Calls）

**JSON Output**：

1. `response_format={"type":"json_object"}`。
2. 提示词里必须出现 "json" 字样，并给**一个**字段最全的示例（不要给多份互相矛盾的模板）。
3. `max_tokens` 给足（默认 8K 可能截断长分镜：给 16K–32K；flash 最大 384K）。
4. 返回空内容/空白（模型没吐合法 JSON 时 API 会把非 JSON 替换成空格）→ 重试一次；连续失败则简化任务、降低单次句数。
5. 落盘后必须 `json.loads` + schema 校验；失败就当没生成。

分镜单句 JSON 示例（批量输出 `{"shots":[...]}`）：

```json
{
  "sentence": "c03-s007",
  "keyframe": "kf-012",
  "visual": "一条向下坠落的曲线，右侧红字显示 -32%",
  "screen_text": "-32%",
  "anchor": [{"element": "chart.line", "action": "从 0 跌到 -32%"}],
  "camera": "still",
  "motion": "曲线先缓慢下坠，最后 0.3s 加速落底"
}
```

审校 JSON 示例：`{"results":[{"sentence":"c03-s007","verdict":"OK|UNSUPPORTED|MISMATCH|OVERCALL|STALE|HARD|JARGON|LONG","note":"...","source":"S12"}],"summary":"..."}`。

**Tool Calls**：适合让模型调用你自己的校验脚本（如 `validate_storyboard`、`get_timeline`）而不是生成大 JSON；DeepSeek 支持 `strict:true` 的严格 schema，工具参数不会跑偏。Agent 宿主（Claude Code 等）里优先用工具调用 + 文件读写，一次生成一份 yaml 反而更省心。

## 6. 语音：DeepSeek TTS / ASR（与字幕对齐）

| 项 | TTS | ASR |
|---|---|---|
| 端点 | `POST https://api.deepseek.com/v1/tools/tts`（JSON，返回音频流）；流式 `wss://…/v1/tools/tts` | `POST https://api.deepseek.com/v1/tools/asr`（multipart `file`） |
| 输入 | `text`（≤10,000 计费字符，≤64KiB）、`voice_id`、`format`、`filter_markdown` | 16-bit PCM WAV 或 Ogg Opus，≤8 MiB，≤120 秒 |
| 音色 | `stella`（女，默认）、`tide`（男） | — |
| 输出 | `wav`（默认）或 `pcm` 24kHz 单声道 | `{"text","duration_ms"}` |
| 语种 | 中/粤/英/日/韩/马来/阿/印尼/泰/越，自动识别 | 20+ 语种，自动识别 |
| 限制 | **无逐字时间戳、无语速、不支持断点续传**；单次 ≤30 分钟音频 | **无时间戳**，仅整段文本；单文件 ≤120s；50 并发；429 重试 |
| 价格 | 3 元/万字符（限时 1.5） | 0.78 元/小时（限时 0.39） |

本技能用法：

- **句级合成**（每句一文件，天然得到句级时间）→ `ds.py tts-batch`；label 音色档位 `stella`/`tide`，系列内固定。
- 字级时间戳：DeepSeek TTS/ASR 都不给 → 用本地 faster-whisper 强制对齐，或 edge-tts 的 WordBoundary，或按字符比例插值（04 §5）。
- 需要更丰富的音色/克隆：换 edge-tts / CosyVoice / MiniMax / IndexTTS（用户显式启用），接口层抽象在 `audio/manifest.json` 的 `voice.provider`。
- 试听抽检：`ds.py asr --audio audio/clips/c01-s001.wav` 转文字，与原文比对，快速发现念错字。

## 7. 视觉（deepseek-flash 看图）

- 只有 **deepseek-flash** 支持图像理解（`deepseek-v4-pro` 不支持，别传图）。
- 传图方式：Chat Completions 的 content 数组里用 `{"type":"image_url","image_url":{"url":"data:image/jpeg;base64,..."}}` 或图片 URL；支持 JPEG/PNG/GIF/WebP（按内容识别）。
- 计费：按图像尺寸折算 token，与文本合并计费；**压缩到长边 ≤1024px（联系表 ≤1280px 宽）**。
- 本技能中的用图场景：
  1. 拆参考片：读 `sheet-*.jpg`（带时间码的联系表），一次 1 张；密抽帧一次 ≤8 张。
  2. 静帧核对：对照口播句 + 元素表，检查数字/文字/元素/朝向；一次 ≤8 张。
  3. 渲染 QA：抽帧检查文字截断、安全区、黑帧、元素出画。
  4. 封面与截图 OCR：读图里文字（也可用 OCR API，1.5 元/1000 页）。

```bash
python3 $T/scripts/ds.py vision --image style/ref-frames/sheet-01.jpg \
  --prompt-file prompts/ref-report.md --out style/ref-report.json --json
```

**它看的是帧，不是视频**：没有节奏感、听不到声音、判断不了「哪里好笑」。审片结论必须是「机器筛 + 人看」。

## 8. 宿主接入

**Claude Code（推荐，官方文档支持）**：

```bash
export ANTHROPIC_BASE_URL=https://api.deepseek.com/anthropic
export ANTHROPIC_AUTH_TOKEN=<DeepSeek API Key>
export ANTHROPIC_MODEL="deepseek-flash[1m]"
export ANTHROPIC_DEFAULT_OPUS_MODEL="deepseek-flash[1m]"
export ANTHROPIC_DEFAULT_SONNET_MODEL="deepseek-flash[1m]"
export ANTHROPIC_DEFAULT_HAIKU_MODEL=deepseek-flash
export CLAUDE_CODE_SUBAGENT_MODEL=deepseek-flash
export CLAUDE_CODE_EFFORT_LEVEL=max
export CLAUDE_CODE_AUTO_COMPACT_WINDOW=786432
```

（`[1m]` 表示 1M 上下文窗口；`SUBAGENT_MODEL` 用 flash 让子代理便宜；`AUTO_COMPACT_WINDOW` 设大避免中途压缩掉前缀导致缓存失效。脚本见 `assets/deepseek/claude-code-env.sh`。）

**Codex / OpenCode / 其他 OpenAI 兼容宿主**：`base_url=https://api.deepseek.com`，`model=deepseek-flash`，key 同上。官方另有 WorkBuddy/CodeBuddy、Qoder、OpenClaw、Hermes 的接入页。

**纯脚本模式**（不依赖宿主）：直接用 `scripts/ds.py`，适合批量审校、批量 TTS、CI 里的 QA。

## 9. 提示词写法（针对 DeepSeek）

- **中文任务直接写中文**，不需要翻译成英文；术语首次出现给原文。
- **思考模型先要契约，再要做法**：把「输出格式 + 验收标准 + 禁止项」放前面；思考模式不需要也不用堆 10 个 few-shot，给 1 个最小正例即可（多示例反而可能限制其推理）。
- **明确「不确定」出口**：要求 JSON 里 `confidence: low` 或 `verdict: INSUFFICIENT`，避免编造来源。
- **让模型先复述再动手**：「先用 3 条列出你要改什么、为什么，再给结果」能显著减少大改误伤（尤其场景代码）。
- **分段**：单次生成控制在输出 ≤8K token（约 6–8 千汉字/1–2 个场景文件），长片按章/按段拆；1M 上下文是「装得下」，不是「一次写得最好」。
- **温度**：思考模式温度无效；关思考批量格式活可用 `temperature=0.3`（审校）/`1.0`（标题候选）。
- **缓存命中检查**：每次调用后看 `ds.py` 打印的 hit ratio；低于 50% 说明前缀被改写了，回去检查消息组装。

## 10. 失败模式与对策

| 现象 | 原因 | 对策 |
|---|---|---|
| 缓存命中率突然 0 | 前缀中混入时间戳/随机排序/被改写 | 固定消息组装；把时间只放最后一条；用 `ds.py` 打印 prefix 哈希 |
| JSON 解析失败 / 返回空白 | 未在提示词写 "json" 与示例；max_tokens 不足被截断 | 补提示词示例、加 max_tokens、分小批重试 |
| 传图给 pro 报错 | pro 不支持视觉 | 图像任务只用 deepseek-flash |
| 思考模型不受 temperature 控制 | 规范如此 | 要温度就关闭思考 |
| 长输出中途停 | 输出上限/`max_tokens` | 调大上限；分批；长分镜按章出 |
| 429 / 503 | 并发限制（TTS/ASR 50，flash 2500，pro 500）或服务忙 | 指数退避重试；`tts-batch --parallel` 控制在 4–8 |
| 子代理把整集上下文吃掉 | 每个子代理都带全套稿子 | 子代理只带「本段 + style/elements + 索引摘要」，共享前缀用模板 |
| 成本高 | 全是 miss + 高峰时段 + 让 pro 干常规活 | 见 §4、§2；把批量任务放空闲时段 |
