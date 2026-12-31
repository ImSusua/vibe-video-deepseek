# 11 · 实战踩坑手册（来自一次完整长片制作）

这份清单来自一次真实的长片全流程（208 秒、6 章、53 句、21 段、hyperframes 自建 HTML 舞台、无 DeepSeek Key）。每条都是**实际踩到并修掉**的问题，照着查能少走一整轮返工。症状按「你会看到什么」记录。

> 结论先行：**渲染前先跑 `check_project.py --project $P --doctor`**，它会替你查出 ffmpeg/libx264 与 edge-tts 这两个最常见环境坑（§1）。

---

## 1. 环境与工具

### 1.1 `ffmpeg` 没编进 libx264，拼接/成片直接失败

- **症状**：`build_timeline.py --concat` 报错 `Unknown encoder 'libx264'`，或编码退出非 0。
- **原因**：不少发行版（含本沙箱）的 `/usr/bin/ffmpeg` 出于许可原因不带 x264；脚本默认优先 `libx264`。
- **处理**：
  - 首选 `pip install imageio-ffmpeg`（自带带 x264 的二进制，无需 root）；
  - 或显式指定：`export VV_FFMPEG=/path/to/ffmpeg`；
  - `vvcommon.ffmpeg_bin()` 会按 `VV_FFMPEG` → PATH 上带 x264 的 ffmpeg → imageio-ffmpeg → 任意 ffmpeg 解析，全脚本统一使用它；`--doctor` 会检查当前选中的 ffmpeg 是否含 libx264。

### 1.2 没有 `DEEPSEEK_API_KEY`：配音退回 edge-tts

- **症状**：`ds.py tts` 401/缺少 key。
- **处理**：用本 skill 自带的 `scripts/tts_edge.py` 做句级配音（带 WordBoundary 字级时间）：
  ```bash
  python3 $T/scripts/tts_edge.py --project $P --voice zh-CN-YunxiNeural --rate +8%
  python3 $T/scripts/tts_edge.py --project $P --only c05-s006 --force   # 只重配改过的句
  ```
  产出 `audio/clips/<id>.wav`（24k 单声道 s16）、`audio/manifest.json`（含 `text_hash`，幂等）、`audio/word-timings.json`。
- **解释器坑**：`edge-tts` 常被装进系统 Python（`/usr/bin/python3`）而不是 pyenv/venv 的 `python3`。报 `ModuleNotFoundError: edge_tts` 时换解释器再跑，例如 `/usr/bin/python3 $T/scripts/tts_edge.py ...`。`--doctor` 只检查当前解释器，会有 WARN 属正常。

### 1.3 搜索工具不可用（WebSearch 403）：改用资料 API 取证

- **症状**：WebSearch 返回 403/拦截，无法直连 PubMed 页面（Auth/cookie 墙）。
- **处理**：
  - 文献元数据与摘要用 **Europe PMC REST API**（无鉴权）：
    `curl "https://www.ebi.ac.uk/europepmc/webservices/rest/search?query=TITLE:%22Schedules%20of%20Reinforcement%22&format=json"`
    或 `query=DOI:10.1126/science.275.5306.1593`；
  - 维基百科用 `WebFetch` 取正文（对专利/声明类事实**核对一手来源**，不把未证实的说法写进稿子）；
  - 查不到一手来源的细节（例如「某年某公司申请了滚动专利」）要么降级为不断言，要么删掉。
- 把每条来源落到 `research/sources.md`，N2 审校只引它。

---

## 2. 画面构图与文字

### 2.1 字幕安全区（最容易犯，且 N4 静帧看不出来）

- 1080p 下，底部字幕（54px、MarginV 58、最多两行）实际占用 **y ≈ 870–1030**，且字幕由 `build_final` 在最后一步才烧上去——**写场景时根本看不见它**。
- **硬规则**：场景内任何**必须可读**的元素（正文、标题、标签、pill、卡片、人偶脚底）下沿留在 **y ≤ 840**；底部 200px 留给字幕与留白。
- 实例：`seg-015` 的「手，却停不下来」原本落在 y≈900，成片里正压字幕——静帧审查看不出来，只能在成片抽帧时发现。

### 2.2 交叉淡出不留残影

