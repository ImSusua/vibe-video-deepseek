---
name: vibe-video-deepseek
description: "用代码动画制作「vibe 知识视频」（AI 科普动效视频）的制片技能：以文章《我是如何借助 AI 制作一支长视频的》的六审阅节点为骨架，整合开源 skill 生态（Remotion skills、HyperFrames、Manim skill、anatomy、vibe-video、video-talkcraft/shotcraft 方法、chao-remotion 等），并深度适配 DeepSeek 模型（flash/pro 双模型路由、前缀缓存、思考强度、JSON 输出、视觉审帧、内置 TTS/ASR）。含电影感镜头工艺（反 PPT 相机/转场/版式轮换）与开源素材库/许可清单。Use when 用户想做 AI 知识视频、科普动画、动效解说视频、长视频、vibe 视频，或要做参考片拆解、风格冻结、关键静帧、分镜、配音、抽帧 QA、分段重渲、字幕与发布检查、找开源图标/字体/音效/模板、改善画面像 PPT、配乐平/像 4 小节循环（做章节叙事编曲与混音）、出片前查排版越界（字幕带/碰撞/小字号/交叉叠字）、画面只是「配图」讲不明白（六种画法/找形象/三问）、交付前量反 PPT 门禁（快动帧/空画面/蓝紫底）、分镜字数硬校验（60 字/8 字/14 字/总字数预算）、量旁白在说时画面有没有在动（静止句占比）——即使没有点名本 skill。不用于：真人拍摄剪辑；纯文生视频/图生视频模型出片；只写文章不出视频；与视频无关的通用网页开发。"
license: MIT
compatibility: "需要 Python 3.9+ 与 ffmpeg/ffprobe；渲染需要 Node.js 22+ 与 Remotion（或 Manim / HyperFrames 等引擎，按系列选定）。默认以 DeepSeek API 为模型后端：Claude Code / Codex / OpenCode 等宿主可通过 Anthropic 兼容端点接入（见 assets/deepseek/claude-code-env.sh），也可用 scripts/ds.py 直接调用。"
metadata:
  version: "0.6.12"
  author: "vibe-video-deepseek"
  model: "DeepSeek-V4.1-Flash / DeepSeek-V4-Pro"
allowed-tools: Read Write Edit Glob Grep Bash
---

# vibe-video-deepseek：vibe 知识视频制片技能（路由壳）

本文件是**路由层**：阶段规格在 `references/NN-*.md`，可执行脚本在 `scripts/`，模板在 `assets/`。
原则只有三条：**单一事实源（SSOT）**、**六个审阅节点**、**改哪里只重渲哪里**。

路径变量（唯一定义处 [references/PIPELINE.md](references/PIPELINE.md)）：
`$T` = 本 skill 根目录（本文件所在目录）；`$W` = 工作区（含 `series.json`）；`$P` = 分集工程 `$W/episodes/<slug>`；
`$DS` = `python3 $T/scripts`。

## 先判任务类型

