# 06 · N5 动画初版：分段渲染与按章审片

N4 静帧审完，剩下的基本交给 agent 跑：按章写动画、分段渲染、抽帧、你看批注、它改。**核心纪律只有一条：改哪里，只重渲哪里。**

## 1. 分段渲染架构（文章是这么做，也是本技能的硬要求）

```text
keyframe kf-001 ──seg-001──▶ kf-002 ──seg-002──▶ kf-003 ──seg-003──▶ kf-004
   静帧            2–6 秒           静帧            …                  静帧
```

- 一段 = 两张相邻关键帧之间的过渡。每段是一个**独立的场景组件/独立渲染单元**（`Seg001.tsx`，输出 `out/seg-001.mp4`）。
- 段之间互不依赖；段的时长由时间轴算出（两关键帧对应的句起点之差），组件通过 `durationInFrames` prop 接收。
- 音频不进段成片：段只渲画面，旁白/配乐/音效在最后统一混。
- 全片 = 按时间轴拼接段 + 每张关键帧停留的「静帧段」（无过渡时 `segments[].scene: null`，直接 concat 静帧图 或 用 ffmpeg 把 png 转对应帧数视频）。

### 依赖映射（改了什么重渲哪些）

| 改了什么 | 重渲范围 |
|---|---|
| 一张关键帧的静帧/构图 | 它两侧的两段 |
| 一段动画 | 仅该段 |
| 一句旁白的时长/字幕时间 | 这句覆盖的段，以及后面所有段时间点后移（画面不重渲，只重拼） |
| 全局运动层/引擎设置/后期参数 | 全部段 |
| 章标题/章节分隔卡 | 仅该章的首尾段 |

因此：**改稿导致的时间变化只重拼不重渲**；只有画面内容变了才重渲段。实现上依靠 `build_timeline.py --timeline` 重新计算时间并 `--concat` 拼接；重渲段用 `--only seg-007,seg-008`。

## 2. 引擎选择与工程结构

系列内一次选定（`series.json` 的 `engine`），**不中途换**。默认 Remotion。

| 引擎 | 何时选 | 备注 |
|---|---|---|
| **Remotion** | 默认；信息图、图表、卡片、2D 动效 | React 组件；`remotion-dev/skills` 作为 agent 的规范补充；3 人以上公司需商业许可 |
| HyperFrames | 需要 HTML/CSS/GSAP 或复杂 DOM 效果 | 先写 5 帧分镜再组装；`hyperframes` 技能 |
| Manim | 数学推导、公式、几何 | `Yusuke710/manim-skill`；节奏较慢 |
| Blender（Python 脚本） | 3D 质感、真实材质、光池、等轴机械 | 文章用 Blender 做出高质量片；渲染慢，适合少量镜头 |
| Three.js / Canvas | 轻量 3D 或快速原型 | 文章实测质感上限不如 Blender，先做最难的镜头再定 |

Remotion 工程目录建议（`video/`）：

```text
video/
  package.json
  tsconfig.json
  src/
    Root.tsx                  # 注册所有段 Composition
    timing.ts                 # 从 ../timeline.json 生成/读取常量（唯一时序来源）
    theme.ts                  # 色板/字体/字号令牌（读 style-spec）
    segments/
      Seg001.tsx
      Seg002.tsx
      ...
    components/               # 元素组件（对应 elements.yaml 的 id）
      FigureBlock.tsx
      NumberRoll.tsx
      ...
    data/
      storyboard.generated.json   # 由 build_timeline.py 生成，勿手改
  scripts/
    render-seg.mjs            # npx remotion render <Comp> out/seg-NNN.mp4
    still.mjs                 # 关键帧静帧渲染
```

每段一个 `<Composition id="seg-001" durationInFrames={...} fps={30} width={1920} height={1080}>`。
`Root.tsx` 从 `data/storyboard.generated.json` 读每段时长，**不要手写硬编码帧数**。

## 3. 场景编写规范（给 agent 的硬约束）