- **症状**：新画面出现时，旧画面的卡片/大字还以 ~5% 透明度叠在上面，读起来像重影。
- **处理**：旧层淡出必须到 **opacity 0**（不要留 5–10%），并同时上移/缩小错开 ≥100px；淡出时长 400–600ms 与淡入错开 60–150ms。窗口期只应存在 1–2 帧的过渡灰，不应有可辨认残影。

### 2.3 大字不要拿字符当图形

- **症状**：用 `❚❚`（U+275A）、`▶`、emoji 做 800px 大图标，结果渲染成两个**灰色实心块**（或字体回退成豆腐块）。
- **处理**：大于 ~150px 的符号一律用 SVG 画（圆角 rect / path / circle），并固定 `fill` 颜色与透明度；小字号（≤46px）的符号可用字符，但优先统一成同一套 SVG 图标。

### 2.4 滚动信息流必须「两轮内容 + 周期 = 单轮高度」

- **症状**：手机信息流滚着滚着**整块变空**（或只剩底部半张卡）——每轮快结束的那 1–2 秒出现「空窗」。
- **原因**：`translateY(-(t*speed % P))` 里的周期 `P` 若大于单轮内容高度，或内容只有一轮，取模后段就会露出空白。
- **正解**：
  - 渲染 **两轮**卡片（同一套 hot 标记重复一遍）；
  - 周期 `P` = 单轮卡数 ×（卡高 + 间距），例如 8 × (150+14) = 1312px；`off = (t * speed) % 1312`；
  - 第二轮的 y 正好接在第一轮之后，首尾无缝。
- 验证：把 `t` 设到周期末尾（`P/speed - 0.2s`）截一帧，看手机是否仍有卡。

### 2.5 小图标与数字别贴边

- 电池与「4%」、pill 与图标等行内元素给 `gap ≥ 24px`；用 `gap: 36px` 这种明确数值比 `gap16` 更省心。

### 2.6 片尾卡至少留 2 秒「满不透明」

- **症状**：片尾卡（标题 + 来源 + AI 声明）在 s2+1700ms 才淡入，全片 208s 就结束了，只有约 1 秒可读。
- **处理**：显形时间提前到 s2+1100ms 或更早（淡入 400–500ms），保证成片结尾有 ≥2s 的完全可见时间；片尾卡不要与上方卡片重叠，下沿同样要避开字幕区。

### 2.7 标注线（划掉/圈选/箭头）写死坐标，一定划偏

- **症状**：开场「没**自制力**？」的红线没有划在「自制力」上——红线整体偏右下，左端从「自」字中间起、右端穿到「？」上，字脚被切、问号被连坐。静帧看起来「差不多」，成片放大后很显眼。
- **原因**：SVG 用写死的 `left:186px; top:74px; width:430px` + 写死的 `d` 路径去对齐另一段文字。字号 132px × 5 个汉字的总宽、字距、行高、字体度量一变，坐标就错位（实际「自制力」起点比写死值早约 54px、宽约 396px 不是 430px）。
- **正解**（在场景 `init()` 里按目标元素实测盒计算，再交给舞台动画）：
  ```js
  const sp = root.querySelector('#strike');           // 要被划掉的那个 span
  const svg = root.querySelector('#strikeline');
  const pad = 14, boxH = 40;
  const w = sp.offsetWidth, x0 = sp.offsetLeft, y0 = sp.offsetTop;
  const cy = y0 + sp.offsetHeight * 0.53;              // 汉字视觉中线
  const W = w + pad * 2;
  svg.setAttribute('viewBox', `0 0 ${W} ${boxH}`);
  svg.setAttribute('width', W); svg.setAttribute('height', boxH);
  svg.style.left = (x0 - pad) + 'px';
  svg.style.top = (cy - boxH / 2) + 'px';
  path.setAttribute('d', `M6 ${boxH*.60} C ${W*.34} ${boxH*.18}, ${W*.68} ${boxH*.86}, ${W-6} ${boxH*.40}`);
  ```
  要点：`offsetLeft/Top/Width` 与绝对定位的 SVG 必须相对**同一个 positioned 容器**；先设 `d` 再让 `buildAnims()` 调 `getTotalLength()`（顺序：`init → buildAnims`）；用 `getBoundingClientRect()` 会带 transform，入场动画期间算不准，改用 offset 系列。
