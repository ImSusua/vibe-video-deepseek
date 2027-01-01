# vibe-video-deepseek

**用代码动画做「vibe 知识视频」的制片技能**——把《我是如何借助 AI 制作一支长视频的》的六审阅节点方法论，和当前开源 skill 生态（Remotion skills、vibe-video、chao-remotion、HyperFrames、Manim skill、anatomy 等）结合，并针对 DeepSeek 模型做了深度适配。

- 方法论来源：[ploto.me · 我是如何借助 AI 制作一支长视频的](https://ploto.me/posts/how-i-made-a-long-video-with-ai/)
- 开源参考：见 [references/10-resources.md](references/10-resources.md)
- 核心文件：[SKILL.md](SKILL.md)（路由壳）

> 非官方项目。DeepSeek 的模型名、价格与参数以 [api-docs.deepseek.com](https://api-docs.deepseek.com) 为准（本文数据截至 2026-12）。

## 它解决什么

一句话做 60 秒科普片已经很够用了；真正难的是**几十分钟、几百句、上千格分镜**的长视频——稿子改一句、风格换一个元素，后面全部重来。

本技能把长片做成一条有门禁的流水线：

| 节点 | 你要拍板的 | Agent 做的 |
|---|---|---|
| **N1 立项** | 讲什么、给谁看 | 列候选题、钩子、时长预算 → `brief.md` |
| **N2 剧本冻结** | 主张与结构、批注 | 调研取证、逐字稿、事实/易懂双检 → `narration.md`（SSOT） |
| **N3 风格冻结** | 选风格、确认元素 | 拆参考片、试镜三轮、元素表、配乐方向、合规预检 |
| **N4 关键静帧** | 每句「意思对不对」 | 逐句分镜、静帧、批注闭环 → `storyboard.yaml` |
| **N5 动画初版** | 按章看节奏 | 分段写场景、按章渲染、抽帧 QA、只重渲受影响段 |
| **N6 成片放行** | 通看一遍、点发布 | 拼接、混音、终检、发布物料 |

核心不变量：

1. **文本 SSOT**：`narration.md` 是唯一事实源，分镜/配音/时间轴/字幕全是派生物。
2. **句 id 永不复用**，`[locked]` 冻结段改稿不动。
3. **一句话一个锚**：每句口播至少挂一个元素/动作，无锚句 = 画面空转。
4. **段是渲染最小单位**：两张关键静帧之间一段，改哪里只重渲哪里（`--affected` 自动算）。
5. **人做决策，agent 做执行**：六个节点必须由用户点头（`approve --by`），agent 不得自行通过。

## DeepSeek 深度适配（不是换个 base_url 而已）

| 能力 | 用法 |
|---|---|
| **双模型路由** | `deepseek-flash` 做 95% 的活（1M 上下文、384K 输出、**支持图像理解**、Tool Calls、JSON）；`deepseek-v4-pro` 只用于风格规范终稿与最难镜头（pro **不支持图**，且贵 3–4.5 倍） |
| **思考强度** | 写稿/编码默认 `thinking: enabled` + `reasoning_effort: high`；批量格式活 `off`（此时才可用 temperature）；脚本 `ds.py --think` 直传 |
| **前缀缓存** | 价格是未命中的 1/50（flash 空闲 0.02 vs 1 元/M）。`assets/deepseek/prompt-blocks.md` 给了固定消息布局：system + 项目块 + 章节块 + task，**只追加不改前缀**；`ds.py` 每次打印命中率与成本 |
| **结构化输出** | 分镜/审校/审片全部 JSON 模式 + schema 示例；脚本落盘前校验 |
| **视觉审帧** | 拆参考片联系表、静帧核对、抽帧体检全部走 `deepseek-flash` 看图（按图压缩到 ≤1024px、单次 ≤8 张） |
| **内置语音** | DeepSeek TTS（`stella`/`tide`，自动语种，无逐字时间）句级切分合成；ASR（≤120s）做念错字抽检；`tts-batch` 按 `text_hash` 幂等，改稿只重配改过的句 |
| **宿主接入** | Claude Code 用官方 Anthropic 兼容端点（`assets/deepseek/claude-code-env.sh`）；Codex/OpenCode 用 OpenAI 兼容；也可纯脚本 `scripts/ds.py` |

## 安装

```bash
# 1) 放好本 skill（整目录）
git clone <你的仓库地址> ~/projects/vibe-video-deepseek

# 2) 软链接到你的 agent 宿主
ln -s ~/projects/vibe-video-deepseek ~/.claude/skills/vibe-video-deepseek
# 其他宿主：~/.codex/skills/、~/.config/opencode/skill/ 等（按宿主文档）

# 3) 依赖：Python 3.9+、ffmpeg/ffprobe、Pillow；渲染阶段再装 Node 22+ 与 Remotion
python3 -c "import PIL" || pip install pillow
```

**没有安装 node/Remotion 也能跑完** N1–N4 的全部内容层与校验（初始化、拆片、剧本、分镜校验、时间轴、字幕、TTS、质检）；渲染引擎按 `references/10-resources.md` 选一个装。

## v0.5.0：讲解设计（15）+ 反 PPT 门禁（film_gate）+ 扩大生态搜索

扩搜 2026-12 的同类项目（`awesome-claude-video-skills` 收录 794 个仓库 + 16 个 skill 端到端实测），挑出对知识长片最有用的三样落地：

- **[references/15-explanation-design.md](references/15-explanation-design.md)**（新）：**讲解设计**——配图 vs 讲解（一串星点换任何文案都成立 = 配图）、**六种画法**（亲自试 / 照着句子画 / 当场做一遍 / 并排比 / 摆到一张图上 / 只上字 + 回场 / 合体）、**什么时候不画**（约 1/5 句）、**找形象六问** + 每镜**三问**（是什么 / 在干什么 / 明白了什么）、分镜表加 `method/screen/note` 三列、口播片的差异适配（名词找得到、动词真的发生）、量化预算（3–5 分钟 ≈ 1100–1400 字 / 40–50 镜）、看图改图毛病表。蒸馏自 [vibe-knowledge-film](https://github.com/HeyChengC/vibe-knowledge-film)（MIT）并对照 20+ 同类 skill。
- **`scripts/film_gate.py`（新）**：只读成片 mp4 的**反 PPT 门禁**（numpy + ffmpeg，无 opencv）——三条门禁：快动帧占比（`fast_ratio`）、中段空画面（`blank_run_s`）、蓝紫底占比（`blue_purple_share`）；另有静止/慢漂/最差 30s 窗口/切点/事件密度只报告。`--profile default` 用 huashu-art-motion 的 13 支标定片阈值；`--profile explainer` 为知识片新增「有变化帧占比 + 最差 30s 窗口」，用本片及其翻页负控重标（正控 0.767 / 0.562，负控 0.000–0.034 / 0.000–0.027）。`--allow-blue-purple "理由"` 可豁免题材色并写进交付说明。
- **`scripts/beat_grid.py` + `bgm_bed.py` + `build_timeline.py --quantize`（新，v0.5.0 卡点）**：外部配乐不再「剪完套上去」——先测 BPM/小节线，成片 t=0 对齐小节，切点吸小节线、句首吸 1/8 音符，循环按同段落小节线交叠；`out/beat-sync.json` 进 N5 门禁。参考片实测与 6 条可抄优点见 `references/16-beat-sync.md`。
- **`scripts/scene_lint.py`（新，预防 > 治疗）**：写完场景 2 秒出结果——id 撞舞台保留 id（`grid`/`bg`/`scene`…）、场景内重复 id、写了 `left/top` 却没有 `position:absolute`（`pill` 漏 `abs`）、`data-in` 又写 inline `transform`、字号 <28px、同一 progress 驱动交叉淡入淡出、`stage.js` 章节条在章间停顿掉到最后一章。已接入 `check_project.py` 的 N4/N5 门禁，并新增 N5 必查 `out/layout-audit-sweep.json` 为 0 条（渲染前几何关）。
- **`scripts/layout_audit.py --sweep 0.5`**：0.5s 步长铺满整段的密集排版体检（灵感来自 BusyBee3333 的 0.5s 重叠审计）——208s 成片一跑就抓到 **5 段交叉淡变叠字**（旧块淡出与新块淡入同时开始），修成「先 out 再 in」后 0 条；规则写进 [11 §2.13](references/11-pitfalls.md)。
- **文档扩写**：[13 §2.2–2.4](references/13-open-assets.md) 新增讲解/知识片、动效/宣传、平台/索引三张表（vibe-knowledge-film、huashu-art-motion、anything2explainer、explainer-video、explainroo、manim_skill、xiaolin 包装、claude-motion-design、motion-video-skill、OpenMontage、hypit、openmotion、remotion 16 skills 等 40+ 条）；[10 §1.3](references/10-resources.md) 给选型结论（16 个 skill 实测：裸 agent 4.4 分钟也过四项检查，skill 的价值在风格/流程/素材）；[14 §7](references/14-camera-craft.md) 验收表加第 10 行、[SKILL.md](SKILL.md) 路由加两行。
- **实测（208s 工程 v1.6）**：`layout_audit --sweep 0.5` 0 条；`film_gate --profile explainer` 的 2 条运动类门禁全过，**蓝紫底占比 1.0 亮红灯**——本片底/光斑正是深蓝紫渐变，已记为待用户拍板的风格项（改暖色/青色底即可清零）。

## v0.3.2：排版体检 + 两个新坑

- **`scripts/layout_audit.py`（新）**：程序化排版体检——直接量真实舞台页面（含相机 transform），用 Range 墨迹盒 + overflow 裁剪，在每句 start+0.9s / end−0.25s / 段尾采点，报 `SUBBAND`（压字幕带 y>868）、`OVERLAP`（文字互叠）、`SMALL`（字号 <28）、`EDGE`（拍边 <56px）、`BLOCK`（手机/卡片/机器等主体块下沿越界），`--json` 落盘，退出码非 0 可进门禁。
- **`references/11-pitfalls.md` §2.10**：`data-in` 元素上写 inline `transform: scale()` 会被舞台动画每帧覆盖——手机按原大渲染、压字压字幕带；定位/入场/缩放要分三层。
- **`references/11-pitfalls.md` §2.11**：字幕带按两行算（上沿 ≈ y870），并改用排版体检代替肉眼抽帧。
- **实测修复（208s 工程 v1.5）**：21 段里 13 段存在压字幕带/小字号，2 段缩放被吞（手机/老虎机原大出界）；全部修正后 `layout_audit.py` 0 条、成片重渲重混。

## v0.3.1：配乐 v2（章节叙事编曲）

对着 208s 长片「配乐 3 分半只是一个 4 小节循环、LRA 1.3 LU」的更新：

- **`scripts/synth_audio.py`**（新，纯 numpy/scipy 模板）：按章编曲的配乐/音效合成器——96 BPM、六种编曲型（`night` 开场留白 / `lab` 木槌+半拍 / `groove` 四拍驱动 / `build` 长章五段式 / `drive` 全编制峰值 / `resolve` 转大调解决）、旋律动机表 `MEL`（A 小调五声，最紧张章主题停在 E7 的 G# 不解决）、加性带限锯齿 pad / FM 电钢 / 木槌 / 双振荡器主奏 / 合成鼓组 / 合成 IR 混响 / 乒乓延迟 / kick 侧链泵感 / riser+impact 转场，输出自归一 −19 LUFS。
- **`references/07-finish.md` §2.1**（新）：配乐写作规则（和声服务叙事、每章记忆点、按章首重新起拍、填 1.2s 章间空隙、riser 与 impact 分工）、分轨电平表、无耳朵时的 5 条数据自检（LRA ≥ 4、章 RMS 阶梯、章界 0.3s 窗无深谷、频段分布、立体声相关）。
- **`scripts/build_final.py`**：侧链前先把配乐线性归一到 −19 LUFS（已归一则 0 dB），文档与代码一致。
- **`references/11-pitfalls.md` §4.3**（新）：配乐像循环 BGM 的识别与修法（LRA、章间空隙、riser 太轻、侧链前未归一）。
- **实测**：bgm −19.0 LUFS / LRA 4.4 LU（旧 1.3）/ 章均 RMS c1 −23.0 → c5 −19.0 → c6 −22.0；侧链后 −22.1 LUFS（LRA 6.0）；成片 −14.0 LUFS / 真峰 −1.2 dBFS。

## v0.3.0：电影感（反 PPT）+ 开源素材库

对着 208s 长片复盘「为什么像 PPT、为什么比 Claude/GPT 做的差」后的更新：

- **[references/14-camera-craft.md](references/14-camera-craft.md)**（新）：镜头与动效工艺——**四个 PPT 病根**（没相机层 / 入场即死 / 硬切翻页 / 文档版式堆信息）、七层镜头模型、G1 相机极缓推拉、G3 让位状态机、G5 线稿示意、**六式转场**（推穿/甩镜/过曝/黑震/后拉/粒子）、排版预算 12 条 + 版式轮换、动效 token、字幕素排、hyperframes 舞台落地代码（相机 + 质感层 8 条）与验收 8 项。方法论对标 video-talkcraft（PolyForm Noncommercial，只学不抄）与 video-shotcraft（Apache-2.0）。
- **[references/13-open-assets.md](references/13-open-assets.md)**（新）：开源素材库与工具全景——引擎/动效库（Remotion、Motion Canvas、Revideo、Theatre、Motion、anime、Lottie、Manim、PixiJS、Three、rough-notation…）、同类视频 skill 与组件库（video-talkcraft 3.0k★、video-shotcraft 29.8k★、remotion-dev/skills 10.6k★、BrewReel、remotion-bits、Onda、remotion-qa…）、图标（Iconify/Lucide/Tabler/Phosphor/Twemoji）、字体（Smiley、思源、霞鹜文楷、Google Fonts）、音频（Freesound/Pixabay/Mixkit/Kenney/Sonniss/edge-tts/Kokoro…）、实拍/纹理/3D（Pexels/Unsplash/Poly Haven/NASA…）、**许可红线速查表**与接入流程。
- **`scripts/fetch_assets.py`**（新，零依赖）：`list` 速查清单；`search "brain" --set lucide` 搜 Iconify；`icon lucide:brain --out video/assets/icons --color "#FFC24B"` 下 SVG 并自动写 `CREDITS.md`（记集/许可/作者/来源）。
- **成片升级（208s 长片 v2）**：全片加相机层（段间 push/pull 交替、切点 scale 连续）+ 段首沉降/段尾推穿（zoom+blur）+ 质感层（多层渐变底、三团光斑、静态网格、顶光锥、噪点、玻璃卡、金属/发光主体、字影与辉光）+ 开场角色重绘；同时修掉 seg-002 红线「按行盒定位」偏低（改为 **canvas 字形墨迹盒** 度量，`actualBoundingBox*`）与 seg-003 手机/字幕/说明文字重叠。
- **文档联动**：`06-motion`（相机/转场/质感层）、`05-storyboard`（版式轮换/相机/转场行）、`11-pitfalls`（PPT 味、行盒 vs 墨迹盒、缩放后重叠）、`10-resources`（新增 13/14 与同类 skill）、`PIPELINE`（fetch_assets 命令）。
- **[11-pitfalls.md](references/11-pitfalls.md)** 新增 §2.8–§2.10：成片像 PPT、标注按行盒定位的误差、缩放后元素重叠。

## v0.2.1：标注线修复 + 对标基准

同一条 208s 长片复检后追加：

- **修掉「红线划偏」**：开场「没~~自制力~~？」的 SVG 划线写死了 `left/top/width` 与路径，结果偏右上、切到字脚并划到问号上。改为在 `init()` 里按目标 span 的实测盒（`offsetLeft/Top/Width/Height`）算 SVG 的位置、`viewBox` 与曲线 —— 规则写进 [11 §2.7](references/11-pitfalls.md)，并给出可直接抄的代码片段。
- **[references/12-benchmark.md](references/12-benchmark.md)**（新）：6 条头部知识视频（Kurzgesagt / 小Lin说 / 王阿华 / 歌白说 / 溪子心理 / 行者道荣）同口径实测——切点/分 6.6–36.2、镜头中位 1.6–7.6s、响度 −13.6 ~ −22.1 LUFS、停顿 0.5–1.8%；提炼出**开场 15 秒三拍**、**段长 6–12s + 每 10s ≥2 次可读变化**、字幕规格、响度/停顿安全区与 N5/N6 自查表，并对照本技能 208s 成片（段中位 10.4s、−14.0 LUFS / −1.5 dBTP、停顿 0.3%）。
- **`scripts/bench_scan.py`**（新）：一条命令把参考片或自家成片扫成可对比的硬指标（切点/镜头分位、LUFS/TP/LRA、停顿占比、前 12s hook 联系表 + 全片联系表），输出 `bench-stats.json`。
- **文档补强**：`05-storyboard` 加开场三拍/段长/锚点图形间隔；`06-motion` 加「标注线实测盒定位」与节奏密度；`04-voice` 加停顿占比 0.5–2%；`07-finish` 加响度参照与成片对标命令。

## v0.2：一次完整长片实战后的更新

v0.1 之后我们按本技能从头做了一支 208 秒、6 章、53 句、21 段的长片（无 DeepSeek Key、hyperframes 自建 HTML 舞台），把踩到的坑全部回收进仓库：

- **[references/11-pitfalls.md](references/11-pitfalls.md)**（新）：实战踩坑手册——ffmpeg 无 libx264、无 Key 时用 edge-tts、WebSearch 403 改用 Europe PMC API、**字幕安全区 y≤840**、**信息流滚动空窗**（两轮内容+周期=单轮高）、**大字别用字符当图形**、**残影/交叉淡出**、**防 freeze 的环境动效**、**响度链路（-14 LUFS / -1.5 dBTP）**、**成片 4s 抽帧复检**。
- **新脚本**：
  - `scripts/tts_edge.py`：edge-tts 句级配音（`text_hash` 幂等 + WordBoundary 字级时间）——没有 DeepSeek Key 也能走完配音；
  - `scripts/make_ass.py`：`timeline.json` → 烧录用 `out/captions.ass`（1080p 安全边距、标点断行、按分辨率缩放）；
  - `scripts/build_final.py`：分段直拼 + 旁白/配乐/音效混音（压缩 → 两遍 loudnorm → 侧链 → 限幅）+ 烧字幕 + 成片编码，`--draft` 出 720p 审阅版。
- **环境自适应**：`vvcommon.ffmpeg_bin()` 自动挑选带 libx264 的 ffmpeg（`VV_FFMPEG` → PATH → imageio-ffmpeg）；`check_project.py --doctor` 新增 libx264 与 edge-tts 检查。
- **文档补强**：`06-motion` 加「画面安全区与防冻结」与成片复检；`05-storyboard` 写明字幕安全区；`07-finish` 写入实测混音链路；`10-resources` 增补 2026 年新出现的相邻 skill 项目（awesome-claude-video-skills、brief2mp4、explainer-video-skills、video-spec-builder、animated-explainer-skills、guizang-product-video-skill 等）与可借鉴做法。

## 配置 DeepSeek

```bash
export DEEPSEEK_API_KEY=sk-...
# 宿主是 Claude Code 时：
source assets/deepseek/claude-code-env.sh
```

## 快速开始

```bash
export T=~/projects/vibe-video-deepseek
export W=~/videos/my-series
export P=$W/episodes/demo

# 初始化
python3 $T/scripts/init_project.py --workspace $W --slug demo --title "为什么你总在低点卖出" --seconds 480

# 在宿主里对新会话说：
#   「按 vibe-video-deepseek 流程做 demo 这一集，从 N1 开始」
# 或者手动按 SKILL.md 的 7 步命令逐步跑
```

60 秒以内的短片不需要工程，直接用 `examples/short-video-prompt.md` 的提示词走快车道。

## 目录

```text
SKILL.md                         路由壳：任务分流、六节点门、铁律、命令
README.md
LICENSE
references/
  00-overview.md                 两种通道、六节点职责、角色分工
  01-intake.md                   立项：选题、一句话主张、钩子、预算
  02-script.md                   剧本：取证分级、逐字稿格式、双检、改稿传播链
  03-style.md                    风格：拆片（抽帧+帧差）、试镜三轮、元素表、配乐
  04-voice.md                    配音：方案对照、句级合成、时间戳、克隆红线
  05-storyboard.md               分镜：keyframes/segments/shots、审帧规则、批注
  06-motion.md                   动画：分段渲染、依赖映射、场景规范、抽帧 QA
  07-finish.md                   收尾：混音、看板、终检、发布、归档
  08-compliance.md               合规：字体/地图/声音/曲库/素材/代码许可
  09-deepseek.md                 DeepSeek 适配手册（模型/缓存/JSON/视觉/语音/成本）
  10-resources.md                开源 skill 与引擎选型
  11-pitfalls.md                 实战踩坑手册（环境/构图/动效/声音/复检/标注线定位）
  12-benchmark.md                对标基准：7 条视频实测、开场三拍、段长/字幕/响度规则、自查表
  13-open-assets.md              开源素材库与工具全景（引擎/技能/图标/字体/音频/许可红线）
  14-camera-craft.md             镜头与动效工艺：反 PPT 四病根、七层模型、转场、排版预算、验收
  15-explanation-design.md       讲解设计：配图 vs 讲解、六种画法、找形象六问、三问、分镜画法列
  16-beat-sync.md                卡点链路 + 静默片配乐（bgm_cut 小节映射、TIME_SCALE 对齐 112.907 BPM）
  17-visual-assets.md            配图与真实素材：图源授权分层、生图提示词、全屏底图落法
  18-lovideo-absorption.md       分镜硬校验、文字停留公式、画面跟着旁白动、联系表 10 条缺陷
  19-npm-skill-absorption.md     npm vibe-knowledge-video 吸收与检索结论
  20-anchor-rhythm-bands.md      节奏带、四幕+回扣、锚词法、垂直选题三判据、观众视角自评
  21-motion-refs.md              静默短片「PPT 体检」9 条 + opus-motion / snapcn / Remotion 动效清单
  22-visual-quality.md           画面品质：纸感/胶片八层叠层、字体分工、九种编辑版式、渲前 10 条自检
  PIPELINE.md                    文件契约、命令参考、排障
scripts/
  init_project.py                建工作区与分集骨架
  build_timeline.py              剧本解析、时间轴、分段、字幕、混音、拼接、影响面
  check_project.py               N1–N6 门禁、点头记录、doctor、看板、--final 终检
  ref_extract.py                 参考片抽帧、帧差峰值、联系表、密抽
  qa_frames.py                   草渲体检：黑帧/冻结帧/时长 + 联系表
  ds.py                          DeepSeek 客户端：chat/vision/JSON/TTS 批量/ASR/成本
  tts_edge.py                    edge-tts 句级配音（无 Key 备选；字级时间；幂等）
  make_ass.py                    timeline.json → captions.ass（烧录用）
  build_final.py                 成片：直拼 + 混音 + 烧字幕 + 编码
  bench_scan.py                  对标扫描：切点/镜头分位/LUFS/停顿 + hook/全片联系表
  fetch_assets.py                开源素材助手：清单 / Iconify 搜索 / 图标下载 + CREDITS.md
  synth_audio.py                 配乐/音效合成模板：按章编曲六型 + 动机表 + 混响/侧链/riser，自归一 -19 LUFS
  beat_grid.py                   卡点前置：测 BGM 的 BPM/拍点/小节线/逐小节能量（audio/beatgrid.json）
  bgm_bed.py                     按小节线把外部曲目铺成成片长度（t=0 对齐、循环交叠）
  scene_lint.py                  场景静态 lint：写完场景 2 秒拦截 id 撞台/缺 abs/inline transform/小字号/交叉淡变/章节条兜底（N4/N5 门禁）
  layout_audit.py                排版体检：字幕带侵入 / 文字互叠 / 小字号 / 贴边 / 主体块越界（成片坐标；--sweep 0.5 密集扫）
  film_gate.py                   反 PPT 门禁（只读 mp4）：快动帧 / 空画面 / 蓝紫底 + 运动分布报告
  html_film.py                   单 HTML 帧驱动渲染器：Playwright 逐帧 → ffmpeg（--audio 自动归一 -14 LUFS）
  music_synth.py                 四段原创编曲合成器（build/drop/break/drop2/outro）+ SFX（规避版权时才用）
  bgm_cut.py                     把外部 BGM 按小节重排成配合画面的结构（--map 跳剪、--sfx 打点、印逐小节能量）
  bgm_polish.py                  BGM 段落均衡：0.35s 慢包络 AGC 压掉忽高忽低（--arc 留小弧），印前后逐小节 RMS 与跳变
  photo_search.py                实拍优先：搜 Wikimedia Commons / Pexels / Pixabay / Unsplash 的真实照片，下载即写 CREDITS-photos.md
  preview_film.py                编译期预览：从 HTML 秒级抽静帧 + 3 列 640px 联系表（--shots 按镜 / --times）
  qc_film.py                     渲后强制抽帧验收：mp4 按镜抽帧 + 大格联系表 + report.md（p1/p99/对比 + GRAY?/DARK? 提示 + 签核表）
  vvcommon.py                    公共函数（TOML/JSON、YAML 精简解析、narration 解析、ffmpeg 选择）
assets/
  *.tmpl                         立项/剧本/风格规范/元素表/分镜模板
  deepseek/models.yaml           角色→模型路由表
  deepseek/prompt-blocks.md      缓存友好的稳定前缀与各角色 task 示例
  deepseek/claude-code-env.sh    Claude Code 接入 DeepSeek 环境变量
examples/
  short-video-prompt.md          快车道一句话提示词模板与示例
  silent-film/v4/                静默短片 v4 样例：core.css + core.js + 两条成片 HTML（23/16 镜）+ 10 张底图
  silent-film/v5/                v5 实拍版：6 张 Commons 实拍替换底图 + CREDITS-photos.md
  silent-film/v6/                v6 夜化版：实拍底图夜化四步 + 空病床/窗外夜景 + 4 处版式修复（抽帧验收后）
  silent-film/v7/                v7 音频返工：连续映射 + bgm_polish 均衡，只换音轨（视频流 copy 自 v6）
  silent-film/v8/                v8 音频定稿：整段原曲（0s 起）+ 尾淡出，不剪接不均衡（r=0.99978）
assets/
  pack/                          本地开放素材包（17.6MB / 149 文件，全 CC0·OFL·ISC）：字体 10 / 贴图 7 / 图标 100 / 音效 32
  silent-film/                   静默短片最小骨架 template.html + 写场景 10 条硬规矩
```

## v0.6.x：静默短片工具包 + 本地开放素材包 + 画面品质层 + 实拍优先

三条静默片（无旁白、纯屏幕文字 + 图形 + 配乐）把工具链补齐，并把「素材差、像 PPT」的教训写成规范：

- **[assets/pack/](assets/pack/README.md)**（v0.6.6）：**随仓库分发的离线素材包**（17.6MB / 149 文件，全部 CC0·OFL·ISC，可商用可再分发）——得意黑、思源宋/黑 Bold 子集（6942 字）、霞鹜文楷子集、Bebas Neue、DM Serif、Playfair、Space Grotesk、Inter、JetBrains Mono；ambientCG 纸 3 张 / 纸板 / 暗混凝土 / 灰尘与划痕叠加层；Lucide 100 图标；Kenney Interface 22 + CardSounds 10 个音效。逐文件 sha256/许可/来源见 `MANIFEST.json`，署名见 `CREDITS.md`。
- **[references/22-visual-quality.md](references/22-visual-quality.md)**（v0.6.7）：**画面品质**——remotion-cinema-kit（Zero Boxed Cards、调色板、衬线排印、mono 相机、真重叠转场）与 video-shotcraft 的硬规范；八层叠层（底图 → 方向性 scrim → 纸纹 → SVG 颗粒 → 灰尘 → 漏光 → 暗角 → 闪白）；字体四分工与层级；九种编辑版式；抽帧排错 7 坑；渲前 10 条自检。
- **实拍优先**（v0.6.8）：`scripts/photo_search.py` 免 key 搜 Wikimedia Commons 的 CC0/PD/CC BY 实拍照片（REST 搜索 + 分类，Pexels/Pixabay/Unsplash 有 key 可选），下载自动写 `CREDITS-photos.md`；规则「能用实拍就用实拍，生成只补虚构物」见 [references/17-visual-assets.md](references/17-visual-assets.md) §2.5，样例 `examples/silent-film/v5/`。
- **静默片工具链**：`scripts/html_film.py`（单 HTML 逐帧渲染）、`scripts/bgm_cut.py`（把《We Never (Remix)》按小节重排对齐画面结构，`--map "成片小节:原曲小节"` + `--sfx`，印逐小节能量验收）、`scripts/music_synth.py`（规避版权时的四段编曲备选）；`assets/silent-film/`（最小骨架 + 10 条硬规矩）；`examples/silent-film/v4/`（《差一点》23 镜 / 《值班》16 镜成片源）。
- **反 PPT 体检**：[references/21-motion-refs.md](references/21-motion-refs.md) 9 条量化体检（≤2.4s/镜、构图轮换、每 3 屏 1 件道具、3 种入场、镜头缩放、≥3 种转场、字体分工、数字滚动、背景呼吸）；[20](references/20-anchor-rhythm-bands.md) 锚词法与垂直选题；[16 §16.8](references/16-beat-sync.md) 静默片配乐走法。
- **渲前预览 + 渲后必抽帧**（v0.6.9）：改完版式先 `preview_film.py --shots`（秒级静帧）；每次渲染完必须 `qc_film.py` 按镜抽帧出 3 列 640px 大格联系表并逐镜目检签核——见 [references/22-visual-quality.md](references/22-visual-quality.md) §8。
- **BGM 回到整段原曲**（v0.6.12）：`bgm_cut.py --map` 拼小节（哪怕只拼两处）也会被听出「切剪过」——v8 起默认 `ffmpeg -t 片长 + 尾 0.95s 淡出`，原曲从 0s 整段使用（drop 天然落 17.01s 锚词）；验收 `r ≥ 0.999`。`bgm_polish.py` 降为按需。见 [16 §16.8](references/16-beat-sync.md)，样例 `examples/silent-film/v8/`。
- 完整变更见 [CHANGELOG.md](CHANGELOG.md)（v0.6.0 → v0.6.12）。

## 关于开源项目的分工

本技能是**制片层**（流程、门禁、SSOT、时间轴、DeepSeek 适配），不重复造渲染轮子：

- 默认引擎 **Remotion**（配 `remotion-dev/skills`）；可选 HyperFrames / Manim / Blender / Canvas。
- 画法风格可直接用 `chao-remotion`（小超知识视频）、`anatomy`（等轴机械）、`anidoodle`（黑板）、`lemo-opuscar`（纸笔手绘）等。
- `ThreeFish-AI/vibe-video` 是同一题材的十阶段实现（仅 macOS），其「门禁 + 参考库 + 抽帧 QA」的做法与本技能一致；二者选其一即可，别叠着用。
- 详细对照、安装与许可注意：[references/10-resources.md](references/10-resources.md)。

## 许可与致谢

- 本仓库代码与文档：MIT（见 [LICENSE](LICENSE)）。
- 方法论改写自 [ploto《我是如何借助 AI 制作一支长视频的》](https://ploto.me/posts/how-i-made-a-long-video-with-ai/)，版权归原作者；本技能仅做结构化落地，未复制其图片与视频。
- 引用的开源项目各自保留其许可；Remotion 对 >3 人公司需商业授权，使用前确认。
- 本文中 DeepSeek 价格、模型名、接口能力引用自官方文档（2026-12），请以最新官方页面为准。