| 任务 | 走法 | 先读 |
|---|---|---|
| 无旁白静默短片 / 要配乐 | 快车道：复制 `assets/silent-film/template.html` → 按 10 条规矩写 SCENES → **配乐默认用参考曲《We Never (Remix)》，从 0s 整段截到片长、只做尾部 0.95s 淡出（内部一刀不剪、不拼小节、不均衡）**，画面 `TIME_SCALE` 对齐 112.907 BPM 网格（原曲第 8 小节 drop 天然落 17.01s＝锚词）；只有明确要规避版权才用 `music_synth.py` 自己编 → 渲前 `preview_film.py --shots --audit` → `html_film.py` 逐帧渲 + −14 LUFS 归一 → 渲完必跑 `qc_film.py` 抽帧目检 | [assets/silent-film/README.md](assets/silent-film/README.md)、[16](references/16-beat-sync.md) §16.8、[21](references/21-motion-refs.md)、[22 §8](references/22-visual-quality.md) |
| 60 秒内短片 / 一句话试水 | **快车道**：不建工程，直接按「参考 → 提示词 → 出片 → 自审」做（模板见 [examples/short-video-prompt.md](examples/short-video-prompt.md)） | [references/00-overview.md](references/00-overview.md) §快车道 |
| 3 分钟以上长片 / 要可维护 | 完整流水线，六节点逐个过门（见下） | [00](references/00-overview.md) |
| 拿到参考片要拆解 | `ref_extract.py` 抽帧 + 帧差找峰值 → 按 [03](references/03-style.md) 写拆片报告 | [03](references/03-style.md) |
| 已有工程改稿 | 只改 `script/narration.md` → `build` → `check` → 重配音受影响句 → `timeline` → 局部重渲 | [02](references/02-script.md) §改稿 |
| 只改画面 | 改对应 `seg-NN` 场景 → 只渲该段 → 合章 → 抽帧 QA | [06](references/06-motion.md) §分段增量 |
| 审片 / 处理批注 | 批注进 `review/board.jsonl`，逐条闭环，再按上两行执行 | [07](references/07-finish.md) §看板 |
| 配音与字幕 | 句级 TTS（`ds.py tts-batch`，无 key 时用 `tts_edge.py`）→ 时长 manifest → 字级对齐 → srt/vtt → ASS | [04](references/04-voice.md) |
| 风格 / 元素还没定 | 走「试镜」三轮：画法 → 工具 → 质感；冻结 `style-spec.md` 与 `elements.yaml` | [03](references/03-style.md) |
| 选引擎 / 选开源 skill | 查对照表，系列内一次选定、不中途换 | [10](references/10-resources.md) |
| 合规预检 / 发布前 | 逐项过清单：字体、地图、声音、曲库、代码许可、素材 | [08](references/08-compliance.md) |
| 模型/成本/缓存调参 | 查 DeepSeek 适配手册（路由、前缀缓存、思考强度、JSON、视觉、TTS） | [09](references/09-deepseek.md) |
| 环境排障 | `python3 $T/scripts/check_project.py --doctor` | [PIPELINE.md](references/PIPELINE.md) §排障 |
| 踩坑 / 成片复检 | 先查实战踩坑手册（字幕安全区、空窗、残影、freeze、响度、libx264） | [11-pitfalls.md](references/11-pitfalls.md) |
| 对标头部视频 / 定节奏与响度基准 | `bench_scan.py` 扫参考片与成片 → 按基准表核开场三拍、段长、字幕、响度 | [12-benchmark.md](references/12-benchmark.md) |
| 成片"像 PPT" / 不够电影感 | 四病根自检 → 加相机层 + 段间转场 + 版式轮换 + 质感层（grain/grid/glass） | [14-camera-craft.md](references/14-camera-craft.md) |
| 文案"画不出来" / 画面只是配图、讲不明白 | 六种画法选一 → 找形象六问 → 每镜三问（是什么/在干什么/明白了什么）→ 约 1/5 句不画 | [15-explanation-design.md](references/15-explanation-design.md) |
| 配乐要卡点 / 用外部 BGM（Vibe 类） | `beat_grid.py` 测 BPM 与小节 → `bgm_bed.py` 按小节线铺床 → `build_timeline --timeline` 量化（切点吸小节、字幕吸 1/8）；N5 查 `out/beat-sync.json` | [16](references/16-beat-sync.md)、[07 §2.0](references/07-finish.md) |
| 写场景时的预防 | 写完 `seg-*.js` 先 `scene_lint.py`（2 秒）→ `layout_audit --sweep 0.5` → 再渲染；规则入 N4/N5 门禁 | [06 §3.4](references/06-motion.md)、[11 §2.16](references/11-pitfalls.md) |
| 分镜写不下 / 字来不及读 / 旁白在说画面停着 | `storyboard_lint.py`（60 字/8 字/14 字/总字数预算/首句 2 秒钩子）→ 写完场景按「文字停留公式 + 每句一个动作」→ `motion_sync.py` 量静止句（≥1/3 退回） | [18](references/18-lovideo-absorption.md)、[19](references/19-npm-skill-absorption.md)、[06 §3.5–3.6](references/06-motion.md)、[11 §2.18–2.19](references/11-pitfalls.md) |
| 交付前量「像不像 PPT」/ 空画面 / 蓝紫底 | `film_gate.py`（只读 mp4，三条门禁 + 报告）；知识片用 `--profile explainer` | [15 §7](references/15-explanation-design.md)、[11 §2.13](references/11-pitfalls.md) |
| 静默片配乐不对味 / 自己编的曲不像「那种片」 | **默认就是《We Never (Remix)》，而且默认原样用**：`ffmpeg -i bgm-source.mp3 -t 片长 -af "afade=t=out:st=片长-0.95:d=0.95"`（从 **0s** 起整段，内部不剪；drop 天然落 17.01s），画面 `const TS=bar_ms/设计小节长; __setT(ms)=>apply(ms/1000/TS)`；±2% 内可 atempo，超 5% 别拉伸改缩放画面 | [16](references/16-beat-sync.md) §16.8 |
| 配乐听着被剪过 / 不自然（接缝、掉拍、重复一段） | 根因是用了 `bgm_cut.py --map` 拼小节（v7 的 `7:6` 重复 + `21-22:72-73` 跳尾）→ **删掉映射，改回整段原曲从 0s 起**（`ffmpeg -i src -t 片长 -af afade out`）；验收：成片音轨与原曲前 N 秒相关度 `r ≥ 0.999`、残差 < −45 dB；能量再有起伏也别拉平（v8 口径） | [16](references/16-beat-sync.md) §16.8 |
| 配乐忽高忽低 / 像切歌 / 把画面盖住 | 六成是剪接过（`--map` 跨段/重复/跳接）；**先改整段原曲**。整段原曲自身的引子→drop（差 5.7 dB）属正常动态、不要拉平；只有确认压画面时才 `bgm_polish.py` ≤3 dB 轻压 | [16](references/16-beat-sync.md) §16.8、[22 §6](references/22-visual-quality.md) |
| 别像 PPT：静默短片每屏只换字、没有物件/镜头/转场 | 先过 9 条体检（≤2.4s/镜 · 构图轮换 · 每 3 屏 1 件道具 · 3 种入场 · 镜头缩放 · ≥3 种转场 · 字体分工 · 数字滚动 · 背景呼吸）→ 再套静默镜头模板 | [21](references/21-motion-refs.md) |
| 选题太大众 / 没有记忆点 / 想改静默叙事 | 用「身份·处境·黑话」三判据选垂直人群 → 定 2–4 字锚词 → 一条视觉母题 ≥3 次 → 四幕+回扣 → 结尾抛可回答的问题 | [20](references/20-anchor-rhythm-bands.md) |
| 要底图 / 不要全靠生成 | **实拍优先：能用实拍就用实拍**——`python3 $T/scripts/photo_search.py "<英文词>" -n 12 [--download 3 --out assets/real]`（Commons 免 key，只留 CC0/PD/CC BY）→ 裁切调色直接用；只有实拍不可得（虚构卡面/虚构 UI）才生成并写明理由；登记 `CREDITS-photos.md` | [17 §2.5](references/17-visual-assets.md)、[22 §5.0](references/22-visual-quality.md) |
| 画面素材差 / 只有黑底大字 / 没有纹理与好字 | 先取 `assets/pack/`（17.6MB：得意黑+思源宋黑+文楷子集、纸/纸板/混凝土/灰尘划痕、Lucide 100 图标、32 个 CC0 音效）→ 照片做底 + 纸/颗粒叠层 + 四种字体分工 + 编辑排版九版式；渲前过 10 条自检 | [22](references/22-visual-quality.md)、[13 §9](references/13-open-assets.md)、`assets/pack/README.md` |
| 要重做静默短片视觉（v4 纸感/胶片/编辑排版） | 抄 `examples/silent-film/v4/`（core.css + core.js + 两条 23/16 镜 HTML，直接按 112.907 BPM 小节网格写 `T(n)=n×BAR`） | [22](references/22-visual-quality.md) §5 |
| 改完版式/底图要开渲前先看 | `python3 $T/scripts/preview_film.py film.html --shots --audit`（每镜 72% 一帧；`--audit` 逐镜起点查 .mr 是否提前露字；`--lead 0.5,0.85` 一镜两张；`--times` 指定时刻）→ 看 sheet 再决定渲不渲 | [22 §8](references/22-visual-quality.md) |
| 渲染完 / 要交片前 | **必跑** `python3 $T/scripts/qc_film.py --video out/x.mp4 --bar 2.12564 --count 23`（或 `--times/--fps/--shots`）→ 打开 `sheet_*.jpg` 逐格看、看 `report.md` 的 GRAY?/DARK? → 签核；没跑 = 未完成 | [22 §8](references/22-visual-quality.md) |
| 找素材：图标/字体/音效/配乐/实拍/3D | 先查开源清单与许可红线 → `fetch_assets.py icon/search` 取图标并写 CREDITS | [13-open-assets.md](references/13-open-assets.md) |

