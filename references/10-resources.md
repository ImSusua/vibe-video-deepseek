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