- **推广**：圈选框、下划线、箭头、光圈、连接线，凡「依附于某段文字/某个元素」的装饰图形，都用实测盒算；不要手调像素。「写死坐标」只允许用于全屏定位的固定 chrome。
- **验收**：把红线覆盖目标的 2–3 帧（动画中 + 完成 + 消失前）原分辨率抽出来看：线的左端应在目标首字左缘 ±8px，右端在末字右缘 ±8px，垂直穿过字的中线，不碰相邻字。

#### 2.7.1 二次返工：span 的「行盒」≠ 字形「墨迹盒」

- **症状**：按 `offsetTop + offsetHeight*0.53` 算出的线，放大看仍压在字的下三分之一，且右端越过「力」伸到「？」下面（span 宽 324 < 字形墨迹宽 + 字距）。
- **原因**：inline span 的盒子是**行盒**（含行距与字体上下留白，高 163px 而 h1 盒才 144px）；Smiley 这类字体 glyph 只占 em 的一部分（约 0.7em 高），墨迹中心比行盒中心高 ~25px；`offsetWidth` 也不含字符侧边空白与斜体探出。
- **正解**：用 canvas 字体度量拿**墨迹盒**（在 `document.fonts.load('132px Smiley')` 完成后重算一次）：
  ```js
  const cs = getComputedStyle(sp);
  const ctx = document.createElement('canvas').getContext('2d');
  ctx.font = parseFloat(cs.fontSize) + 'px Smiley';
  const m = ctx.measureText('自制力');           // 要划线的那几个字
  const sr = sp.getBoundingClientRect(), cr = cont.getBoundingClientRect(); // cont = 同一个 positioned 容器
  const lineH = parseFloat(cs.lineHeight);
  const halfLead = (lineH - (m.fontBoundingBoxAscent + m.fontBoundingBoxDescent)) / 2;
  const baseline = (sr.top - cr.top) + halfLead + m.fontBoundingBoxAscent;
  const cy = baseline - (m.actualBoundingBoxAscent - m.actualBoundingBoxDescent) / 2;  // 墨迹垂直中心
  const x0 = sr.left - cr.left - m.actualBoundingBoxLeft;   // 墨迹左缘
  const x1 = sr.left - cr.left + m.actualBoundingBoxRight;  // 墨迹右缘
  ```
  `viewBox` 宽 = `x1-x0 + 2*pad`，`left = x0-pad`，`top = cy - boxH/2`。`init()` 时字可能还没 load 完：先算一次，再在 `document.fonts.load(...)` 的 `.then` 里重算，并让 `update()` 第一帧兜底重算一次。
- **绘制自管**：路径长度随重排变化，别再靠 `data-draw` 在 boot 时缓存的 `len`——在 `update(t,U)` 里按 `this._len = path.getTotalLength()` 设 `strokeDasharray/offset` 更稳。
- **验收**：1200×300 裁剪放大看：线穿过字高 45–55% 处，两端各出字缘 ~12px，不伸进标点。

### 2.8 成片像 PPT（不是某帧的 bug，是系统缺层）

- **症状**：全片每一段都是「左上标题 + 居中卡片 + 底部字幕」，画布全程静止，段与段之间硬切，看完像"带配音的幻灯片"，和 Claude/GPT 做的视频差距明显。
- **原因**：① 没有相机层（只靠元素淡入）；② 元素入场后就冻结；③ 段边界裸切；④ 版式一个模子 + 同屏堆信息。
- **处理**（详见 [14 §0/§6](14-camera-craft.md)）：舞台加**相机层**（段间 push/pull 交替 + 头尾 zoom/blur 承接，切点 scale 连续）；加**质感层**（多层渐变底、三光团、静态网格、顶光锥、噪点、暗角、玻璃卡、金属/发光主体、字影与辉光）；逐段排**版式轮换**；同屏 ≤3 组、一屏一 hero。
- **验收**：段首/段尾帧 scale 差 >2%，边界前后 3 帧可见模糊/缩放；相邻三段定妆帧不是同一构图。

