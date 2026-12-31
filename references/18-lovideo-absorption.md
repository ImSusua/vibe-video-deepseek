# 18 · 插件吸收：dsh-lovideo 的制作纪律（v0.6.0）

来源：DeepSeek Harness 插件 `dsh-lovideo`（npm `dsh-lovideo`，MIT，仓库 `oceanz0312/dsh-lovideo`，v0.6.15，2026-12 拉取）。
用户提到的「vibe-video-generator V7.5」在 DSH 插件目录（dshpluginhub 550 条 sitemap）、npm、GitHub 均未检索到同名条目；与它最接近、且能拿到完整规范的是 **dsh-lovideo**（117+ 风格、参考片蒸馏、本地 Chrome+ffmpeg 渲染、交段前检查）与 YouMind 的「Vibe 知识大赏 AI 影片生成器」（v6：6 段 × 2 秒一格、三层景深、关键帧总览复检两轮）。本篇只记**能直接量化、能落成脚本**的部分，并把每条对应到本 skill 的落地物。

> 一句话：lovideo 的强项不在画面风格，而在**出图之前就把「写不下、读不完、画面不动」拦下来**——这正好补上本 skill 从「事后体检」到「事前预防」的最后一环。

---

## 1. 分镜硬校验（出静帧之前就退回）

lovideo 的 `lovideo_plan` 对分镜做整版退回，阈值来自 `src/host/tools.js`（`DESCRIPTION_MAX=200`、`SENTENCE_MAX=60`、`SENTENCE_MIN_HAN=8`、`SENTENCES_MAX=6`、`SCREEN_TEXT_MAX=14`、`SCREEN_TEXT_PER_SEG=8`、`DIRECTION 60–400`、`facts ≤16`、`scenes ≤20`、一镜 ≥15 秒）。

| 指标 | 阈值 | 为什么 | 本 skill 落地 |
|---|---|---|---|
| 一句口播 | ≤ 60 字符（含标点） | 一句念完不换气，字幕一行放得下 | `storyboard_lint.py` FAIL |
| 一句口播下限 | ≥ 8 个汉字 | 「慢慢来。」这类凑数句并进相邻句 | WARN |
| 一镜（段）句数 | ≤ 6 句 | 一镜一个制作单元，塞太多必乱 | FAIL |
| 口播总字数 | ≤ 目标片长 × 3.5 字/秒 × 1.15 | 中文配音约 4 字/秒，逗号还要停；超了整片塞不下 | FAIL（读 `project.toml` 的 `target_seconds`） |
| 屏幕文字每条 | ≤ 14 字 | 观众读不完长句 | WARN |
| 屏幕文字每段 | ≤ 4 条（lovideo 8 条，本 skill 更严） | 一句口播最多配一两条 | WARN |
| 整片画面设定 | 必填 ≥ 60 字：主体/位置/主色与强调色/字位字号/镜头节奏 | 各段分开做，全靠它画成同一部片 | WARN（查 `style-spec.md` 的「画面设定」段） |
| 段时长 | < 8s 提醒（lovideo 是每镜 ≥15s，本 skill 是 8–15s 一段的快节奏，只提醒） | 段太短信息密度过高 | WARN |

**跑法**：`python3 $T/scripts/storyboard_lint.py --project $P --json out/storyboard-lint.json`（N4 前跑，FAIL 先改分镜再出静帧）。
**和 lovideo 的差异**：lovideo 还有「带数字的事实没被用上就退回」「每镜 ≥15 秒」「口播每镜 ≤6 句」——事实覆盖率本 skill 由 `check_project.py` 的 N2 事实核对负责，不重复做。

---

## 2. 文字要停够时间才读得完

lovideo 的 `segmentNote` 写死了一条公式：

> 一条字必须**完整停留** ≥ 1.5 s + 每个汉字 0.22 s（其他字符 0.07 s）才能退场或镜头结束：6 字标签 ≈ 2.8 s，12 字 ≈ 4.2 s；**镜头最后 2 秒不要再出新的字**。

- 落在本 skill：`06-motion.md §3.5`、`11-pitfalls.md §2.19`；写场景时按这个公式给 `data-in` 和退场时间。
- 搭配字号：**解释性文字 ≥ 画面高度的 3.5%**（1080p 即 ≥ 38px，手机能读）；本 skill 的 `scene_lint` 下限 28px 只兜「脚注/标签」，正文按 38px 走。
- 「文字被组件拆开写」的检查（`missingCopy`）：lovideo 会把「283 米」拆成 `value:283, unit:'米'` 再分块找，避免小模型悄悄丢字——本 skill 对应 `scene_lint` 的 `MISSING_TARGET`（storyboard 的 anchor 必须在场景里找得到）。

---

## 3. 画面要跟着旁白动（可量化）

lovideo 的 `quality.js` 在渲染后量一次「旁白在说话时画面有没有在动」，**不花模型调用**：