1. **确定性**：不用 `Math.random()`、`Date.now()`；随机用 `random(seed)`（Remotion 提供）。同一帧每次渲染必须一致。
2. **纯帧驱动**：动画由 `useCurrentFrame()` 与 `useVideoConfig()` 算；不用 CSS transition/animation 定时器，不用 `requestAnimationFrame`。
3. **时序来自时间轴**：段内切分点用「句在段内的相对起止」（timeline 的 sentence 时间 − 段起点），不写死秒数。
4. **一屏一事**：一个段只做一个视觉动作（一个物体变形 / 一个数字滚动 / 一次镜头推进）。要同时发生两件事就拆成两段或让一个动作做主角。
5. **强调色唯一**：一段里 `accent` 最多出现一处（复用 `theme.ts` 的令牌，禁止裸写 hex）。
6. **字体已加载**：用 `@remotion/google-fonts` 或本地字体 `staticFile` + `delayRender`；不用系统字体等到渲染时才发现缺字。
7. **媒体先加载**：用 `staticFile()`，图片/视频加 `Img`/`OffthreadVideo`；不为网络 URL 直接渲染。
8. **类型零错误**：每次改完 `npx tsc --noEmit`；`npx eslint` 不作强制，但 error 级要修。
9. **单段代码 ≤ 300 行**；超过就抽组件到 `components/`。
10. **不引入未冻结元素**：用到的每个视觉单位必须在 `elements.yaml` 有 id；新增先改表（升版本）再写代码。

### 3.1 画面安全区与防冻结（踩坑总结，详见 [11](11-pitfalls.md)）

这些坑**在静帧上几乎看不出来**，要等成片抽帧才暴露，写场景时先按规则做：

- **字幕安全区**：1080p 字幕占 y ≈ 870–1030（且最后才烧上去）。场景内必须可读的内容下沿 **≤ 840**；底部 200px 只放装饰。
- **相机层（必做，替代「舞台呼吸」）**：每段一条极缓推/拉（push `1.00→1.04~1.05` / pull `1.045→1.00`），段间交替让切点 scale 连续；段首 0.3s 模糊沉降、段尾 0.25s 放大+模糊推穿（是运动承接不是硬切）。静物段靠相机保持"活"，**不再用 `sin` 微呼吸**（镜头会显得在抖）。落地代码见 [14 §6](14-camera-craft.md)。
- **质感层（全局一次加好，逐场景不加戏）**：多层径向渐变底 + 3 团低饱和光斑三角波漂移 + 屏幕空间静态网格（96px，不进相机层）+ 顶光锥 + 暗角 + 静态噪点（feTurbulence overlay）+ 斜向柔光带；卡片统一玻璃材质（渐变面/1px 白边/内高光/深投影）；主体用多层 box-shadow 做金属/发光；标题硬阴影+软影，强调色字加辉光。
- **无缝循环**：滚动列表（信息流/跑马灯）必须渲染**两轮**内容，位移周期 = 单轮高度（如 8 × (150+14) = 1312px）。否则每轮后段会露出空窗（手机黑屏、整块空白）。
- **大字用 SVG，不用字符**：>150px 的符号/图标用 `<rect>/<path>/<circle>` 画；`❚❚`、emoji 在大字号下会变成灰色实心块或豆腐块。
- **交叉淡出不留残影**：旧层淡出到 `opacity 0`（不留 5%），同时上移/缩小错开 ≥100px，过渡 400–600ms。
- **标注线按目标元素实测盒定位**：划掉（strike）/圈选/箭头这类叠在文字上的装饰线，必须用目标 span 的实测盒算（`offsetLeft / offsetTop / offsetWidth / offsetHeight` 相对同一 positioned 容器，SVG `viewBox` 跟着宽度自适应）；**禁止写死像素或写死 `d` 路径**。写死坐标会在字号/字数/字宽变化后划偏——红线压到字脚、漏掉一个字、连带划到问号（[11 §2.7](11-pitfalls.md)）。
- **片尾卡 ≥2s 满不透明**：标题/来源/AI 声明提前到 s2+1100ms 左右淡入（淡入 400–500ms），别让观众只看到 1 秒。
- **行内图标留间距**：电池与数字、图标与文字 `gap ≥ 24px`，别贴边。

### 3.2 节奏密度（对标头部知识视频，详见 [12](12-benchmark.md)）