### 2.9 元素缩放/位移后互压、压字幕带（布局改动必查边界）

- **症状**：手机按 `scale(0.84)` 摆放后又 `translateX(-140px)` 向内靠拢，底部 914px 压到 836px 的说明文字与「手机」标签，还探进字幕带；设备标签写在设备正下方，一挪位就跟着压字。
- **处理**：缩放后的实际占位要重算（`top + 600*scale`，要 ≤840）；标签放设备上方或侧边；说明文字放在两台设备**中间的空档**（先算左右设备占位再定中心）；改完抽**动画完成帧**（不是起始帧）核对。
- **验收**：该帧原分辨率看，每个元素包围盒互不相交、底边 ≤840、字幕带（y≥870）为空。

### 2.10 `data-in` 元素又写 inline `transform`：缩放被舞台动画吞掉

- **症状**：舞台每帧 `el.style.transform = 'translate(...)'` 覆盖掉同一元素上的 `transform: scale(0.5)` —— 本该 150×300 的手机按 300×600 原大渲染，压住旁边的箭头、说明文字并探进字幕带；反过来，若 `update()` 里自己写 transform，入场动画的位移又被覆盖成 0（只剩淡入）。
- **处理**：**定位 / 入场 / 缩放分三层**：外层 `.abs` 只定位；中层挂 `data-in` 做入场；缩放在里层 `div`。或删掉该元素的 `data-in`，在 `update()` 里用 `p0 = U.ep(t, t0, 600)` 把位移与 `scale()` 乘在一起自管。
- **验收**：`grep -n 'data-in' video/src/scenes/*.js | grep 'scale('` 结果为空；抽**动画完成帧**核对缩放后的实际占位。

### 2.11 字幕带按「两行」算（上沿 ≈ y870）+ 程序化排版体检

- 1080p、MarginV 58、54px：单行字幕上沿 ≈ 957，但**两行时上沿 ≈ 870**。只要某句是两行，870 以下就不能放任何可读物；主体底边按 ≤860 收，且要算上相机推近（×1.045）的外扩。
- 逐帧肉眼看 21 段 × 多句查不完，改用 `scripts/layout_audit.py --project $P`：Range 墨迹盒 + overflow 裁剪，在「每句 start+0.9s / end−0.25s / 段尾 −0.12s」（动画完成态最易越界）采点，报 SUBBAND / OVERLAP / SMALL（<28px）/ EDGE（<56px 贴边）/ BLOCK（手机、卡片、机器等主体块下沿 >868）。
- 常见修法：整组内容上移；hero 字号降一档；设备标签从下方挪到上方；底部说明移进主体下方的空档。
- **验收**：`layout_audit.py` 退出码 0（无 SUBBAND/OVERLAP/BLOCK；SMALL/EDGE 也清零）。

### 2.12 标注线动画和淡出同时发生：线等于没画

- **症状**：排版体检 0 条、红线位置也对，但成片里「划掉快乐」这个动作观众根本看不见——`update()` 里 `strokeDashoffset` 从 `S(2)+250` 开始画（400ms），而卡片 `opacity = 1 - ep(S(2)+60, 420)` 同一时刻已淡到 0：线画完时底下已经没字了。
- **原因**：标注线的动画起点照抄了旧版 `data-draw="s2+0.25"`（当时卡片不淡出），改成「出现新句时旧卡片淡出」后没跟着挪。
- **处理**：线要在**被划对象正在被念的那一句**里画完并停留 ≥1s：`k = easeOut(p(t, S(1)+1500, 500))`，之后随卡片一起淡出（`p2` 仍从 `S(2)+60` 起）。入场（`s1+0.55`）→ 划线（`s1+1.5`）→ 淡出（`s2+0.06`）三段错开。
- **验收**：在**该句结束前 0.3s** 抽一帧（不是段尾），放大看线是否已完整压在字上；`qa_frames` 查不出这类问题。

### 2.13 旧块淡出与新块淡入同时开始：0.3 秒的交叉叠字