| 参数 | 值 | 含义 |
|---|---|---|
| `MOTION_FPS` | 5 | 每 0.2 s 取一帧 |
| `MOTION_EDGE` | 160 | 长边缩到 160 灰度 |
| `MOTION_PIXEL` | 8 | 相邻帧像素差 > 8 才算变了 |
| `MOTION_AREA` | 0.0005 | 变了的像素 > 画面 0.05% 才算「这一步在动」 |
| `MOTION_MIN_SHARE` | 0.25 | 一句旁白期间「在动」的步数 < 25% → 静止句 |
| `MOTION_MIN_SENTENCE_S` | 1.5 | 短于 1.5 s 的句子不判 |
| `MOTION_REJECT_SHARE` | 1/3 | 静止句时长 ≥ 本段旁白 1/3 → 整段退回补动作 |

**本 skill 落地**：`scripts/motion_sync.py`（逐段读 `out/seg-XXX.mp4` 或 `--video out/final.mp4`，按 `timeline.json` 的句子时间算静止句），退出码 1 = 有段要退回。
**写场景时的做法**（`segmentNote` 原文提炼）：
- 每句旁白配**一个清晰可见的动作**（进、动、变、亮、镜头动），动作起在它所属的词上（本 skill 用 `U.S(i)` + 字级时间，不猜秒数）；
- 动作之间让画面「活着」：动的东西继续动（循环/呼吸/漂移）；
- 高亮切换、盖章这类一次性动作，之后要有**持续的低幅运动**（呼吸 2–3% scale、亮度脉冲、印章摆动）——这正是本集 seg-008 / seg-015 被抓到静止句后补的东西。

---

## 4. 联系表复核（每段 6 帧或 9 帧，长边 640）

lovideo 在第一次完整渲染前只画 6–9 帧拼一张检查图，用一次小模型调用看「观众一眼能看出的毛病」，**有毛病就不渲染**，把毛病交回同一个制作会话改。

- 取帧：`n = 9` 若段长 ≥ 10 s，否则 6；第 i 帧取段内第 `(i+0.5)/n` 处（均分取每份中间，头尾都看到）。
- 拼图：每帧长边缩到 **640**（400 太小，小字和遮挡看不出来），3 列网格。
- **10 条缺陷清单**（REVIEW_RULES 提炼，可直接当审帧 prompt）：
  1. 文字压文字/压线/压图形，或被形状挡住读不出来；
  2. 文字或关键图形被画框切掉；
  3. 形状/色块/元素盖住主体或占了大半画面且明显不该在（高亮、光晕、粒子画太大）；
  4. 空帧或明显坏帧（开头刻意留白不算）；
  5. 乱码或缺字；
  6. 屏幕文字与已审文案矛盾；
  7. 描述里必须出现的东西任何一帧都找不到或认不出（主体、标题、该闭合/相连的线、点名的颜色）；
  8. 旁白说到新东西，画面还停在上句（首 1 秒可稍慢）；
  9. 内容挤在画面一小块，大半画面空着；
  10. 解释性文字小到手机上看不清。
- **本 skill 落地**：`qa_frames.py` 按章 1fps 出联系表；「每段 6–9 帧、单帧长边 640」的口径和 10 条清单写进 `06 §5`，作为审帧 prompt 用；`film_gate.py` 的静止/空画面/蓝紫是机器量，这 10 条是**眼睛量**。

---

## 5. 铺满围栏（写死尺寸 = 直接失败）

lovideo 的 `checkFill`：页面 `body` 直接子元素合起来的外框必须**正好**是 `0,0,W,H`（容差 1px），否则报错不渲染——「写死 1920×1080、换画幅就溢出或留空边」。

- 本 skill 对应：`layout_audit.py` 的 `EDGE`（真贴边）+ `scene_lint` 的 `ABS_MISSING`；写场景一律用 `left/right/top/bottom` 相对舞台，不写死整屏宽高（底图 `left:-60;width:2040` 这种「四周多留 60px」是有意的超框，不算违反）。

---

## 6. 多画幅适配（同一份场景代码）

lovideo 的 `PRODUCTION.md`：同一份 `scene.js` 要能在 16:9（1920×1080）、9:16（1080×1920）、3:4（1080×1440）下都画对：
- 读 `k.aspect` / `k.portrait` 决定摆位，位置写成 `H` 的分数而不是绝对值；
- **底部 14% 永远留给字幕**（`1080 × 0.14 ≈ 151px`，与 `layout_audit` 的 y>868 安全线同源）；
- 3:4 比 9:16 矮 1/4，要单独给位置，不能直接裁。

本 skill 默认 16:9，但发布版常要 9:16 竖版：见 `11-pitfalls.md §2.19` 的三条（安全区、字号、重排而非裁切）。

---

## 7. 风格包协议（可复用的「风格 Skill」）