## 六个审阅节点（硬门，不过不进下一步）

| 节点 | 通过条件（门） | 记录 |
|---|---|---|
| **N1 立项** | `brief.md` 五节齐：讲什么 / 给谁看 / 一句话主张 / 钩子与结构 / 时长预算 | `approve N1` |
| **N2 剧本冻结** | `narration.md` 逐句可回溯、事实校验零 FAIL、锁定段已标 `[locked]` | `approve N2` |
| **N3 风格冻结** | 试镜片段（开头 1 分钟）通过；`style-spec.md` + `elements.yaml` + 配乐方向已定；合规预检无 RED | `approve N3` |
| **N4 关键静帧** | 每句一帧、分镜覆盖 100%、意思先对再看好看；静帧批注全部 closed | `approve N4` |
| **N5 动画初版** | `scene_lint` 0 FAIL + `layout-audit-sweep.json` 0 条；`motion_sync.py` 无退回段（静止句占比 <1/3）；开了 `beat_bpm` 则 `beat-sync.json.ok` + `beatgrid.json` + `bgm.wav` 三件套齐且 `beatgrid.source_sha256` 与当前 BGM 一致；按章渲染完成；`qa_frames.py` 零 FAIL；每章批注 closed（每章 ≤3 轮） | `approve N5` |
| **N6 成片放行** | 全片审阅版（旁白+音效+配乐）通看一遍；`check_project.py --project $P --final` 全 PASS | `approve N6` |