- **症状**：每句起止采样时排版体检 0 条，但成片在两句之间能看到 0.3–0.5s 的「重影」——上一句的大字和下一句的大字叠在一起，像双曝。208s 片里 seg-007 / 011 / 015 / 018 / 021 五处都有。
- **原因**：写场景时习惯 `p = ep(S(1), 420)` 同时驱动 `旧.opacity = 1-p`、`新.opacity = p`（交叉淡变）。只要两块文字位置有重叠，过渡中间必叠字；每句 `start+0.9s / end−0.25s` 采点都在两头，抓不到。
- **处理**：**先 out 再 in**——旧块从 `S(1)-0.28` 起 300ms 淡出完，新块从 `S(1)+0.12` 起 420ms 淡入；两段不共享同一个 `p`。位移/缩放也各用各自的进度（`pOut` / `p1`）。
- **验收**：`python3 $T/scripts/layout_audit.py --project $P --sweep 0.5` 输出 0 条（0.5s 步长铺满整段；0.25s 档会多出几处「入场动画从下方滑过」的瞬时越界，属可接受，见 15 §8）。

### 2.14 章节标头在「章间停顿」里跳到最后一章

- **症状**：成片在每章最后 1.2s（`pause_chapter_ms` 的章间空隙）右上角章节条突然变成 `06 / 06 · 最后一章`，下一章开始才跳回来。抽帧 QA 按 1fps 采点常常正好错过。
- **原因**：舞台每帧按 `g = segStart + t` 全局时间查章节，写法是 `findIndex(c => g >= c.start_ms && g < c.end_ms)`；而章间空隙（如 31.85s–33.05s）不在任何章节区间内，`findIndex` 返回 −1，落到了 `ci<0 ? 末章 : ci` 的兜底。
- **修**：不要用「区间命中」，用「上一个已开始的章」：
  ```js
  let ci = 0;
  for (let i = 0; i < TL.chapters.length; i++) if (g >= TL.chapters[i].start_ms) ci = i;
  const c = TL.chapters[ci] || TL.chapters[0];
  ```
- **验收**：对每个**章尾段**（其 `end_ms` 等于下一章 `start_ms` 的段）在最后 0.5s 抽帧，或直接在 `player.html?seg=<章尾段>` 里 `setTime(dur_ms-800)` 读 `#chrome-chapter`；必须仍是本章。
- **注意**：这一条只影响「章尾段」，全量渲染之后才发现的话要重渲 5 段（每章 1 段），所以最好在 N4 抽静帧阶段就用 Playwright 过一次章节条。

### 2.15 场景元素 id 撞舞台 id、`.pill` 不是块级

- **症状 A**：一个 10×10 的学生点阵只用了一列、铺满整屏、还偏离场景。原因是场景元素写了 `id="grid"`，和 `player.html` 里舞台背景的 `<div id="grid">`（`#grid{position:absolute;inset:0;…}`）同名；`document.getElementById` 只认第一个，样式全打到场景元素上。
- **症状 B**：4 个 `class="pill"` 横排元素挤在左上角一列。原因是 `.pill` 是 `display:inline-flex`，没写 `.abs`（`position:absolute`）时不接受 `left/top`。
- **处理**：场景内 id 统一加前缀（`dots` / `clock` / `stampwrap`…），避开 `grid / bg / scene / grain / chrome / vignette / beam / sheen`；绝对定位的 pill/卡片一律带 `abs` 类；每次改完 id 用 Playwright 打印 `getComputedStyle` 与 `getBoundingClientRect` 复核，再重跑 `layout_audit.py --sweep 0.5`。

### 2.16 预防在前：三道闸门，把「体检的发现」变成「写的时候就拦住」

- **原则**：体检（`layout_audit`）是兜底，不是流程。凡能静态判定的错，都应在**写场景的分钟级**被 `scene_lint.py` 拦掉；凡只能几何判定的，在**仍没烧 40 分钟渲染前**用 `--sweep 0.5` 拦掉。
- **三道闸门（顺序固定，前一道不过不进下一道）**：

  | 闸门 | 命令 | 抓什么 | 何时 |
  |---|---|---|---|
  | ① 静态 lint | `scene_lint.py --project $P` | RESERVED_ID（撞 `#grid` 等）、DUP_ID、ABS_MISSING（pill 没 `abs`）、DATA_IN_XFORM、SMALL_FONT、CROSSFADE?、MISSING_TARGET、CHROME_FALLBACK | 写完场景立即，2 秒 |
  | ② 密集体检 | `layout_audit.py --sweep 0.5 --json out/layout-audit-sweep.json` | SUBBAND / OVERLAP（含过渡中途）/ BLOCK / SMALL / EDGE | 静帧过目之后、全量渲染之前 |
  | ③ 门禁复验 | `check_project.py --node N3/N4/N5` | N3 要求 style-spec 写明「安全区」；N4/N5 自动跑 scene_lint；N5 要求 `out/layout-audit-sweep.json` 存在且为 0 条 | 各节点点头前 |