lovideo 把每个风格做成一个 Skill 包：`SKILL.md`（含 `lovideo-job render ...` 渲染命令 + 画法）+ `assets/`（引擎/字体）+ `scripts/setup.py`（可选：开拍前准备草稿）。平台风格按内容寻址（sha256 = revision）下载安装，本机执行方式与网站沙箱一致。

- 本 skill 的对应物：`style/style-spec.md` + `style/pilot/` + `video/src/theme.css`；**可以借**的是「把风格写成能跑的一包」：画法（The style）+ 渲染入口 + 准备脚本三件套，换集时整包复用。
- 蒸馏出的风格要**清洗注入**：lovideo 的 `sanitizeDistilledStyle` 会剔掉任何含 `lovideo-job render` 的行，防止参考片里的文本注入改掉渲染方式——本 skill 的 `ref_extract.py` 只抽帧不执行外部文本，天然免疫；但「参考片里的字不要照抄进画面」仍要守。

---

## 8. 参考视频蒸馏（六步，可照抄）

lovideo 的 `distill.js`：

1. **抽 6 帧**（均分取每份中间）→ 每帧缩 **8×6** 读像素；
2. **量特征**：颜色量化到 6 档数主色（前 6 名 + 占比%）、平均亮度（0–255）、相邻帧灰度差均值（`motion`，越大运动越快）；
3. **写画法**（给模型的七件事）：整体气质；配色（给 #hex）；版式和构图（**三种画幅各写**，3:4 单独写）；字体与文字用法；运动语法（入场/节奏/转场/每段怎么收）；质感（颗粒/暗角）；要避免的东西；
4. **出样片**：每种画幅各一条 5 秒无配音样片；
5. **用户满意才保存**，之后和平台风格一样用；
6. 来源写进 `PROVENANCE.md`。

- 本 skill 落地：`03-style.md` 的拆参考片补「量特征」一步（`ref_extract.py` 已出主色/帧差，直接写进 `research/`）；「七件事」当 `style-spec.md` 的检查表。

---

## 9. 成片后的局部改片（不动整片）

lovideo 的 `lovideo_revise` 操作表，正好对应本 skill「改哪里只重渲哪里」：

| 用户说 | 操作 | 本 skill 对应 |
|---|---|---|
| 第 2 镜太长 | `trim`（只能变短） | 改 `project.toml` / `narration.md` 后 `build_timeline --timeline` 重算 |
| 把最后一镜挪到前面 | `move` | 改 `storyboard.yaml` 段序 + 重排 timeline |
| 第 3 镜字幕改成… | `caption` | 改 `narration.md` 对应句 → 重出 `captions.*` |
| 去掉字幕 / 不要配音 / 去掉配乐 | `subtitles` / `voice` / `music` 开关 | `build_timeline.py --voice-mix` 时关轨道 |
| 第 4 镜画面换成… | `redraw`（只重做这一镜） | `render.py --mode segs --only seg-004` + `build_final` |
| 改某镜口播 / 换风格 / 加减镜头 | 重新出分镜再开拍（没改的镜自动沿用） | 改 `storyboard.yaml` + `build_timeline`，只重渲变动段 |

---

## 10. 不照搬的部分（体裁不同）

- **一镜 15–25 秒**：lovideo 是「一句一个动作」的慢节奏短片；本 skill 是 8–15 秒一段、6 章 26 段的快节奏讲解，段时长不按 15s 卡。
- **底部 14% 字幕带**：一致（本 skill 的 868 线 = 1080×0.804）。
- **离线 TTS / 剪映导出 / 剪映工程**：本 skill 用 edge-tts/DeepSeek TTS + ffmpeg 直出，不需要。
- **`advance` 逐帧推进 / 页面 `ready(film)` 协议**：本 skill 是 `render.py` + `stage.js` 的 `seek(frame)` 等价物，不换。

---

## 11. 本集（chinese-education）已落地

| 动作 | 结果 |
|---|---|
| `storyboard_lint.py` | 26 段 / 57 句 / 26 关键帧：FAIL 0，WARN 3（kf-011 屏幕文字 17 字 ×2 处引用、seg-012 仅 6.4s）；补了 `style-spec §10 画面设定` 后 WARN 4→3 |
| `motion_sync.py` | 初跑 2 段退回：seg-008（「囚徒困境」句动步 17%）、seg-015（四象限 2 句 24% / 9%）→ 补持续低幅运动（扫描高亮 + 呼吸）重渲 → 复跑 **0 段退回、0 静止句** |
| 成片 | 重拼 263.57s；`film_gate` GREEN；`check_project --final` PASS（N5 已含 motion_sync） |
| 文字停留公式 / 字号 3.5% | 写入 `06 §3.5` 与 `11 §2.19` |
| 联系表 6/9 帧 + 10 条缺陷 | 写入 `06 §5`（审帧清单） |