- **段长 6–12s（中位 ≈10s）**，单段 >18s 拆段；章 25–50s。对标：Kurzgesagt 镜头中位 7.6s（慢切但有镜头内大动作）；口播/拼贴类 13–36 切点/分，镜头中位 1.6–3.1s（靠每镜新信息）。
- **每 10s ≥2 次可读变化**：换段 / 元素入场 / 数字跳变 / 高亮或强调切换。只有背景光斑在动、内容没变化不算。
- **快切不是目标**：没有新信息的 1.5s 快切救不了停留；没条件快切时，在段内做「大动作 / 形变」（物体变形、镜头推进、界面翻转）而不是只淡入。
- **大字卡 ≠ 字幕复读**：屏上 ≥90px 的大字只放结论词/情绪词（口播字幕讲过程），每段至多一张大字卡。
- 渲染前用 [12 §5](12-benchmark.md) 的自查表对一遍段长与变化密度；成片后 `bench_scan.py` 可把自家片与参考片放一起比。

### 3.3 电影感（反 PPT）硬规则（详见 [14](14-camera-craft.md)）

- **四病根自检**：没相机层 / 元素入场后就冻结 / 段间硬切 / 文档版式+信息堆叠。中任意一条，画面再精致也像 PPT。
- **段边界必须有转场处置**：默认 `zoom + blur` 推穿（头尾各 0.25–0.35s 同向）；全片可偶尔用黑震/过曝/甩镜，**禁止裸切**。
- **同屏主体组 ≤3**，至少留一个空象限；**一屏一个 hero**（大字号/色块只给一个主角）；画面字 ≤12 字提炼，**不与字幕整句重复**；旧主体说完 0.3–0.5s 内退场或降权。
- **版式轮换**：相邻 3 段构图/主体容器至少变 1 次，同一呈现卡不连用 3 段、全片 ≤1/3；避免"每一段都是标题在上、卡片在中、字幕在下"。
- **字幕素排**：跟读字幕整句硬现硬走，不做逐字动画；关键词弹出全片 ≤3 次。
- 评审抽帧时加看两项：**相邻段定妆帧是否同一构图**、**段首/段尾帧是否可见运动承接**。

### 3.4 写完场景先跑静态 lint（预防 > 事后修）

排版/比例类问题若靠渲染后体检，代价是「渲 40 分钟 → 报 124 条 → 逐条返工」；把能静态判定的规则前移到**代码写完 2 秒内**：

```bash
python3 $T/scripts/scene_lint.py --project $P --json $P/out/scene-lint.json   # 写完一批 seg-*.js 立刻跑
python3 $T/scripts/layout_audit.py --project $P --sweep 0.5 --json $P/out/layout-audit-sweep.json  # 渲前几何关
```

写场景时的硬约定（lint 会拦，N4/N5 门禁也会拦）：

1. **id 带前缀，绝不撞舞台保留 id**：`stage/bg/blob1-3/grid/beam/sheen/vignette/scene/grain/chrome/chrome-*` 是舞台自己的；场景用 `x-` 或业务名（`clock` `dots` `stamppill`…），同场景内不重复。撞了 `#grid{inset:0}` 会把点阵/网格铺满全屏。
2. **要绝对定位就别只靠 class**：`pill`、`card`、`stamp` 这类组件 class 是 `inline-flex` 且不带 `position`；写 `left/top` 必须同时加 `abs`（或自己 `<style>` 里给类写 `position:absolute`），否则元素全挤在左上角。
3. **`data-in` 元素不写 inline `transform`**：定位/入场/缩放分三层（11 §2.10）。
4. **字号下限 28px**：标注/胶囊/脚注一律 ≥28px，别在场景里写 24/26px。
5. **交叉淡变先 out 再 in**：同一 progress 变量不能既驱动 `旧.opacity = 1-p` 又驱动 `新.opacity = p`（11 §2.13）。
6. **大数字/大标题与上方标签留 ≥20px**：用 `margin-top` 撑开，别指望行盒不重叠（24.6%、81% 都踩过）。
7. **章节条按「上一个已开始的章」查**：`findIndex(g >= start && g < end)` 在章间停顿（`pause_chapter_ms`）会落空掉到最后一章（11 §2.14）。

### 3.5 文字要停够时间才读得完（lovideo 公式，[18](18-lovideo-absorption.md) §2）