「点头」必须由**用户**做出；agent 不得自行 approve，也不得在用户没点头时推进到配音/终渲（草稿试跑除外，记 `--draft`）。

## 铁律（不变量）

1. **文本 SSOT**：`script/narration.md` 是全片唯一事实源；分镜、配音、时间轴、字幕都是从它派生的产物。改稿从 narration 开始，绝不反向手改 timeline/字幕。
2. **句 id 永不复用**：`c01-s001` 形如 `章-句`；删句留空号，不重排；`[locked]` 段冻结（事实、措辞都锁）——改稿只动未锁定句。
3. **一句话一个锚**：每句口播在分镜里至少有一个 `anchor`（元素 id + 动作），无锚句 = 画面空转，`check_project.py` 直接 FAIL。
4. **段是渲染最小单位**：两个关键静帧之间为一段（`seg-NN`）；改一张静帧只重渲它相邻两段。时间轴、分镜、场景文件名必须共用同一套 `seg` 编号。
5. **风格先于量产**：`style-spec.md` 冻结前不写任何成片场景；冻结后不得私自引入新色板/新字体/新构图。
6. **合规红线**：字体只用可商用开源字体；地图一律用审图号标准地图；他人声音须书面授权；曲库逐首核许可；生成式画面（生图/文生视频）必须标注且不得冒充实拍。
7. **人做决策，agent 做执行**：选题、风格取舍、静帧「意思对不对」、成片放行四类判断归用户；不替用户拍板。
8. **渲前预览、渲后必抽帧**：改完版式/底图/调色先用 `preview_film.py --shots` 抽静帧看（秒级，不渲染整片）；**每次成品渲染完必须 `qc_film.py` 按镜头抽帧、出 3 列 × 640px 联系表并逐镜目检**（连同自动统计的 GRAY?/DARK? 帧放大看），在 `report.md` 签核后才可交付——没抽帧验收 = 未完成。缩略表小于 4×480 不算看过。

## 目录结构（单集）

```text
$W/
├── series.json                    # 系列级：引擎、色板、字体、语言、默认音色
└── episodes/<slug>/
    ├── project.toml               # 本集配置（slug/title/lang/engine/预算）
    ├── brief.md                   # N1 立项
    ├── research/                  # 调研取证与来源清单
    ├── script/
    │   ├── narration.md           # 逐字稿 SSOT（句 id + [locked]）
    │   └── narration.json         # build 派生
    ├── style/
    │   ├── reference-report.md    # 拆片报告（可选）
    │   ├── style-spec.md          # 风格规范（冻结）
    │   ├── elements.yaml          # 元素表（冻结）
    │   └── pilot/                 # 试镜片段
    ├── storyboard/
    │   ├── storyboard.yaml        # 逐句分镜（shots）+ 分段（segments）
    │   └── renders/               # 关键静帧 c01-s001.png
    ├── audio/
    │   ├── manifest.json          # 句级时长与路径
    │   └── clips/                 # 每句一个 wav
    ├── timeline.json              # 由 build_timeline.py 生成
    ├── video/                     # 渲染工程（Remotion 等）
    ├── review/
    │   ├── board.jsonl            # 问题看板（一问题一行）
    │   └── approvals.json         # 六节点点头记录
    └── out/                       # draft / chapter / final / 字幕
```

