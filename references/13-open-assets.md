# 13 · 开源素材库与工具全景（可商用 / 许可红线）

做片子的差距，一半在方法，一半在**素材与组件从哪来**。这份清单是"能直接拿来用的开源仓库/素材库"的汇总：
每条给出**用途、许可、接入位置**，避免临时搜图、搜音效踩版权雷。
星标数是 2026-12-29 通过 GitHub API 实测的快照（只作热度参考，会变）；许可以仓库 LICENSE / 站点当前页面为准，**下载前再核一次**。

> 配套脚本：`scripts/fetch_assets.py`
> - `list` 打印本清单的速查表（离线）
> - `search "brain" --set lucide` 搜 Iconify 图标
> - `icon lucide:brain lucide:smartphone --out video/assets/icons --color "#FFC24B"` 下载 SVG 并自动写 `CREDITS.md`
>
> 配套阅读：[10-resources.md](10-resources.md)（画法/引擎类 skill 选型）、[14-camera-craft.md](14-camera-craft.md)（镜头动效怎么做）、[08-compliance.md](08-compliance.md)（合规）。

---

## 1. 引擎与动效库（代码 → 成片）

| 项目 | ★ | 许可 | 用途 / 什么时候选 | 注意 |
|---|---|---|---|---|
| [remotion-dev/remotion](https://github.com/remotion-dev/remotion) | 82.3k | 个人与小团队免费，**>3 人公司需商业授权** | React 帧驱动视频，生态最大（模板/组件库见 §2） | 商用先看 license，别闭眼用 |
| [motion-canvas/motion-canvas](https://github.com/motion-canvas/motion-canvas) | 21.8k | MIT | 代码动画 + 时间线编辑器，适合图解/教学动画 | 编辑器重，长流水线不如 Remotion |
| [redotvideo/revideo](https://github.com/redotvideo/revideo) | — | Apache-2.0 | Motion Canvas 的程序化视频分支（渲染 API） | 生态比 Remotion 小 |
| [theatre-js/theatre](https://github.com/theatre-js/theatre) | 13.5k | Apache-2.0 | 浏览器里的序列器 / 参数化动效编辑 | 配合 three.js 更顺手 |
| [motiondivision/motion](https://github.com/motiondivision/motion) | 37.7k | MIT | 弹簧 / 时间线 / 布局动画（前 Framer Motion） | Web 交互动效首选；本舞台是自研帧驱动，不直接依赖 |
| [juliangarnier/anime](https://github.com/juliangarnier/anime) | 76.7k | MIT | 轻量时间线、SVG 形变、stagger | 可桥接 Remotion（seek 模式，见 14 §6） |
| [greensock/GSAP](https://github.com/greensock/GSAP) | 33.3k | **免费但非开源**（Webflow 所有，许可有限制） | 最强时间线 / ScrollTrigger | 许可并非 OSI；需要绝对自由时选 Motion/anime |
| [airbnb/lottie-web](https://github.com/airbnb/lottie-web) | 33.5k | MIT（动画文件各自许可） | 播放 AE 导出的 JSON 动画；LottieFiles 免费区可下 | Lottie 文件许可逐条看，商用注意作者条款 |
| [rive-app/rive-wasm](https://github.com/rive-app/rive-wasm) | 1.1k | 运行时 MIT；编辑器有免费档 | 交互式矢量动画（状态机） | 导出文件格式为 .riv |
| [ManimCommunity/manim](https://github.com/ManimCommunity/manim) | 45.2k | MIT | 数学 / 公式 / 几何推导动画（3b1b 流） | 节奏慢，适合教学段 |
| [pixijs/pixijs](https://github.com/pixijs/pixijs) | 49.4k | MIT | WebGL 2D：粒子、滤镜、bloom、shader | 想做真粒子/辉光时用 |
| [mrdoob/three.js](https://github.com/mrdoob/three.js) | 123.3k | MIT | 3D 相机、景深、透视卡片墙、地球 | Chromium 需开 ANGLE 的 WebGL |
| [konvajs/konva](https://github.com/konvajs/konva) / [fabricjs/fabric.js](https://github.com/fabricjs/fabric.js) | 15.6k / 31.6k | MIT | Canvas 场景图 / SVG↔Canvas | 复杂图层交互时用 |
| [d3/d3](https://github.com/d3/d3) | 114.3k | ISC | 数据可视化（比例尺、路径生成、力导向） | 图表动画的金标准；直接画 SVG 也行 |
| [rough-stuff/rough-notation](https://github.com/rough-stuff/rough-notation) | 9.8k | MIT | 手绘圈注 / 下划线 / 划线（"红线划掉"的手绘版） | 用它的几何思路，自己用 SVG 实现更可控 |
| [barvian/number-flow](https://github.com/barvian/number-flow) | 8.2k | MIT | 数字滚动（tabular 防抖宽） | 做"计数"镜头 |
| [mojs/mojs](https://github.com/mojs/mojs) | 19.0k | MIT | 爆发/粒子/形状动效 | 维护放缓，注意兼容 |
| [daybrush/scenejs](https://github.com/daybrush/scenejs) | 2.8k | MIT | 时间线动画 | 小众 |

**选型结论（本 skill）**：默认 `engine: hyperframes`（HTML/SVG/帧驱动，无外部重依赖）或 `engine: remotion`；需要数学推导用 Manim；需要 WebGL 粒子/3D 时把 PixiJS/Three 当"画布"嵌进同一帧驱动舞台（`setTime(t)` 同步 seek，见 14 §6）。**GSAP 可读不可依赖为"开源"**。

---

## 2. 同类视频 Agent Skill / 模板项目（学方法，不盲搬）

**看它们的规则与工艺，不要整段复制代码**（各仓库许可不同，见"许可"列）。2026-12-31 扩搜后分四节：2.1 早期收录、2.2 讲解/知识片、2.3 动效/宣传/短视频、2.4 平台/索引与实测。

### 2.1 核心对标（2026-12 上旬收录）

| 项目 | ★ | 许可 | 是什么 | 本 skill 采纳了什么 |
|---|---|---|---|---|
| [Vincentwei1021/video-talkcraft](https://github.com/Vincentwei1021/video-talkcraft) | 3.0k | **PolyForm Noncommercial 1.0.0**（商用需授权） | 口播解说视频 Agent Skill：109 张动效配方卡、Apple 范式视觉语言、**反 PPT 镜头方法论**（极缓推拉相机 / 让位状态机 / 六式运动转场 / 排版预算 / 版式轮换）、三重验收 | 方法论蒸馏进 [14-camera-craft.md](14-camera-craft.md)；**代码与卡片不复制** |
| [Vincentwei1021/video-shotcraft](https://github.com/Vincentwei1021/video-shotcraft) | 29.8k | Apache-2.0 | 产品宣传片 Agent Skill：124 张镜头卡 / 150 镜、10 类（开场/相机/转场/排印/UI 入场/交互/数据/光效/节奏/结尾）、`aesthetic-rules.md`、`music-beat-sync.md`、Freesound 取音流程、成片 QA | 镜头卡分类法、视觉 QA 清单、Freesound 线索；作为对标基准（§6） |
| [remotion-dev/skills](https://github.com/remotion-dev/skills) | 10.6k | 见仓库 | Remotion 官方 Agent Skills 集 | 引擎侧最佳实践（已在 10-resources） |
| [anthropics/skills](https://github.com/anthropics/skills) | 213.4k | 见仓库 | Anthropic 官方 Agent Skills 仓库（skill 写法、文档/表格/设计规范范式） | skill 结构参考 |
| [ComposioHQ/awesome-claude-skills](https://github.com/ComposioHQ/awesome-claude-skills) / [hesreallyhim/awesome-claude-code](https://github.com/hesreallyhim/awesome-claude-code) | 82.4k / 61.0k | 见仓库 | Claude Skills / Claude Code 资源索引 | 找新 skill 的入口 |
| [Finderchangchang/brewreel](https://github.com/Finderchangchang/brewreel) | 203 | Apache-2.0 | 竖版宣传片 skill：**便宜模型只写 storyboard JSON**，内置 Remotion 组件负责布局/动效/配乐/渲染 | "模型只写结构、引擎负责质感和排版"的分工 |
| [make-pictures/make-pictures-studio](https://github.com/make-pictures/make-pictures-studio) | 7 | MIT | Video-as-Code 工作室 + Claude Code skills（60fps、R3F/2D 套件） | 概念对标 |
| [av/remotion-bits](https://github.com/av/remotion-bits) | 535 | 见仓库 | Remotion 预制动效组件（图表/转场/文字揭示） | 组件形态参考 |
| [riaz37/remotion-ui](https://github.com/riaz37/remotion-ui) / [degueba/onda](https://github.com/degueba/onda) / [snapcndev/snapcn](https://github.com/snapcndev/snapcn) / [kapishdima/remocn](https://github.com/kapishdima/remocn) | 106 / 34 / — | MIT 等 | Remotion 组件库（Onda 70 组件 18 转场；snapcn 仿软件 UI） | 组件样式与转场清单 |
| [remotion-dev/github-unwrapped](https://github.com/remotion-dev/github-unwrapped) | 1.35k | 见仓库 | GitHub 年度报告视频（大型完整 Remotion 工程） | 数据驱动视频的工程结构 |
| [GroMarketing/remotion-qa](https://github.com/GroMarketing/remotion-qa) | 1 | MIT | 静音可读性 QA：读不完/过快/被 UI 遮挡/字号下限 | 可读性门禁思路（并入 14 §7 验收） |
| [oo-pibe/audio-bed-check](https://github.com/oo-pibe/audio-bed-check) | 2 | MIT | 音床循环接缝 / 电平跳变 / 人声分离度检查（BS.1770） | 音频门禁参考（本 skill 用 loudnorm + qa_frames） |
| [harry0703/MoneyPrinterTurbo](https://github.com/harry0703/MoneyPrinterTurbo) | 151.3k | MIT | 主题 → 文案 → 素材 → 成片（短视频自动化） | 面向搬运素材流，非原创动效；**不推荐做知识片** |
| [RayVentura/ShortGPT](https://github.com/RayVentura/ShortGPT) | 8.3k | MIT | AI 短视频框架（脚本/配音/TTS/编辑） | 同上，参考流水线 |
| [Huanshere/VideoLingo](https://github.com/Huanshere/VideoLingo) | 19.9k | Apache-2.0 | 字幕切分/翻译/对齐/配音流水线 | 字幕断句与时间对齐可借鉴 |
| [jianchang512/pyvideotrans](https://github.com/jianchang512/pyvideotrans) | 20.3k | GPL-3.0 | 视频翻译 + 字幕 + 配音工具 | 配音流水线参考 |
| [codevideo/codevideo](https://github.com/codevideo/codevideo) | — | 见仓库 | 程序化代码演示视频 | 代码/终端动画素材灵感 |
| [guanmo-ai/awesome-ai-motion](https://github.com/guanmo-ai/awesome-ai-motion) | 788 | 见仓库 | 动效/创意视频源码与提示词汇总（中文友好） | **找灵感与案例的第一站** |
| [sindresorhus/awesome](https://github.com/sindresorhus/awesome) | 560.6k | CC0 | 各类 awesome 总入口 | 按需继续挖 |

> **许可提醒**：video-talkcraft 是 **非商用许可**（商用需作者授权），不要复制它的代码/卡片进商用工程；把它的公开方法论当作学习材料，结合 video-shotcraft（Apache-2.0）与 Remotion 官方文档，用你自己的代码实现。本 skill 的 14 号文档就是"用自己的话 + 自己的帧驱动舞台"实现的版本。

### 2.2 2026-12 扩搜：讲解/知识片（最贴近本技能的一类）

索引来自 [zhuyansen/awesome-claude-video-skills](https://github.com/zhuyansen/awesome-claude-video-skills)（收录 794 个仓库、10 类、逐仓安全评级）与 2026-12-30 的二次检索；星标为当时快照。

| 项目 | ★ | 许可 | 是什么 | 本 skill 采纳了什么 |
|---|---|---|---|---|
| [HeyChengC/vibe-knowledge-film](https://github.com/HeyChengC/vibe-knowledge-film) | 2.2k | **MIT** | 抖音「Vibe 知识大赏」式无旁白知识短片：Canvas + seek(t) + Playwright + ffmpeg（与本技能同一套引擎）；两套外观「夜曲/寓言」、**讲解设计**（配图 vs 讲解、六种画法、找形象六问、三问）、30 秒样片先行 | **讲解设计整节蒸馏进 [15-explanation-design.md](15-explanation-design.md)**；「先 30 秒再全片」「每镜三问」并入 N4/N5 自查 |
| [alchaincyf/huashu-art-motion](https://github.com/alchaincyf/huashu-art-motion) | 9.3k | MIT | 36 种艺术风格配方卡 + 9 种解说语法（Kurzgesagt/Vox/白板/3B1B/故事/动态字体/Keynote/财经…）；`breakdown.py` 拆参考片（转场/节拍/运动热图）、`qa.py`、**`film_gate.py` 反 PPT 门禁**（只读 mp4，标定阈值） | `film_gate.py` 的指标与阈值思路 → 本技能 `scripts/film_gate.py`（numpy+ffmpeg 重写，加 explainer 档）；9 种解说语法作版式参考 |
| [Vincentwei1021/anything2explainer](https://github.com/Vincentwei1021/anything2explainer) | 4.4k | PolyForm Noncommercial | 选题 → 黑底动效讲解片（Remotion，TTS + 字幕 + 章节进度条）；**量化预算表**（时长→字数/镜数/工时）、旁白空行 = 一镜、每镜停 1–1.5s | 预算数字写进 15 §5 作自查；**非商用，只学方法不抄代码** |
| [doorlessai/explainer-video](https://github.com/doorlessai/explainer-video) | 7.9k | 见仓库 | 用 Three.js/Canvas 复刻 100+ 爆款科普频道画风（Vox/Kurzgesagt/Fern/3B1B），纯代码零模型成本 | 画风清单（按频道对画法）可当 N3 试镜的参照 |
| [doorlessai/stickman-video-director](https://github.com/doorlessai/stickman-video-director) | 15.6k | MIT | 脚本 → 火柴人动画短片（20+ 风格、配音、字幕、音效） | 极简角色也能撑片：角色 = 几笔 + 表情 + 接地影（本片 seg-001 角色同思路） |
| [vincentsch/explainroo](https://github.com/vincentsch/explainroo) | 1.8k | 见仓库 | 本地 Kokoro 配音 + Whisper 对字 + canvas 渲染；**16 个 skill 横评里最快（2.0 分钟）** | 「句级 TTS + 强制对齐」组合与本地化路线（本技能 04 有等价物） |
| [adithya-s-k/manim_skill](https://github.com/adithya-s-k/manim_skill) | 1.5k | 见仓库 | Manim 版 3Blue1Brown 风动画 skill | `engine: manim` 时的画法参考（与 10-resources 的 manim-skill 同类） |
| [chuspeeism/dashi-animationstyle](https://github.com/chuspeeism/dashi-animationstyle) | 561 | 见仓库 | 中文知识口播 → 7 种画风讲解动画（HTML/Canvas 逐帧） | 中文口播片的画风切换清单 |
| [hi-nikola/hand-drawn-explainer-video-nikola](https://github.com/hi-nikola/hand-drawn-explainer-video-nikola) | 553 | 见仓库 | 中文手绘讲解（逐笔故事、双语义岛、程序动画） | 手绘风「逐笔出现」的节奏参考 |
| [howoneai/xiaolin-explainer-packaging](https://github.com/howoneai/xiaolin-explainer-packaging) | 93 | 见仓库 | 小Lin说风格包装（Remotion）：**版式只是骨架、每期重做「画法/道具」**；7 套整体画风、20 种道具画风、逐帧质检 | 「每期重做画法」写进 03-style 的 N3 试镜；7 套主题 = 整体画风概念 |
| [Moh4696/cinematic-skill](https://github.com/Moh4696/cinematic-skill) | 2.5k | 见仓库 | 旁白电影：照片/地图/卡片间连续运镜，与声音同步 | 连续运镜（一镜到底的相机路径）参考 |
| [SunandBean/paper2video](https://github.com/SunandBean/paper2video) / [znyupup/knowledge-explainer-skill](https://github.com/znyupup/knowledge-explainer-skill) | 66 / 85 | 见仓库 | 论文/文稿 → 带旁白讲解片（Three.js / Remotion） | 与本技能 N1–N2 的「论文精读」题材对齐 |
| [iart-ai/motion-skills](https://github.com/iart-ai/motion-skills) | 3.9k | MIT | 19 个片型包 / 50+ skill：动态字体、数据可视化、讲解、TikTok/Reels、WebGL、Manim；带本地预览标注工具 `npx iart-motion` | 按片型拆包的写法（skill 组织）；「点选画面再改」的审片方式 |

### 2.3 2026-12 扩搜：动效 / 宣传片 / 短视频

| 项目 | ★ | 许可 | 是什么 | 可借的 |
|---|---|---|---|---|
| [alchaincyf/huashu-motion](https://github.com/alchaincyf/huashu-motion) | 4.0k | 见仓库 | 商业级发布片（会作曲、能指着画面改） | 「指着画面改」= 把审片批注落到坐标 |
| [howseen-ai/claude-motion-design](https://github.com/howseen-ai/claude-motion-design) | 743 | MIT | **HTML + Playwright + ffmpeg**（与本技能同架构）：`seek(t)`、闭式弹簧、对数空间相机、子帧运动模糊、**pop/单帧闪白检测**、**按频段找 drop**（不信任自动节拍器）、SFX 按实测峰值落点 | 单帧闪白检测、按频段找 drop、180° 快门的子帧运动模糊 → 14 §6 可选增强 |
| [bestagentkits/motion-video-skill](https://github.com/bestagentkits/motion-video-skill) | 187 | MIT | 节拍卡点 1080p 动效片：强制对齐 → 拍点网格 → 按小节拼接配乐 → lint/check/snapshot → remux；配乐比人声低 4–6dB、每段配乐对拍 ±2ms | 拍点对齐的验收口径（07 混音 / 12 基准可加） |
| [noamdorr/saas-product-demo-video](https://github.com/noamdorr/saas-product-demo-video) | 102 | 见仓库 | 20–60s 产品片：librosa 拍点检测、**jerk report（镜头抖动报告）、attention pass（注意力扫描）**、90 条 gotchas | 「jerk/attention」类审片指标；90 条踩坑的写法 |
| [op7418/guizang-product-video-skill](https://github.com/op7418/guizang-product-video-skill) | 762 | 见仓库 | 复用真实产品组件与设计语言的更新宣传片 | 真实 UI 截图当素材（`compliance` 记来源） |
| [AbubakrChan/product-launch-motion](https://github.com/AbubakrChan/product-launch-motion) | 405 | 见仓库 | 单形连续变形、弹簧、光标驱动、节拍同步 SFX、60fps 动态模糊 | 连续变形（morph）转场；光标驱动演示 |
| [BusyBee3333/animated-explainer-skills](https://github.com/BusyBee3333/animated-explainer-skills) | 55 | MIT | 单文件 HTML + GSAP 的 Kurzgesagt 风；**0.5s 分辨率两两重叠审计**、retention/死区审计 | 0.5s 密集扫 → 本技能 `layout_audit.py --sweep 0.5`（实测抓到 5 段交叉叠字） |
| [feitangyuan/onetake](https://github.com/feitangyuan/onetake) | 2.0k | **不可商用** | 一镜到底变形 | 只学"一镜"方法 |
| [geekjourneyx/hyperframes-motion-director](https://github.com/geekjourneyx/hyperframes-motion-director) / [tugrawork-creator/saas-motion-kit](https://github.com/tugrawork-creator/saas-motion-kit) / [Sunwood-ai-labs/hyperframes-motion-reel-skill](https://github.com/Sunwood-ai-labs/hyperframes-motion-reel-skill) | 472 / 251 / 164 | 见仓库 | 中文优先的 HyperFrames 动效 skill（节拍同步、24 转场、100 分镜主题） | `engine: hyperframes` 时的工艺参考 |
| [echris6/motion-video-kit](https://github.com/echris6/motion-video-kit) / [lemomo-ai/lemo-opuscar](https://github.com/lemomo-ai/lemo-opuscar) / [JohnHeibel/ClaudeAnimationBase](https://github.com/JohnHeibel/ClaudeAnimationBase) | 1.3k / 34.6k / 3.9k | 见仓库 | 动效原则+音效设计；39 种影片风格；手绘卡通套件 | 风格卡（N3 试镜）与表演情绪表 |

### 2.4 2026-12 扩搜：平台 / 工具 / 索引与实测

| 项目 | ★ | 说明 |
|---|---|---|
| [zhuyansen/awesome-claude-video-skills](https://github.com/zhuyansen/awesome-claude-video-skills) | — | **794 仓库索引 + 16 个 skill 端到端实测**（同一条 15s 片、无任何模型 key、Claude Opus 5.5）：16/16 全部通过「能播放/时长尺寸/文案读得到/画面在动」四项；**不装 skill 的裸 Claude Code 4.4 分钟也通过**；explainroo 2.0 分钟最快、hyperframes 23.5 分钟最慢；结论：**skill 的价值在风格、流程、处理已有素材，不在"能不能出片"** |
| [heygen-com/hyperframes](https://github.com/heygen-com/hyperframes) | 116.8k | HTML → 视频的渲染器（agent 原生）；本技能 `engine: hyperframes` 的上游 |
| [OpenMontageInc/OpenMontage](https://github.com/OpenMontageInc/OpenMontage) | 92.0k | 开源 agent 视频制作系统：12 条流水线、100+ 工具、700+ skill 知识文件；参考视频驱动（粘链接 → 分析节奏/转场 → 差异化方案） |
| [hypit-ai/hypit](https://github.com/hypit-ai/hypit) | 33.9k | 复刻爆款流程（换脸/换文案/换 B-roll，一次 100 变体）——搬运路线，**不做知识片** |
| [nexu-io/openmotion](https://github.com/nexu-io/openmotion) | 21.8k | 逆向分析任意视频 → HTML 重制/编辑/渲染（Motion.md）；拉片重制参考 |
| [remotion-dev/skills](https://github.com/remotion-dev/skills) | 10.6k | 官方 Agent Skills 已扩到 16 个：新增 `remotion-maps`（地图动画/3D 飞行）、`remotion-elements`（组件库）、`remotion-captions`、`remotion-multimedia`（Mediabunny）、`remotion-license`、`remotion-docs` 等；`npx remotion skills add` 安装 |
| [vibe-motion/skills](https://github.com/vibe-motion/skills) / [digitalsamba/agent-video-toolkit](https://github.com/digitalsamba/agent-video-toolkit) | 3.2k / 3.2k | 通用视频 skill 集 / Claude Code 视频工具包（16 个实测里 4.4 分钟出片） |
| [yihui-dev/awesome-opus5-5-videos](https://github.com/yihui-dev/awesome-opus5-5-videos) | 16.4k | 703 条代码动画视频 prompt（418 条可复现），找灵感与 N3 试镜参考 |
| [nexu-io/opengame](https://github.com/nexu-io/opengame)（`video` skill） | 7.9k | Apache-2.0；`motion-craft.md` / `motion-phrases.md` / `edit.md` 等 19 个参考文件，含「参考视频重制」「字幕驱动竖屏」流程 |

> **实测给出的三条选型结论**（2026-12）：① 只有出片需求时，裸 agent + 好引擎就够；要**稳定风格/可维护/可审片**才需要 skill。② 渲染耗时差 10 倍（2–23.5 分钟），长片别选最重的流水线。③ 同类 skill 的代码许可混杂（MIT / Apache / PolyForm NC / 不可商用），**只学方法不抄代码**，抄了要能在 `compliance.md` 里写清许可。

---

## 3. 图标 / 插画 / Emoji

| 来源 | 许可 | 说明 |
|---|---|---|
| [Iconify](https://iconify.design/)（[iconify/iconify](https://github.com/iconify/iconify) 6.5k★） | 按图标集（ISC/MIT/Apache-2.0/CC-BY-4.0 混合） | **首选**：一套 API 覆盖 200+ 集（Lucide/Tabler/Phosphor/Material/Simple Icons…）。`scripts/fetch_assets.py icon` 即走它，CREDITS.md 自动记许可 |
| [Lucide](https://github.com/lucide-icons/lucide) 26.8k★ | ISC | 线性图标 1900+，风格统一，与文字基线易对齐 |
| [Tabler Icons](https://github.com/tabler/tabler-icons) 23.2k★ | MIT | 7000+，线性 24px 网格 |
| [Phosphor](https://github.com/phosphor-icons/core) | MIT | 6 种字重（thin→fill），适合"图标作主体" |
| [Bootstrap Icons](https://github.com/twbs/icons) 8.2k★ / [Font Awesome Free](https://github.com/FortAwesome/Font-Awesome) 77.1k★ | MIT / 图标 CC-BY-4.0（免费档） | 覆盖面广；FA 免费档需署名 |
| [Twemoji](https://github.com/twitter/twemoji) 17.9k★ | 图形 CC-BY 4.0 | 彩色 emoji 矢量（比系统 emoji 可控），**必须署名** |
| [OpenMoji](https://github.com/hfg-gmuend/openmoji) 4.6k★ | CC-BY-SA 4.0 | 开放 emoji；SA 有传染性，商用谨慎 |
| [Noto Emoji](https://github.com/googlefonts/noto-emoji) 5.2k★ | OFL / Apache | 单色 emoji 字体，适合文字混排 |
| [unDraw](https://undraw.co/) / [Storyset](https://storyset.com/) | unDraw 免署名商用（内置许可）；Storyset 免费需署名 | 扁平人物插画；**风格偏网页**，知识片要统一调性再上 |
| [OpenGameArt](https://opengameart.org/) / [Kenney](https://kenney.nl/assets) | 逐条 / CC0 | 游戏素材（角色、图标、UI 包），CC0 的 Kenney 包最省心 |

**用法纪律**：同片图标统一为**一套集 + 一种线宽**（线性就全线性）；图标色只跟主题 token（`--accent` / `--muted`），别混入第二强调色；CC-BY 的 emoji/图标在片尾或 `compliance.md` 署名。

---

## 4. 字体（中文优先）

| 字体 | 许可 | 调性 / 适用 |
|---|---|---|
| [Smiley Sans 得意黑](https://github.com/atelier-anchor/smiley-sans) 15.0k★ | OFL-1.1 | 标题斜体黑，动感强（本 skill 默认标题字） |
| [Source Han Sans / Serif 思源黑/宋](https://github.com/adobe-fonts/source-han-serif) 9.9k★ | OFL-1.1 | 正文黑体 / 衬线大标题（报纸感、人文感）；本机通常已装 Noto CJK |
| [LXGW WenKai 霞鹜文楷](https://github.com/lxgw/LxgwWenKai) 27.7k★ | OFL-1.1 | 楷体气质，人文/历史/情绪片 |
| [Google Fonts](https://fonts.google.com/)（[google/fonts](https://github.com/google/fonts) 21.0k★） | 多数 OFL / Apache-2.0 | 西文标题与数字：Archivo Black、Bebas Neue、Playfair Display、Fraunces、Space Grotesk 等 |
| [Inter](https://github.com/rsms/inter) 20.2k★ | OFL-1.1 | 西文正文/数字（`tabular-nums`） |
| [JetBrains Mono](https://github.com/JetBrains/JetBrainsMono) 13.3k★ | OFL-1.1 | 代码/数据等宽 |

**规则**：① 中文字体文件大（Smiley ~5–8MB），只装 `.otf/.ttf` 进 `video/assets/fonts/`，`@font-face` 引用；② 标题 1 款 + 正文 1 款 + 等宽 1 款，别超过 3 款；③ **OFL 允许商用但改字体文件后必须改名**；④ 数字用 `tabular-nums`（本片 `.mono` 已设 `font-variant-numeric: tabular-nums`）。

---

## 5. 音频：音效 / 配乐 / 语音

| 来源 | 许可 | 说明 |
|---|---|---|
| [Freesound](https://freesound.org/) | **逐条**：CC0 / CC-BY / CC-BY-NC | 70 万+ 音效；可按许可筛选；`video-shotcraft` 的 `sfx-sourcing.md` 有搜索→下载→测量→登记的完整流程可参考；API 需 token |
| [Pixabay Music & SFX](https://pixabay.com/music/) | Pixabay Content License | 配乐/音效免署名商用（禁转售原件、禁以素材本身做竞争平台） |
| [Mixkit](https://mixkit.co/) | Mixkit License | 音效/配乐/视频模板，免署名商用 |
| [Kenney Audio](https://kenney.nl/assets) / [Sonniss GDC Bundle](https://sonniss.com/gameaudiogdc) | CC0 / Sonniss 免版税 | 游戏风短音效 / 每年数 GB 影视级音效库 |
| [Free Music Archive](https://freemusicarchive.org/) / [Incompetech](https://incompetech.com/music/) | 逐曲 CC（多为 CC-BY） | 独立配乐，记住署名 |
| [rany2/edge-tts](https://github.com/rany2/edge-tts) 13.0k★ | GPL-3.0 工具；语音受微软服务条款 | 本 skill `scripts/tts_edge.py` 已接入，免费中文神经语音 + 字级时间戳 |
| [hexgrad/kokoro](https://github.com/hexgrad/kokoro) 11.2k★ | Apache-2.0（权重另见） | 本地轻量 TTS |
| [FunAudioLLM/CosyVoice](https://github.com/FunAudioLLM/CosyVoice) / [RVC-Boss/GPT-SoVITS](https://github.com/RVC-Boss/GPT-SoVITS) / [SWivid/F5-TTS](https://github.com/SWivid/F5-TTS) 15.8k★ | 各自许可（F5-TTS MIT） | 高拟真中文 TTS / 克隆（需授权使用声音） |
| [facebookresearch/audiocraft](https://github.com/facebookresearch/audiocraft)（MusicGen） | 代码 MIT；**权重 CC-BY-NC 4.0（禁商用）** | 生成配乐；商用片别用 MusicGen 权重 |
| [Stability-AI/stable-audio-tools](https://github.com/Stability-AI/stable-audio-tools) 3.9k★ | 代码 MIT；权重有专属社区许可 | 音频生成 |
| [openai/whisper](https://github.com/openai/whisper) 116.8k★ | MIT | ASR / 字幕时间对齐 / 质检"念错字" |

**本 skill 的做法**：默认**程序化合成配乐与音效**（工程内 `audio/synth_audio.py`，模板见 `scripts/synth_audio.py`；零版权风险、可复现），外部音效只补"关键 3–6 个"（转场 whoosh、命中 ding、翻页 click），并写进 `compliance.md`；旁白混音仍守 -14 LUFS / TP ≤ -1 dBFS（见 07）。

---

## 6. 图片 / 视频 / 纹理 / 3D 素材

| 来源 | 许可 | 适用 |
|---|---|---|
| [Pexels](https://www.pexels.com/) / [Unsplash](https://unsplash.com/) / [Pixabay](https://pixabay.com/) | Pexels License / Unsplash License / Pixabay Content License | 照片、B-roll、纹理；免署名商用，但**不得转售原图/原片**、不得暗示模特代言 |
| [Coverr](https://coverr.co/) / [Mixkit](https://mixkit.co/) | Coverr License / Mixkit License | 视频背景素材 |
| [Poly Haven](https://polyhaven.com/) | CC0 | HDRI、PBR 纹理、3D 模型 |
| [NASA Image Library](https://images.nasa.gov/) | Public Domain（NASA 标识受限） | 太空/地球/科研影像 |
| [Wikimedia Commons](https://commons.wikimedia.org/) / [Internet Archive](https://archive.org/) | 逐文件（多为 CC-BY-SA / PD） | 历史影像、旧广告、档案图（注意 SA） |
| [Haikei](https://haikei.app/) / [fffuel](https://www.fffuel.co/) / [Hero Patterns](https://heropatterns.com/) / [SVGBackgrounds](https://www.svgbackgrounds.com/) | 生成的 SVG 可商用（工具条款） | Mesh 渐变、噪点、波浪、网格底纹；本片背景用 CSS 渐变 + feTurbulence 自给自足 |
| [Blender](https://github.com/blender/blender) 24.6k★ | GPL | 3D 模型/程序化场景渲染（可用其命令行渲染静帧当素材） |
| [danielgatis/rembg](https://github.com/danielgatis/rembg) 26.5k★ / [xinntao/Real-ESRGAN](https://github.com/xinntao/Real-ESRGAN) 38.5k★ | MIT / BSD-3 | 抠图 / 放大修复（老照片、低清素材） |

**纪律**：知识片优先"**自己画**（SVG/HTML/CSS）"，实拍/B-roll 只当证据或氛围底床；同一条素材相邻镜不重复（见 14 §4 版式轮换）；外链素材一律登记到 `compliance.md`（来源/作者/许可/是否署名）。

---

## 7. 许可红线（一页速查）

| 许可 | 能否商用 | 是否要署名 | 注意 |
|---|---|---|---|
| CC0 / Public Domain | ✅ | 不需要（礼貌署名） | 最省心 |
| CC-BY 4.0 | ✅ | **必须署名 + 标许可 + 是否修改** | Twemoji、Freesound CC-BY、Incompetech |
| CC-BY-SA | ✅ | 必须署名 + **衍生作品同许可** | OpenMoji、部分 Wikimedia；商业闭源片谨慎 |
| CC-BY-NC | ❌ 商用禁止 | — | MusicGen 权重、部分 Freesound |
| OFL 字体 | ✅ | 一般不必（随附许可） | 改字体文件须改名 |
| MIT / ISC / BSD / Apache-2.0 | ✅ | Apache 需保留 NOTICE | 代码/库 |
| GPL / AGPL | ✅ 但**传染** | — | 工具用没问题，别把 GPL 代码嵌进闭源产品 |
| PolyForm Noncommercial | ❌ 商用需授权 | — | video-talkcraft 属此类：只学方法，不复制 |
| 非开源免费（GSAP、Remotion 商用条款、Pixabay License…） | 看各自条款 | 看条款 | 别写"开源"；Remotion 公司用要买 license |

**登记模板（写进工程 `compliance.md`）**：
`素材名 | 来源 URL | 作者 | 许可 | 用在哪段 | 是否署名 | 下载日期`

---

## 8. 接入流程（什么时候用哪类）

| 节点 | 用什么 | 动作 |
|---|---|---|
| N1 立项 | 无 | — |
| N3 风格 | 字体（§4）、配色参考（awesome-ai-motion / video-shotcraft 画廊） | 定 theme token；字体文件入 `video/assets/fonts/` 并写许可 |
| N4 分镜 | 图标（§3）、素材（§6）、动效参考（14 §3 卡片/镜头类型） | 每个镜头标"文 / 图标 / 自绘 SVG / 实拍"；外链素材写 URL 到 `style/elements/` 清单 |
| N5 渲染 | 引擎（§1）、音效（§5） | `fetch_assets.py` 下图标；音效只补关键点；程序化合成兜底 |
| N6 终检 | — | `compliance.md` 全量登记；CC-BY 署名进片尾/描述；`check_project.py --final` |

**三条硬规矩**
1. **能自绘就不外链**：知识片 80% 画面应是 SVG/HTML/CSS 自绘（可调 token、可动、无版权），外链素材只做"证据/底床/音效"。
2. **一进工程就登记**：没有登记的外链素材 = 不能进片。
3. **不搬别人的画面与声音**：标杆片只拆结构/节奏/配色，不截帧、不扒音（见 12-benchmark 声明）。

---

## 9. 本地素材包（`assets/pack/`，随 skill 分发，v0.6.6 起）

> 复盘点：静默片被批「素材很差、像 PPT」——不是不会画，是**手边没有底子**：只有一张生成底图 + Noto Bold + 纯色背景。
> 把最常用的开放素材直接打包进仓库（17.6MB / 149 文件 / 全 CC0·OFL·ISC），打开工程即可引用，不再临时上网碰运气。

| 目录 | 有什么 | 怎么用 |
|---|---|---|
| `assets/pack/fonts/` | 得意黑；思源宋体 Bold / 黑体 Bold 子集（6942 字）；霞鹜文楷子集；Bebas Neue；DM Serif Display；Playfair Display；Space Grotesk；Inter；JetBrains Mono | `@font-face` 直接引；**标题宋/得意黑 + 正文黑体 + 数字 Bebas + 手写文楷** 的四分工 |
| `assets/pack/textures/` | 纸 3 张、纸板、暗混凝土；灰尘/划痕叠加层 2 张 | 纸底 `multiply .25–.4`；灰尘/划痕 `screen .10–.22`；全屏叠在照片/纯色上做质感 |
| `assets/pack/icons/` | Lucide 100 个（时钟/卡牌/医院/概率/箭头…） | 24×24 线性，`currentColor` 改色；内联 SVG 可直接做描边动画 |
| `assets/pack/sfx/` | Kenney Interface 22 个 ogg + CardSounds 10 个 wav | 起/落/滴答/故障/发牌/洗牌；**先选语义再选音色**，一镜一个声音事件 |
| `assets/pack/MANIFEST.json` | 149 文件的 sha256 / bytes / license / source | 需要核对或回源下载时读它 |
| `assets/pack/CREDITS.md` | 逐项署名与处理说明 | 交付时随片附录 |

**四条使用规矩**

1. **贴图是"叠层"不是"背景"**：任何一张纸/混凝土都不该单独当底图——先有生成图或纯色渐变，再叠纸/颗粒/光斑，最后压 vignette。全屏贴图透明度 ≤0.45，否则画面会脏。
2. **中文字体四分工**：标题（得意黑/思源宋）≠ 正文（黑体）≠ 数字（Bebas）≠ 批注（文楷）。同一屏最多两种中文字体，靠字号/字重/颜色做层级。
3. **子集字掉字要检查**：招牌字、生僻字、日文假名可能不在 6942 字子集内，渲染前先 `document.fonts.check` 或肉眼抽帧核对；需要时用 `fonttools pyftsubset` 重做子集。
4. **合规**：包内全为 CC0/OFL/ISC；不要往包里塞商业唱片、Pexels/Unsplash 照片、非 CC0 音效（它们的许可不允许「再分发素材库」）。
5. **场景照片不进 pack，进工程；而且实拍优先**：pack 只放通用底料（纸/颗粒/图标/字/音效）；具体场景（医院走廊、床、手机、白大褂）**能用实拍就用实拍**——用 `scripts/photo_search.py` 搜 Wikimedia Commons 的 CC0/PD/CC BY 实拍，下载即写 `CREDITS-photos.md`；只有实拍不可得（虚构卡面/虚构 UI）才生成（见 [17 §2.5](17-visual-assets.md)、[22 §5.0](22-visual-quality.md)）。