- **停留时长** ≥ 1.5 s + 每汉字 0.22 s（其他字符 0.07 s）才能退场或镜头结束：6 字标签 ≈ 2.8 s，12 字 ≈ 4.2 s；**段尾最后 2 秒不再出新的字**。
- **字号**：解释性文字 ≥ 画面高度 3.5%（1080p 即 38px，手机可读）；28px 只留给脚注/胶囊标签。
- **分镜先过闸**：`python3 $T/scripts/storyboard_lint.py --project $P` —— 一句口播 ≤60 字符且 ≥8 汉字、一镜 ≤6 句、屏幕文字每条 ≤14 字、口播总字数 ≤ 目标片长 × 3.5 × 1.15、首句钩子 ≤10 汉字（cps=5 → 2 秒阅读预算）、`style-spec.md` 要有 ≥60 字的「画面设定」段。FAIL 先改分镜再出静帧。
- **首句 2 秒建冲突、前 5 秒兑现一个信息**（npm `vibe-knowledge-video` `story.md`）：每句只推进一件事，关键事实在 `sources` 列来源，模拟/示意要明确标出；结尾回扣开头。

### 3.6 画面跟着旁白动（静止句 = 退回，[18](18-lovideo-absorption.md) §3）

渲染后量一次「旁白在说时画面有没有在动」，不花模型调用：

```bash
python3 $T/scripts/motion_sync.py --project $P --json out/motion-sync.json   # 逐段 out/seg-*.mp4；也可 --video out/final.mp4
```

口径：5 fps、长边 160 灰度、相邻帧像素差 >8、变化面积 >0.05% 算「在动」；一句旁白期间动步 <25% 判**静止句**（句长 ≥1.5s）；静止句时长 ≥ 本段旁白 1/3 → 整段退回补动作。写场景时：每句配一个清晰动作（起在 `U.S(i)` 上）；动作之间让画面活着；**高亮切换/盖章这类一次性动作之后，要有持续低幅运动**（2–3% scale 呼吸、亮度脉冲、印章摆动）——seg-008 的「囚徒困境」与 seg-015 的四象限就是这样被抓出来的。
- **主动作单调、环境呼吸另算**（npm `vibe-knowledge-video` `camera.py check_track`）：一个语义动作（站起、盖章、数字揭晓、卡片入场）从 0 单调走到 1 后停在结果供阅读，**禁止取模重播或中途回头**；补静止句时只能加「持续低幅环境运动」（2–3% 呼吸、亮度脉冲、轻微摆动），不能拿 `sin` 循环重播主叙事动作。