- **「体检 124 条」这类事故的复盘口径**：按类型归并 → 能静态判的一律补进 `scene_lint` 规则（不是只修当前场景）→ 补 `11-pitfalls` 一条 + CHANGELOG 一行；只有「几何/时间」类（碰撞、越界）留给 `layout_audit`。
- **命名与样式纪律**（写场景前贴在手边）：场景 id 全部带业务前缀；`left/top` 必须落在 `position:absolute` 上（有 `abs` 类或自有 CSS 已声明）；`data-in` 只管入场；字号 ≥28px；大数字上方标签留 `margin-top`；淡出完成再淡入。

### 2.17 卡点（节拍量化）的四个坑

- **坑 1：量化后段落时长变负**。量化要「先把所有段的 `start_ms` 改完，再算 `end_ms`」；一边改起点一边用下一段起点算终点，会用到旧值 → 出现 `dur_ms` 为负的段（现象：渲染帧数错乱、章节拼接错位）。
- **坑 2：时间轴吸了，音效没吸**。`synth_audio.py` 的 cue 时间 = 句首 + 固定偏移（0.15/0.65/1.60…），句首吸附后这些偏移会落到拍与拍之间。已内置：有 `audio/beatgrid.json` 时 cue 自动吸附 1/8 音符；自己写音效脚本也要照办。
- **坑 3：BGM 与时间轴不是同一个原点**。时间轴小节 0 是「成片 t=0」；BGM 床必须让 `--start-bar` 的**小节线**对齐成片 t=0（`bgm_bed.py` 用 `beatgrid.downbeat_ms + bar*bar_ms` 算切点）。差半拍 = 全片听起来都在抢拍，而且越往后越明显（BPM 写成整数 113 而不是实测 112.907，10 分钟能漂 0.5 拍）。
- **坑 4：循环点不在同段落**。曲目不够长要循环时，循环区间必须落在**同一段落**的小节线上（看 `beat_grid --print` 的能量），交界做 1 小节等功率交叠；从主段硬跳回引子会「每次都像重播」。
- **验收**：`out/beat-sync.json.ok == true`；抽 3 个切点量「变化帧 − 最近小节线 ≤ 1 帧」；N5 门禁会查 beat-sync / beatgrid / bgm.wav 三件套。
- **长度预算**：量化只往后推（不切配音），实测每段平均 +1.1s、全片 237.1s→250.8s（+5.8%）。`target_seconds` 的 ±15% 窗口要留出这段余量；句首吸 1/8 音符（`beat_sent_div=2`）比吸整拍省 ~15s。

### 2.18 旁白在说、画面停着（静止句）

- **现象**：一句 3–4 秒的旁白期间，画面只有入场动画早就播完了，之后一动不动——单看静帧没问题，`film_gate` 的「变化帧占比」也过得去，但观众体感是「PPT 念稿」。
- **量法**（`motion_sync.py`，lovideo 口径）：5 fps、长边 160 灰度、相邻帧像素差 >8、变化面积 >0.05% 算动；句内动步 <25% 判静止句；静止句时长 ≥ 本段旁白 1/3 → 退回。本集 26 段里抓到 seg-008「囚徒困境」句（17%）与 seg-015 四象限 2 句（24% / 9%）。
- **修法**：一次性动作（盖章、点亮、切换）之后补**持续低幅运动**——当前高亮格 2–3% scale 呼吸 + brightness 脉冲、印章 ±2° 摆动、四格每 620ms 依次扫描高亮。别用「加一个大动画」糊，动作要落在它所属的词上。
- **预防**：写 `update()` 时问一句「这句旁白 3 秒，我第 2 秒在动什么」；`scene_lint` 查不了这个，只能靠 `motion_sync` 事后量——所以它在 N5 门禁里。