## 工作流（长片，按顺序执行）

```bash
export T=/path/to/vibe-video-deepseek          # 本 skill 根
export W=/path/to/workspace                    # 工作区
export S=episode-slug                          # 分集 slug
export P=$W/episodes/$S

# 0) 初始化（仅首次）
python3 $T/scripts/init_project.py --workspace $W --slug $S --title "本集标题" --lang zh

# 1) N1 立项：写 brief.md，用户点头
python3 $T/scripts/check_project.py --project $P --node N1 --approve --by "用户原话"

# 2) N2 剧本：写 research/ → narration.md → build → check → 用户点头
python3 $T/scripts/build_timeline.py --project $P --script      # narration.md → narration.json
python3 $T/scripts/check_project.py --project $P --node N2

# 3) N3 风格：拆参考片 → 试镜 → style-spec.md + elements.yaml → 用户点头
python3 $T/scripts/ref_extract.py --video ref.mp4 --out style/ref-frames --sheet 12

# 4) N4 关键静帧：storyboard.yaml + 静帧 → 用户逐句审 → 点头
python3 $T/scripts/check_project.py --project $P --node N4

# 5) 配音：句级合成 → manifest → 对齐（字级可选）→ 时间轴/分段/字幕
python3 $T/scripts/ds.py tts --text-file audio/clips/c01-s001.txt --out audio/clips/c01-s001.wav
# 5b) 外部配乐 + 卡点：测网格 → 铺床 → 量化时间轴（project.toml 开 quantize / beat_bpm；见 16）
python3 $T/scripts/beat_grid.py --audio $P/audio/bgm-source.mp3 --out $P/audio/beatgrid.json --print
python3 $T/scripts/bgm_bed.py --source $P/audio/bgm-source.mp3 --grid $P/audio/beatgrid.json --out $P/audio/bgm.wav \
        --total-ms <total_ms> --start-bar 1 --loop-start-bar 43 --loop-end-bar 66
python3 $T/scripts/build_timeline.py --project $P --timeline --captions   # 自动量化 → out/beat-sync.json

# 6) N5 动画：按 segments 写场景 → 静态 lint（2s）→ 密集体检 → 才渲染 → 抽帧 QA → 用户按章审
# 6a) 配图（可选，见 17）：只给「写实场景/情绪锚点」出 4–7 张全屏底图（统一风格后缀、无文字无脸、下四分之一留空），
#     放进 video/assets/gen/，场景里做「底图 + 压暗层 + 缓推 + 代码叠字」，不拿图替代讲解。
python3 $T/scripts/storyboard_lint.py --project $P --json out/storyboard-lint.json  # 分镜闸：一句≤60字/≥8汉字、一镜≤6句、屏幕字≤14字、总字数预算
python3 $T/scripts/scene_lint.py --project $P --json out/scene-lint.json       # 渲染前：id 撞台/缺 abs/小字号/交叉淡变…（秒级，先过这关）
python3 $T/scripts/layout_audit.py --project $P --sweep 0.5 --json out/layout-audit-sweep.json  # 渲染前几何关：0 条才开渲
python3 $T/scripts/qa_frames.py --video out/chapter-01.mp4 --out out/qa-01.json
python3 $T/scripts/motion_sync.py --project $P --json out/motion-sync.json     # 画面-旁白同步率：静止句 ≥1/3 的段退回补动作
python3 $T/scripts/layout_audit.py --project $P --json out/layout-audit.json   # 排版体检（字幕带/碰撞/小字号）
python3 $T/scripts/check_project.py --project $P --node N5

# 7) N6 成片：全片拼接混音 → 审阅版 → 用户点头 → 终渲 → 发布前检查
python3 $T/scripts/film_gate.py out/final.mp4 --profile explainer --json out/film-gate.json   # 反 PPT 门禁
python3 $T/scripts/check_project.py --project $P --final
```

每步报错就修，修完**重跑同一条命令**直到 PASS；不要跳过门继续往下做。