Remotion 的 API 细节（`interpolate`、`spring`、`Sequence`、`Series`、音频、字幕）优先看 `remotion-dev/skills` 的 `remotion-markup` / `remotion-best-practices`，或直接读 [remotion.dev/docs](https://www.remotion.dev/docs)。本技能不复制它的 API 文档。

## 4. 渲染与拼接

```bash
# 渲染一段（段级）
cd $P/video && npx remotion render src/index.ts seg-001 ../out/seg-001.mp4 --concurrency=4
# 关键帧静帧
cd $P/video && npx remotion still src/index.ts kf-001 ../storyboard/renders/kf-001.png

# 按时间轴拼接（纯拼接不重渲；缺段会报出缺哪些）
python3 $T/scripts/build_timeline.py --project $P --concat --chapter 1

# 局部重渲提示：先看哪些段受影响
python3 $T/scripts/build_timeline.py --project $P --affected seg-003

# 收尾：旁白轨 → 字幕 ASS → 成片（混音 + 烧字幕 + 编码，-14 LUFS）
python3 $T/scripts/build_timeline.py --project $P --voice-mix
python3 $T/scripts/make_ass.py --project $P
python3 $T/scripts/build_final.py --project $P            # out/final.mp4；--draft 出 720p 审阅版
```

> `build_final.py` 假定 `out/seg-NNN.mp4` 已齐、`out/narration.wav` 已生成、`audio/bgm.wav` 与 `audio/sfx.wav` 可选存在、`out/captions.ass` 由 `make_ass.py` 生成（字体放 `video/assets/fonts/` 或 `assets/fonts/`）。混音链路与实测响度见 [11 §4](11-pitfalls.md)。

**并行渲染**（文章的经验）：段之间独立，天然可并行。渲染时分两批（两台机器或两个进程），段号奇偶分；拼回来按 `timeline.json` 的顺序 concat。渲染前确认所有机器的 `timeline.json` 一致（同一 hash）。

## 5. 抽帧 QA（机器点名 + 定点目检）

段/章渲完，先跑机器体检，再人看：

```bash
python3 $T/scripts/qa_frames.py --video out/chapter-01.mp4 --out out/qa-01.json --fps 1
```

机器查：

- **黑帧**：连续 > 0.5s 的近全黑帧（允许但需要声明，如转场）。
- **冻结帧**：连续 > 3s 画面几乎不变（静止的讲解拍可以，但需要知道）。
- **时长**：实际时长与时间轴预算的偏差（> ±1s 告警）。
- **抽帧图**：每秒一张拼成联系表，供人目检连续性、安全区、文字截断。
- **画面-旁白同步率**：`motion_sync.py`（[§3.6](#36-画面跟着旁白动静止句--退回18lovideo-absorptionmd-3)）—— 有段被退回就先补动作再进章审。

**联系表复核口径（lovideo，[18](18-lovideo-absorption.md) §4）**：段长 ≥10s 取 9 帧（3×3）、否则 6 帧，每帧取段内 `(i+0.5)/n` 处，单帧长边缩到 640 再拼（400 太小，小字和遮挡看不出来）。看表时只报「观众一眼能看出的毛病」10 条：文字压字/压线/被挡；字或关键图形被切；巨大色块盖住主体；空帧/坏帧；乱码缺字；屏幕字与已审文案矛盾；描述里必须出现的东西认不出；旁白说到新东西画面没跟上；内容挤在小块大半画面空着；解释性文字手机看不清。审美、节奏、小对齐不算毛病。

人查（定点看）：转场是否顺畅、字幕有没有被挡、元素是否出画、图表数字是否与口播一致。

**成片复检（合完 final 之后做一次，抓静帧看不出的问题）**：每 4 秒抽 1 帧拼 3×3 联系表扫全片（208s ≈ 6 张表），可疑点再抽**原分辨率**帧放大看。重点查：信息流空窗、场景文字压字幕、淡出残影、巨型字符块、片尾卡时长、开关/状态与口播相反。步骤见 [11 §3.5](11-pitfalls.md)。

## 6. 按章审片循环

1. 每做完一章：`build_timeline.py --concat --chapter N` → 得到 `out/chapter-N.mp4`（+ 抽帧联系表）。
2. 用户按章看（720p 就够），问题写到 `review/board.jsonl`，`stage: "N5"`、`target: "seg-007"` 或 `sentence`。
3. agent 只改受影响的段 → 小批重渲 → 更新章成片，**不整章重做**。
4. 每章 3 轮以内收敛；3 轮还不过多半是分镜/风格问题，退回 N4/N3 修源头，而不是继续磨代码。
5. 全部章完成后过 N5 门 → 进入 N6（拼全片、混音）。

## 7. 通过门（N5）

```bash
python3 $T/scripts/check_project.py --project $P --node N5
```

- `out/chapter-*.mp4` 覆盖所有章；`out/seg-*.mp4` 覆盖所有非空段（或已 `--concat`）。
- `qa-*.json` 已生成且无 FAIL；每个 FAIL 已处理或在看板有豁免记录。
- `motion_sync.py --project $P` 无退回段（静止句占比 ≥1/3 的段先补动作再进章审；见 [§3.6](#36-画面跟着旁白动静止句--退回18lovideo-absorptionmd-3)）。
- **镜头抽检**：每章抽 2 个段边界的前后帧，确认有相机位移与转场承接；相邻段定妆帧不是同一构图（[14 §7](14-camera-craft.md) 验收 8 项）。
- `board.jsonl` 中 N4/N5 的 meaning/content/motion 类 open 批注为 0。
- `tsc --noEmit` 零错误记录（`video/.tsc-ok` 或 check 命令里跑）。
- 用户点头。

## 8. DeepSeek 用法

- 场景编码：`deepseek-flash` 思考 `high`（默认）；一次只给它**该段的分镜 + 相关元素 + theme/timing**，不要把整集代码塞进上下文（1M 也装得下，但注意力会摊薄，改错文件）。
- 最难的 1–2 个段（3D 质感/复杂推理动画）：单独升 `deepseek-v4-pro`，思考 `high`；产出后回归 flash 做常规段。
- 每轮改完必须跑 `npx tsc --noEmit` 并回报错误；要求 agent「先复述要改的 2–3 个点再动手」，减少大改误伤。
- 前缀缓存：`style-spec + elements + theme` 固定放会话最前，段代码在尾部；同一段的连续修改在同一会话里追加（命中缓存），跨段开新会话复用同一前缀。
- 提交渲染前让它写一句 changelog 进 `video/CHANGELOG.md`（改了什么、影响哪些段）。