### 2.19 字来不及读、字太小、换画幅就溢出（lovideo 三条硬线）

- **停留时长**：一条字完整停留 ≥ 1.5s + 每汉字 0.22s（其他字符 0.07s）；6 字 ≈ 2.8s，12 字 ≈ 4.2s。段尾最后 2 秒不再出新字（观众读不完就切了）。
- **字号**：解释性文字 ≥ 画面高度 3.5%（1080p 即 38px）；28px 只留给脚注/胶囊。手机竖屏看 28px 的正文就是糊的。
- **换画幅**：竖版 9:16 不能把 16:9 直接裁中间——要按 `H` 的分数重排（主体上移、字缩行短、底部 14% 仍留给字幕）；3:4 比 9:16 矮 1/4，位置要单独给。`layout_audit` 的 868 线 = 1080×0.804，和 lovideo 的「底部 14%」同源。
- **分镜先拦**：`storyboard_lint.py`（一句 ≤60 字符且 ≥8 汉字、一镜 ≤6 句、屏幕文字 ≤14 字、总字数 ≤ 目标片长×3.5×1.15、`style-spec.md` 要有 ≥60 字画面设定）。

---

## 3. 动效与抽帧 QA

### 3.1 静止段被 QA 判 freeze：加「永远在动」的环境层

- **症状**：`qa_frames.py` 对 2–3 秒的字幕/静物段报 `freeze` WARN（>1.5s 帧差过小）。
- **处理**：给全场加 **连续** 环境动效，而不是只靠元素入场：
  1. **柔光带横扫**：一条 1500×1200 的 `linear-gradient` 以 `mix-blend-mode: screen` 每 12s 扫过全屏 5000px（位移匀速，不要缓动）；
  2. **背景光斑匀速漂移**：用三角波 `tri(u)=asin(sin(u))*2/π` 代替 `sin`——`sin` 在极值附近速度为 0，长镜头中段仍会「冻住」；
  3. **舞台微呼吸**：`scale(1 + 0.0075*sin(t*0.52))`（约 0.7%，肉眼稳定但帧差可见）；
  4. 元素级：关键道具 `float / breathe` 循环。
- 这些是「化妆」不是「讲事」：一屏仍然只做一件事（见 06 §3.4）。

### 3.2 帧驱动舞台的三个不变量（自建 HTML 舞台 / hyperframes 变体）

1. **t 是唯一输入**：所有动画写成 `f(t)`，禁止 CSS transition/定时器/Date.now；
2. **同 t 幂等**：同一 t 重复截图结果一致（无随机、无累积状态）；
3. **全局帧对齐**：段内时间 `t = gframe * 1000/fps - seg.start_ms`，跨段拼接才不抖。

### 3.3 渲染耗时与断点续渲

- 参考量级：1080p、21 段共 6245 帧，4 worker 约 20 分钟；5 段（~1750 帧）约 4 分钟。
- 实现断点续渲：若 `video/.frames/<seg>/` 已有 ≥ 帧数，跳过抓帧直接编码；改场景后先清该段帧目录。

### 3.4 QA 节奏

- 每章渲完：`qa_frames.py --video out/chapter-NN.mp4 --out out/qa-NN.json --fps 1 --expect <章时长>`
- 成片后：再跑一遍 `--video out/final.mp4 --out out/qa-final.json`。
- freeze WARN 属可接受项（在本项目里最多 8 条，均为 2–3 秒的静物段）；**FAIL 必须清零**。

### 3.5 成片复检（一次性抓「静帧看不出来」的问题）

1. 每 4 秒抽 1 帧、拼 3×3 联系表扫全片（208s ≈ 52 帧 ≈ 6 张表）；
2. 可疑时间点再抽**原分辨率**帧放大核对（文字重叠、压字幕、空窗、灰块）；
3. 修复后：重渲受影响段 → 重建受影响章 → 重跑章节 QA → `build_final.py` → 全片 QA → `--final`。
4. 重点排查清单：**手机/信息流空窗**、**场景文字压字幕**、**残影**、**大字符块**、**片尾卡时长**、**开关/状态与口播相反**。