## DeepSeek 适配速查（详见 [09](references/09-deepseek.md)）

| 场景 | 模型 / 设置 | 要点 |
|---|---|---|
| 默认主力（写稿、分镜、场景代码、拆片、审美） | `deepseek-flash`，思考 `high` | 1M 上下文、384K 输出、支持图像理解与 Tool Calls |
| 架构级难题（风格规范、最难镜头） | `deepseek-v4-pro`，思考 `high` | 只用于关键少数，成本约 flash 的 3–4.5 倍 |
| 批量格式活（拆句、清字幕、转 yaml、压缩摘要） | `deepseek-flash`，`thinking:disabled` 或 effort `low` | 关思考后可用 `temperature`；快且省 |
| 审帧 / 看静帧 / 拆参考片 | `deepseek-flash` + 图片块 | 抽帧压到长边 ≤1024px、单次 ≤8 张；pro 不支持图 |
| 结构化产物（storyboard/elements/审片 JSON） | `response_format={"type":"json_object"}` | 提示词里必须出现 "json" 和格式示例；给足 max_tokens |
| 长上下文省钱 | 前缀缓存 | 稳定内容（规范/元素表/参考摘要）放最前，变动内容放最后；多轮只追加不改写前缀 |
| 配音 / 字幕 | DeepSeek TTS（stella/tide）或 edge-tts | 句级切分合成，天然得到句级时间；无字级时间戳，字级用 ASR 或比例估算 |
| 宿主接入 | Anthropic 兼容端点 | `ANTHROPIC_BASE_URL=https://api.deepseek.com/anthropic`，`ANTHROPIC_MODEL=deepseek-flash[1m]` |

## 阶段规格索引

| 文件 | 内容 |
|---|---|
| [00-overview.md](references/00-overview.md) | 两种通道（快车道/长片）、六节点、角色分工、交付物 |
| [01-intake.md](references/01-intake.md) | 立项：选题来源、一句话主张、钩子、时长预算、brief 模板 |
| [02-script.md](references/02-script.md) | 剧本冻结：调研、逐字稿格式、事实/易懂双检、锁定与改稿传播 |
| [03-style.md](references/03-style.md) | 风格冻结：拆参考片（抽帧法）、试镜三轮、元素表、配乐方向 |
| [04-voice.md](references/04-voice.md) | 配音：音色、句级合成、时间戳、两档配音、字幕对齐 |
| [05-storyboard.md](references/05-storyboard.md) | 关键静帧：逐句分镜、静帧生成、审帧规则、批注格式 |
| [06-motion.md](references/06-motion.md) | 动画初版：分段渲染架构、场景编写规范、抽帧 QA、并行 |
| [07-finish.md](references/07-finish.md) | 拼装、混音、成片放行、看板、发布与归档 |
| [08-compliance.md](references/08-compliance.md) | 合规清单（字体/地图/声音/曲库/素材/代码许可） |
| [09-deepseek.md](references/09-deepseek.md) | DeepSeek 深度适配：路由、缓存、提示词、视觉、TTS/ASR、成本 |
| [10-resources.md](references/10-resources.md) | 开源 skill 与工具选型、安装、相邻关系 |
| [11-pitfalls.md](references/11-pitfalls.md) | 实战踩坑手册：环境、字幕安全区、空窗/残影/灰块/标注线错位、防冻结、响度、复检 |
| [12-benchmark.md](references/12-benchmark.md) | 对标基准：6 条头部知识视频实测（切点/镜头/响度/停顿/开场/字幕）+ 可执行规则 + 自查表 |
| [13-open-assets.md](references/13-open-assets.md) | 开源素材库与工具全景：引擎/组件库/同类视频 skill、图标/字体/音效/实拍/3D、许可红线、接入流程 |
| [14-camera-craft.md](references/14-camera-craft.md) | 镜头与动效工艺：反 PPT 四病根、七层模型、相机/让位/转场/排版预算/版式轮换、舞台落地与验收 |
| [15-explanation-design.md](references/15-explanation-design.md) | 讲解设计：配图 vs 讲解、六种画法、什么时候不画、找形象六问、每镜三问、分镜表画法列、口播片适配、看图改图表 |
| [16-beat-sync.md](references/16-beat-sync.md) | 卡点链路：测 BPM/小节线、铺 BGM 床、时间轴量化、现场小测与片尾 CTA、字幕关键词上色 |
| [17-visual-assets.md](references/17-visual-assets.md) | 配图与真实素材：何时用图（只补写实场景）、图源授权分层、生图提示词规范（风格后缀六件事）、全屏底图 + 压暗层 + 推近的落法、配图清单与验收 |
| [18-lovideo-absorption.md](references/18-lovideo-absorption.md) | 插件吸收（dsh-lovideo）：分镜硬校验、文字停留公式、画面跟着旁白动、联系表 10 条缺陷、铺满围栏、多画幅、风格包协议、参考片蒸馏、改片指令表 |
| [19-npm-skill-absorption.md](references/19-npm-skill-absorption.md) | GitHub/npm 检索结论（vibe-video-generator V7.5 查无同名）+ npm `vibe-knowledge-video` 吸收：音频指纹连锁失效、全局最优拍点吸附、首句 2 秒钩子、主动作单调、120 BPM 自测基准 |
| [20-anchor-rhythm-bands.md](references/20-anchor-rhythm-bands.md) | 节奏带（冥想/信息/蒙太奇，字秒与刀分）、四幕+回扣、锚词法（2–4 字 + 四个量化动作）、六叙事原型、垂直选题三判据、模型味四来源、静默知识电影口径、观众视角 12 项自评 |
| [21-motion-refs.md](references/21-motion-refs.md) | 静默短片「PPT 体检」9 条、opus-motion-library / snapcn / Remotion 可借动效清单、静默镜头模板、差一点 v2 / 值班 v2 执行记账（v3 换回参考曲 + TIME_SCALE） |
| [22-visual-quality.md](references/22-visual-quality.md) | 画面品质：remotion-cinema-kit / video-shotcraft 硬规范、八层叠层配方、字体分工与层级、九种编辑版式、实拍底图夜化（保黑位）、v4→v6 执行记账、抽帧排错 11 坑、渲前 10 条自检、**§8 渲前预览 + 渲后必抽帧验收流程** |
| [PIPELINE.md](references/PIPELINE.md) | 文件契约、命令参考、排障 |

