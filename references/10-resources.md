# 10 · 开源 skill 与工具选型

本技能是**制片层**（六节点、SSOT、门禁、分段渲染、DeepSeek 路由），它不重复造渲染与画法的轮子。做片子的引擎能力来自下列开源项目，按需装 1 个（不要同时装一堆互相打架）。

## 1. 画法 / 引擎类 skill

| 项目 | 它是什么 | 适合的题材 | 放进流程的位置 | 注意 |
|---|---|---|---|---|
| [remotion-dev/skills](https://github.com/remotion-dev/skills) | Remotion 官方 Agent Skills 集（`remotion-best-practices` 总括、`remotion-markup` 版式/动画、`remotion-render`、`remotion-captions`、`remotion-maps` 等 14 个） | 通用 2D 信息图、卡片、图表 | **默认引擎**；`engine: remotion`；`npx remotion skills add` | Remotion 本身的许可：>3 人公司需商业授权 |
| [ThreeFish-AI/vibe-video](https://github.com/ThreeFish-AI/vibe-video) | 十阶段科普长片流水线（信源→逐字稿→IndexTTS→Remotion→抽帧QA→交付） | 单篇论文/文档的精读长片 | 相邻项目，可整条采用；本技能的流程与它九成重叠，选题：要么用它要么用本技能 | 仅 macOS；依赖 uv/pnpm/edge-tts；默认 edge 草声，克隆要显式授权 |
| [itwanger/chao-remotion](https://github.com/itwanger/chao-remotion) | 小超风格知识视频 skill；五步工作流、机制动画组件、逐章有声审片、本地算法提示音 | 技术科普、工程原理 | `engine: remotion` + 选用它的组件与「逐章审片」做法 | 火山 TTS 需自备 Key；可导入录音 |
| [heygen-com/hyperframes](https://github.com/heygen-com/hyperframes) | HTML+GSAP 的子合成动画 | 需要复杂 DOM/CSS 动效 | `engine: hyperframes` | 渲染/QA 要完整 ffmpeg（psnr/afade/alimiter） |
| [Yusuke710/manim-skill](https://github.com/Yusuke710/manim-skill) | Manim 的 skill（一幕一场景，分幕卡字幕起点） | 数学推导、公式、几何 | `engine: manim` | 节奏偏慢，适合中长片的教学段 |
| [wheresryan22/anatomy](https://github.com/wheresryan22/anatomy) | 等轴机械原理动画（涡扇、机芯、托卡马克） | 机械/结构工作原理 | 当作**画法 skill**，接入 `engine: remotion` 或它自己的管线 | 读它的 SKILL 规范，元素表风格 |
| [alexgreensh/anidoodle](https://github.com/alexgreensh/anidoodle) | 黑板粉笔手绘风 | 教学、K12、轻松科普 | 画法 skill | — |
| [lemomo-ai/lemo-opuscar](https://github.com/lemomo-ai/lemo-opuscar) | 铅笔在奶油纸上画图表，手写注（样例片见其 releases：深色 keynote / 蓝图 / 等轴 / 水墨 / 一笔画） | 概念讲解、数据故事 | 画法 skill | 样例 CC BY 4.0（署名） |
| [feitangyuan/onetake](https://github.com/feitangyuan/onetake) | 一镜到底变形（钉子→三角→钉子） | 极简单概念短片 | 画法 skill | **作者声明不能商用** |
| [actionow-ai/vvv](https://github.com/actionow-ai/vvv) | 模板契约式短视频（照片/文案/音乐填模板），带 `describe/validate/check` | 婚礼、社交短片、产品宣传 | 模板类短片可替代本技能 | 不生成视频和配音；早期项目，API 可能变 |
| [3b1b/manim](https://github.com/3b1b/manim) | Manim 本体 | — | 引擎底层 | — |
| [zhuyansen/awesome-claude-video-skills](https://github.com/zhuyansen/awesome-claude-video-skills) | 视频 skill 索引 + 16 个 skill 端到端实测横评（含渲染耗时、踩坑） | 选型前先看它的横评 | 选型参考 | 榜单会变，以实测为准 |
| [qualixar/brief2mp4](https://github.com/qualixar/brief2mp4) | 「一页 brief → 有出处的成片」，脚本每行带来源、渲染带 checks | 纪实/资料向、需要逐句溯源 | 可作 N2/N6 的流程参照 | 体量大，偏重自有工作流 |
| [iart-ai/explainer-video-skills](https://github.com/iart-ai/explainer-video-skills) | 6 个 skill：explainer / repo-launch / wrapped / diagram / whiteboard / isometric | 30–90s 说明片、图表渐显、白板手绘 | 画法/组件参考，接入 `engine: remotion` | 偏短视频，长片仍走本技能 |
| [feicaiclub/video-spec-builder](https://github.com/feicaiclub/video-spec-builder) | 访谈式提问，把模糊想法逼成精确到秒的逐秒分镜 `video-spec.md`，交 HyperFrames 渲染 | 只有想法没有分镜时 | 可借它的追问清单做 N1/N4 | 不负责渲染 |
| [BusyBee3333/animated-explainer-skills](https://github.com/BusyBee3333/animated-explainer-skills) | 单文件 HTML + GSAP 的 Kurzgesagt 风说明片；含 0.5s 分辨率两两重叠审计、retention/死区审计 | 概念讲解、强视觉动画 | 画法与「重叠审计」思路可借鉴 | GSAP 生态，与帧驱动舞台二选一 |
| [op7418/guizang-product-video-skill](https://github.com/op7418/guizang-product-video-skill) | 产品更新宣传片：卖点 → 文案 → 原创配乐 + 动作音效 → 渲染 | 软件/产品发布片 | 声音设计与发布片结构参考 | 面向产品宣传，非知识长片 |
| [mini-yifan/open-source-video-gen-skill](https://github.com/mini-yifan/open-source-video-gen-skill) | 一句话 → 成片（MiniMax H3 + 弹性 GPU），10 个技能 | 纯模型出片 | **不同路线**：本技能是代码动画 + 可审片 | 模型出片不可逐句控图 |

### 1.1 从相邻项目吸收的三条做法（已并入本技能）

1. **分镜必须精确到秒、拒绝形容词**（video-spec-builder）→ 本技能 N1 的时长预算 + N4 的「一句话一个锚」与段时长。
2. **文字重叠/死区要机器审计，不能只靠人眼**（BusyBee3333 的 0.5s 两两重叠审计、retention pass）→ 本技能的「成片 4s 抽帧扫全片 + 原分辨率复核」（[11 §3.5](11-pitfalls.md)）与 `qa_frames.py`。
3. **每句口播都要有来源、成片要被检查**（brief2mp4）→ 本技能 N2 的事实/易懂双检 + `check_project.py --final` 全项 PASS 才放行。

### 1.2 2026-12 追加：最值得拆的两个口播/宣传片 Skill 与组件库（详见 [13](13-open-assets.md) / [14](14-camera-craft.md)）

| 项目 | 星标 | 许可 | 为什么值得看 | 本技能怎么用 |
|---|---|---|---|---|
| [video-talkcraft](https://github.com/Vincentwei1021/video-talkcraft) | 3.0k | **PolyForm Noncommercial**（商用需授权） | 口播解说视频的"标准答案"之一：109 张动效卡、Apple 范式 token 体系、**反 PPT 镜头方法论**（极缓推拉相机 / 让位状态机 / 六式转场 / 排版预算 / 版式轮换）、三重验收 | **只学方法不抄代码**：蒸馏进 [14](14-camera-craft.md)，并用自研帧驱动舞台实现 |
| [video-shotcraft](https://github.com/Vincentwei1021/video-shotcraft) | 29.8k | Apache-2.0 | 产品宣传片：124 张镜头卡 / 150 镜 / 10 类，`aesthetic-rules.md`、`music-beat-sync.md`、Freesound 取音 + 登记流程、成片 QA | 镜头卡分类、可读性质检、Freesound 流程参考 |
| [remotion-dev/skills](https://github.com/remotion-dev/skills) | 10.6k | 见仓库 | Remotion 官方 Agent Skills | `engine: remotion` 时首选 |
| [remotion-bits](https://github.com/av/remotion-bits) / [remotion-ui](https://github.com/riaz37/remotion-ui) / [Onda](https://github.com/degueba/onda) / [snapcn](https://github.com/snapcndev/snapcn) / [Remocn](https://github.com/kapishdima/remocn) | 535 / 106 / 34 / — | 各自（多为 MIT） | Remotion 预制组件：图表、转场、文字揭示、仿软件 UI | 组件形态与转场清单参考 |
| [BrewReel](https://github.com/Finderchangchang/brewreel) / [make.pictures](https://github.com/make-pictures/make-pictures-studio) / [remotion-qa](https://github.com/GroMarketing/remotion-qa) / [audio-bed-check](https://github.com/oo-pibe/audio-bed-check) | 203 / 7 / 1 / 2 | Apache/MIT | "模型只写 storyboard，组件负责质感"的竖版片；视频工作室；可读性/音床 QA | 分工范式 + QA 思路 |
| [awesome-ai-motion](https://github.com/guanmo-ai/awesome-ai-motion) | 788 | 见仓库 | 动效/创意视频源码与提示词汇总（中文友好） | 找灵感与案例第一站 |

其余引擎/动效库（Motion Canvas、Revideo、Theatre.js、Motion、anime.js、Lottie、Rive、Manim、PixiJS、Three.js、rough-notation、number-flow）与**开源素材库/许可红线**统一在 [13-open-assets.md](13-open-assets.md)；图标用 `scripts/fetch_assets.py` 直接取。

### 1.3 2026-12 扩搜：讲解/知识片与反 PPT 门禁（详见 [13 §2.2–2.4](13-open-assets.md) / [15](15-explanation-design.md)）

| 项目 | 星标 | 许可 | 为什么值得看 | 本技能怎么用 |
|---|---|---|---|---|
| [HeyChengC/vibe-knowledge-film](https://github.com/HeyChengC/vibe-knowledge-film) | 2.2k | **MIT** | 与本书同引擎（Canvas+seek+Playwright+ffmpeg）的「Vibe 知识大赏」片；**讲解设计**（配图 vs 讲解、六种画法、找形象六问、三问）、两套外观、30s 样片先行 | 蒸馏成 [15-explanation-design.md](15-explanation-design.md)；N4 静帧审加「三问」 |
| [alchaincyf/huashu-art-motion](https://github.com/alchaincyf/huashu-art-motion) | 9.3k | MIT | 9 种解说语法 + 36 风格卡；`breakdown.py` 拆片、`film_gate.py` 反 PPT 门禁（13 支标定片） | 门禁思路 → `scripts/film_gate.py`（重写为 numpy+ffmpeg，加 explainer 档） |
| [Vincentwei1021/anything2explainer](https://github.com/Vincentwei1021/anything2explainer) | 4.4k | PolyForm NC | 量化预算（时长→字数/镜数/工时）、旁白空行=一镜、每镜停 1–1.5s | 预算数字进 15 §5 自查；**不抄代码** |
| [vincentsch/explainroo](https://github.com/vincentsch/explainroo) | 1.8k | 见仓库 | 16 个 skill 实测最快（2.0 分钟）：本地 Kokoro + Whisper 对字 + canvas | 本地配音 + 强制对齐路线参考 |
| [OpenMontageInc/OpenMontage](https://github.com/OpenMontageInc/OpenMontage) | 92k | 见仓库 | 12 流水线 / 700+ skill 的全能工作室；参考视频驱动 | 过重，长片不选；看它的参考片拆解流程 |
| [zhuyansen/awesome-claude-video-skills](https://github.com/zhuyansen/awesome-claude-video-skills) | — | — | 794 仓库索引 + 16 skill 端到端实测（裸 agent 4.4 分钟也过四项检查） | **选型先看这份实测**：skill 的价值在风格/流程/素材，不在出片能力 |

**结论**：讲解设计（15）补的是「讲得懂」，film_gate 补的是「别像 PPT」的量化门禁，两者都只读产物、不改引擎；引擎与画法仍按 §1 选。

## 2. 参考库 / 选题与风格灵感

| 资源 | 用处 |
|---|---|
| [Awesome AI Motion](https://guanmo-ai.github.io/awesome-ai-motion/) | 1000+ AI 动画，按题材分类、可播放，部分附提示词与源码 |
| [awesome-opus5-5-videos](https://github.com/yihui-dev/awesome-opus5-5-videos)、[awesome-claude-5-5-videos](https://github.com/athemeroy/awesome-claude-5-5-videos) | 700+ 案例与公开提示词 |
| [Skillry](https://skillry.dev/ai-videos/opus-5-5) | 同一提示词的多版本重做，方便对比风格 |

## 3. 写作 / 审阅工作台（可选）

文章的工作流是 Obsidian + Claude Code：Claudian 插件在笔记旁边开 agent，Review Comments 划线批注，Canvas 摆静帧/抽帧审片，Bases 记任务看板。不想装 Obsidian 也能用本技能的等价物：

| 文章做法 | 本技能等价物 |
|---|---|
| Obsidian 笔记 + 锁定段 | `script/narration.md` 的 `[locked]` |
| 划线评论 | `review/board.jsonl`（一条一行） |
| Canvas 摆静帧逐句批注 | `storyboard/renders/kf-*.png` + `shots[].sentence` + board |
| Bases 看板 | `check_project.py` 看板统计（open/fixed 数） |
| 模型分工（Claude 写代码 / GPT 审稿 / Gemini 声音） | DeepSeek flash/pro + 视觉 + 内置 TTS/ASR（见 [09](09-deepseek.md)） |

## 4. 怎么装（宿主是 Claude Code / Codex 等）

```bash
# 本技能：软链接进宿主 skills 目录
git clone <本技能仓库> ~/projects/vibe-video-deepseek
ln -s ~/projects/vibe-video-deepseek ~/.claude/skills/vibe-video-deepseek
# 或 npx skills add <owner>/vibe-video-deepseek

# 默认引擎（二选一或都装）
npx remotion skills add     # 在 Remotion 工程目录内

# 其他画法 skill：按其 README 安装（通常 `npx skills add owner/repo` 或手动软链）
```

宿主用 DeepSeek：见 [09 §8](09-deepseek.md) 的环境变量（`ANTHROPIC_BASE_URL=https://api.deepseek.com/anthropic` 等）。

## 5. 选型守则

1. **一个系列只用一个引擎 + 一套画法**。中途换引擎等于重做元素表。
2. 选型看三件事：题材匹配度、许可（能不能商用）、渲染速度。先用**最难镜头**各跑一个小样再定（文章：Three.js 两天原型被 Blender 一晚推翻）。
3. 别人的 skill 是「画法/构图约定」，本技能是「制片流程」；冲突时以本技能的节点与 SSOT 为准，画法听对方的。
4. 记录 `project.toml`：`engine = "remotion"`、`style_skill = "chao-knowledge-video"`、`remotion_skills = ["remotion-markup", "remotion-render"]`。