---

## 4. 声音

### 4.1 响度链路（实测有效）

| 步 | 做法 | 实测 |
|---|---|---|
| 旁白 | `acompressor=threshold=0.05:ratio=3:attack=4:release=160:makeup=1.6` + 两遍 `loudnorm`（I=-14, TP=-1, LRA=9, linear=true） | -14 LUFS |
| 配乐 | 先独立 loudnorm 到 -19 LUFS；再做**侧链**：`[bgm][nar]sidechaincompress=threshold=0.05:ratio=5:attack=20:release=350` | -21.9 LUFS（旁白下） |
| 音效 | `volume=0.85`，只挂动作点 | — |
| 总混 | `amix=inputs=3:duration=first:normalize=0` → 量 I，`volume=<delta>dB` 线性补到 -14 → `alimiter=limit=0.80:attack=5:release=60:level=disabled` | -14.0 LUFS / -1.5 dBTP |

- 成品校验：`ffmpeg -i out/final.mp4 -filter_complex ebur128=peak=true -f null - 2>&1 | sed -n '/Summary/,$p' | grep -E "I:|Peak:"`。

### 4.2 烧字幕

- `scripts/make_ass.py` 生成 `out/captions.ass`（与 srt 同源同步，标点断行，两行）；
- `scripts/build_final.py` 在编码时用 `ass=filename=...:fontsdir=...` 烧录；字体文件放 `video/assets/fonts/` 或 `assets/fonts/`；
- 样式：Noto Sans CJK SC Bold 54px、字色 #F5F1E6、描边 4px 深色、MarginV 58、左右 120——与场景底色对比够用；
- **改了台词必须重生成 ass**（timeline → make_ass → build_final）。

### 4.3 配乐像循环 BGM：整片一个密度（LRA 1.3 的教训）

- **症状**：`ffmpeg ... ebur128` 的 **LRA < 3 LU**；4–8 小节和弦从头循环到尾；段落之间只有音量加减、没有乐器加减；听 1 分钟就疲劳。
- **修**：按章重新起拍 + 六种编曲型（见 [07 §2.1](07-finish.md) 与 `scripts/synth_audio.py`）；至少 2 个主题动机，最紧张章的主题故意「不解决」；开场比峰值低 3–4 dB。
- **三个易漏**：
  1. 段落截在「章尾句结束」而不是「下一章 start」→ timeline 里 1.2s 章间空隙只剩 pad 尾音，0.3s 窗电平掉到 −36 dB；段尾要延伸到下一章起点并用 fill / pick-up 收。
  2. riser 像素级太轻（`max 归一 × 0.25` 再被鼓吃掉）→ 独立 fx 轨 + 0.6 倍电平；impact（低频）与 SFX whoosh（高频）分工。
  3. 侧链前不归一 → 配乐和旁白抢响度；bgm 先线性归一到 −19 LUFS 再侧链（`build_final.py` 已内置）。
- **验收数据**：LRA ≥ 4 LU；章均 RMS 阶梯（开场 → 峰值单调上行，末章回落）；章界 −1.2s ~ −0.3s 不比章均低 10 dB 以上；频段随章节变化（开场 2–8k 暗、峰值章 >8k 回来）。

---

## 5. 流程与门禁

- **N3 的 `style/pilot/` 必须非空**：把 2–4 张已渲的关键静帧拷进去即可作为「试镜」证据。
- **每章首句必须有 keyframe**：否则 `--concat --chapter N` 报「章首没有段起点」。分段边界与章节边界对齐，哪怕章首是句单独的静帧段。
- **改一句稿的传播**：改 narration → `--script` → 只重配改过的句（`text_hash`）→ `--timeline --captions` → 重拼受影响的章（不重渲画面）→ `build_final`。
- **交付前清中间产物**：`video/.frames/`、`audio/.work/`、`*.tmp` 可删；`out/qa-*.json`、联系表、`out/mix_audio.wav` 保留作证据。
- **发布前人工项**：平台「AI 生成语音」标注、简介口径核对、点发布——这三件事永远由人做。