## 脚本索引

| 脚本 | 作用 |
|---|---|
| `scripts/init_project.py` | 建工作区与分集骨架、写 project.toml |
| `scripts/build_timeline.py` | narration.md → narration.json；按音频 manifest 生成 timeline.json、分段、srt/vtt；`--quantize`（读 project.toml 的 `beat_bpm`）把切点吸到小节线、句首吸到 1/8 音符，产出 `out/beat-sync.json` |
| `scripts/beat_grid.py` | **卡点前置**：测 BGM 的 BPM / 拍点 / 小节线 / 逐小节能量（`--print` 看 drop），写 `audio/beatgrid.json` |
| `scripts/bgm_bed.py` | 把外部曲目按小节线铺成成片长度的 BGM 床（`--start-bar` 对齐 t=0，`--loop-start/end-bar` 小节对齐循环 + 1 小节等功率交叠） |
| `scripts/check_project.py` | 节点门校验、approve 记录、`--doctor` 排障、`--final` 发布检查 |
| `scripts/ref_extract.py` | 参考片抽帧、帧差峰值、联系表（contact sheet）、拆片素材包 |
| `scripts/qa_frames.py` | 草渲体检：黑帧、冻结帧、时长、抽帧图 |
| `scripts/storyboard_lint.py` | **分镜闸（出静帧前）**：一句口播 ≤60 字符且 ≥8 汉字、一镜 ≤6 句、屏幕文字 ≤14 字、口播总字数 ≤ 目标片长×3.5×1.15、`style-spec.md` 要有 ≥60 字「画面设定」；FAIL 先改分镜 |
| `scripts/motion_sync.py` | **画面-旁白同步率**（lovideo 口径）：5fps/长边160/像素差>8/面积>0.05% 算动；句内动步<25% 判静止句，静止句 ≥ 本段旁白 1/3 退回；逐段读 `out/seg-*.mp4` 或 `--video final.mp4` |
| `scripts/scene_lint.py` | **渲染前预防**：场景静态 lint（秒级）——id 撞舞台保留 id / 重复 id、缺 `position:absolute`、`data-in`+inline transform、字号<28、同变量交叉淡变、`stage.js` 章节条兜底；`--json` 落盘、N4/N5 门禁内置 |
| `scripts/layout_audit.py` | 排版体检（成片坐标）：逐段逐句采点测文字墨迹盒，报字幕带侵入 / 文字互叠 / 小字号 / 贴边 / 主体块越界；`--sweep 0.5` 密集扫抓交叉叠字 |
| `scripts/film_gate.py` | 反 PPT 门禁（只读 mp4，numpy+ffmpeg）：快动帧占比 / 中段空画面 / 蓝紫底占比三条门禁 + 静止、慢漂、最差 30s 窗口、切点/事件密度；`--profile explainer` 为知识片档 |
| `scripts/ds.py` | DeepSeek 客户端：chat/vision/JSON、TTS、ASR、缓存命中与成本统计 |
| `scripts/tts_edge.py` | edge-tts 句级配音（无 DEEPSEEK_API_KEY 时的备选；带 WordBoundary 字级时间，text_hash 幂等） |
| `scripts/make_ass.py` | timeline.json → out/captions.ass（烧录用，1080p 安全边距，按分辨率缩放） |
| `scripts/bgm_cut.py` | **外部 BGM 剪辑（默认别用；首选用 ffmpeg 整段 `-t 片长` + 尾淡出）**：`--map "成片小节:原曲小节"` 只允许**一段连续**（`0-22:0-22` 与整段等价）；**禁止重复小节 / 跳接尾音 / 跨段硬拼**（v7 被用户打回「切剪过、不自然」）；`--sfx/--sfx-scale/--sfx-gain` 叠音效；印逐小节能量核对 drop |
| `scripts/bgm_polish.py` | **BGM 慢包络均衡（按需，默认不用）**：整段原曲不需要；只有确认原曲动态压画面才用 `--in x.wav --out y.wav --arc "17.01=1.2" --warn 2.5`（0.35s RMS 包络 AGC、±6 dB、0.3s 平滑，只压慢包络保留鼓点）；**不要**为「std ≤0.5」去拉平原曲 |
| `scripts/html_film.py` | **静默片渲染器**：单 HTML（`window.__setT(ms)`/`__ready`）→ Playwright 逐帧 JPEG → ffmpeg 合成；`--audio` 自动 loudnorm −14 LUFS + 立体声；`--crf/--fps/--keep-frames` |
| `scripts/music_synth.py` | **原创四段编曲**（build/drop/break/drop2/outro，假 sidechain、riser、impact、多抽头混响）；`--section a,b,kind` 按小节、`--sfx` 打点（whoosh/tick/card/thud/ding/impact） |
| `scripts/build_final.py` | 分段直拼 + 旁白/配乐/音效混音（-14 LUFS / 限幅）+ 烧字幕 + 成片编码 |
| `scripts/synth_audio.py` | 自制配乐/音效合成模板（零外部素材，numpy/scipy）：按章编曲六型（night/lab/groove/build/drive/resolve）+ 旋律动机表 + 混响/延迟/侧链泵感/riser+impact，自归一 -19 LUFS |
| `scripts/bench_scan.py` | 对标基准扫描：切点/镜头分位、响度（LUFS/TP/LRA）、停顿占比、前 12s hook 与全片联系表 |
| `scripts/fetch_assets.py` | 开源素材助手：`list` 清单 / `search` 搜 Iconify 图标 / `icon` 下 SVG 并写 CREDITS.md（含许可） |
| `scripts/preview_film.py` | **编译期预览**：直接从 HTML 抽任意时刻静帧（`--shots` 按 `window.__SHOTS` 每镜 72%、`--lead` 多值、`--times`、`--every`；`--audit` 逐镜起点查 .mr 遮罩是否提前露字），拼 3 列 640px 联系表；秒级，不渲染整片 |
| `scripts/qc_film.py` | **成品后强制抽帧验收**：从 mp4 按 `--bar+--count`（一镜一小节）/`--times`/`--fps`/`--shots` 抽帧 → `frames/` 原图 + `sheet_*.jpg` 大格联系表 + `report.md`（每帧 p1/p50/p99/对比/亮度，GRAY?/DARK? 自动提示 + 人工签核表）；**渲完必跑，未跑=未完成** |
| `scripts/photo_search.py` | **找实拍（实拍优先）**：Wikimedia Commons（免 key，REST 搜索 + 分类）或 Pexels/Pixabay/Unsplash（env key）搜真实照片；默认只列 CC0/PD/CC BY，`--download` 自动写 `CREDITS-photos.md` + `photo-manifest.json` |
