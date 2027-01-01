# Changelog

## v0.6.12 — 配乐回到「整段原曲」，不再剪接（2027-01-01 晚四改）
- 用户再次打回：「这个音频衔接不自然，因为你把它切断了，尽量使用原音频」。查实 v7 的映射本身仍有两处接缝（差一点 `7:6` 重复第 6 小节、`21-22:72-73` 跳尾；值班 `3-14:7-18` + `15:73`）
- **新默认口径**：`ffmpeg -i bgm-source.mp3 -t 片长 -af "afade=t=out:st=片长-0.95:d=0.95"` —— 原曲 **0s** 起整段截到片长，内部一刀不剪，只做尾部淡出 + 整体线性音量；**不用 `--map`、不做均衡**
- 关键发现：原曲 `bars[0]=2.079s`，从 **0s** 起算时原曲 drop（第 8 小节 16.96s）正好落成片第 8 小节 17.01s＝锚词；从 `bars[0]` 起反而会提前 1 小节
- 验收加「相关度」：成片音轨 vs 原曲前 N 秒 `r ≥ 0.999`、残差 < −45 dB（v8：0.99978 / −47 dB）→ 机器可证「没剪过」
- `references/16-beat-sync.md` §16.8 重写：整段优先 → `--map` 仅限一段连续 → `bgm_polish.py` 降级为按需；§6 排错表、§7 自检、SKILL.md 速查表 / 脚本索引 / 快车道同步
- `references/22-visual-quality.md` §5.2 记 v8；样例 `examples/silent-film/v8/`；工程实测：差一点 −14.0 LUFS / LRA 2.6 / TP −3.4，值班 −14.1 / 2.9 / −3.3，视频流与 v6 逐字节相同，对比图 `out/bgm-v8-whole-track.png`

## v0.6.11 — BGM 段落均衡（修「忽高忽低」）+ 映射禁跨段硬拼（2027-01-01 晚三改）
- 用户反馈：「背景音乐突然高突然低，感觉很不配」。实测 v6 的床：逐小节 RMS 起伏 6.2 dB（差一点）/ 5.5 dB（值班），最大相邻跳变 5.8 / 5.1 dB、std 2.08 / 2.02 —— 根因是 `--map` 跨段硬拼（引子→收窄段→副歌→再跳回）+ 原曲 drop 整段搬来
- 新增 `scripts/bgm_polish.py`：慢速包络均衡（0.35s 滑动 RMS → `target−env` ±6 dB → 0.3s 平滑；只压慢包络、保留鼓点瞬态）；`--arc "t=+dB,..."` 给情绪高点加梯形小弧（前 1.6s 升 / 后 2.2s 降）；首 0.15s / 尾 0.8s 增益渐回 0 dB 不抵消淡入淡出；印前后逐小节 RMS / 相邻差 / std，`--warn` 超阈值报 WARN
- `references/16-beat-sync.md` §16.8 重写步骤：映射改为**主体一段连续小节**（禁跨段硬拼），新增「段落均衡（必做）」「重测响度再 mux」；验收口径从「drop 比前一小节高 ≥4 dB」改为「相邻小节差 ≤1.5 dB、std ≤0.5 dB」
- `references/22-visual-quality.md`：§5.2 加 v7 记账；§6 排错表加「配乐忽高忽低、像切歌」；§7 自检加 BGM 能量一条
- `SKILL.md`：version 0.6.11；速查表加「配乐忽高忽低」行；静默片快车道与脚本索引补 `bgm_polish.py`
- 工程 v7（只换音轨，视频流 `-c:v copy` 自 v6）：差一点映射 `0-6:0-6,7:6,8-20:7-19,21-22:72-73`，值班 `0-2:0-2,3-14:7-18,15:73`；成片 −14.0 / −14.2 LUFS，LRA 2.4 / 2.1，TP −1.7 / −1.2；逐小节 1.4 / 1.3 dB 起伏、1.2 / 1.0 dB 跳变、std 0.32 / 0.34；对比图 `out/bgm-v7-before-after.png`

## v0.6.10 — rise 遮罩提前露字修复 + preview --audit（2027-01-01 晚二改）
- 修 `core.js` 的 `rise()`（v4/v5/v6 样例与 template 系引擎）：
  - 旧写法 `translateY((1-eo(p))*110%)` 的 110% 相对「字自身高度」，`.mr` 容器比字高时初始位移不够，镜头开场就露出 10–34% 的字（差一点 S5/S10/S12/S18/S20 共 10 处，最重 S12「白抽了」露 34%）
  - 新写法：按「容器高度 + 16px 余量」用 px 位移；`p<=0` 时 `el.style.visibility='hidden'` 兜底，`p>0` 恢复 visible
- `scripts/preview_film.py` 新增 `--audit`（配 `--shots`）：逐镜起点（a+0.01s）在浏览器里量每个 `.mr` 子元素与遮罩的交叠比例，>2% 即报「未入场先露字」并给修法；旧版报 10 处、修复后 0 处。顺带修了 --audit 里误用变量名覆盖 browser 的 bug
- `references/22-visual-quality.md`：§6 排错表加「遮罩上推的字还没到时间就露一截」；§5.2 加 v6.1 记账；§8.1 预览命令加 `--audit`；§8.2 判据加「audit 无告警」
- `SKILL.md`：version 0.6.10；速查表「渲前 preview」行与脚本索引补 `--audit`
- 工程 v6 两条片重渲（差一点 48.89s 54.2MB / 值班 34.01s 36.6MB），重新 mux、重跑 `qc_film.py` 签核

## v0.6.9 — 渲前预览 + 渲后必抽帧验收（2027-01-01 晚）
- 新增 `scripts/preview_film.py`（**编译期预览**）：直接从 HTML 抽任意时刻静帧（`--shots` 按 `window.__SHOTS` 每镜 72%、`--lead 0.5,0.85` 一镜多张、`--times`、`--every`），拼 3 列 × 640px 联系表；秒级，不渲染整片
- 新增 `scripts/qc_film.py`（**渲后强制抽帧验收**）：mp4 → 按 `--bar+--count`（一镜一小节）/ `--times` / `--fps` / `--shots` 抽帧 → `frames/` 原图 + `sheet_*.jpg`（3 列 × 640px，带 #/时间）+ `report.md`（每帧 p1/p50/p99/对比/均值，GRAY?/DARK? 提示 + 人工签核表）
- `SKILL.md`：version 0.6.9；**铁律第 8 条「渲前预览、渲后必抽帧」**（没抽帧验收 = 未完成；缩略表小于 4×480 不算看过）；速查表加「改完版式先 preview」「渲染完必跑 qc」两行；静默片快车道与脚本索引补两个脚本
- `references/22-visual-quality.md`：
  - §5.0 增「实拍怎么进画面（v6 夜化配方）」：Brightness 0.28–0.34 / Contrast 1.26–1.30 / Color 0.4–0.55 / **multiply 冷色保黑位**（禁用 blend）；CSS filter 归 1
  - §5.2 v6 记账：v5 漏检的三类问题（实拍发灰、落版印章不可见、大字矩形光晕）+ 修法
  - §6 排错表补 6 行（灰雾 / 印章消失 / 矩形光晕 / 主体抢读 / 浅色道具过亮 / 缩略表漏检）
  - §7 自检补 3 条；**新增 §8「渲前预览 + 渲后必抽帧验收」完整流程、判据、闭环、效率账**
- `references/17-visual-assets.md` §2.5 进场处理改为「保黑位」配方（弃 blend）
- 工程：v6 两条成片（实拍夜化 + 修 4 处版式），v5 的 3 类问题复盘写进 README/qa

## v0.6.8 — 实拍优先：能用实拍就用实拍（2027-01-01）
- 新增 `scripts/photo_search.py`（stdlib）：找实拍照片的工具
  - `commons`（默认，免 key）：Wikimedia Commons **REST 搜索**（`w/rest.php/v1/search/page`，绕开 CirrusSearch 的 "too busy"）+ `action=query` 批量取 `imageinfo`；`--category` 走分类；失败自动回退全文搜索
  - `pexels` / `pixabay` / `unsplash`：有 `PEXELS_API_KEY` / `PIXABAY_API_KEY` / `UNSPLASH_ACCESS_KEY` 才启用
  - 默认只留 **CC0 / Public Domain / CC BY**（`--license free`），BY-SA / NC / ND 需 `--license all` 并标红；`--min-width` 默认 1600
  - `--download K --out dir` 下载并自动写 `CREDITS-photos.md` + `photo-manifest.json`（title/author/license/来源页/本地路径）
- `references/17-visual-assets.md` 新增 §2.5「实拍优先」：默认答案就是实拍（实拍能成立：场景真实 + 许可干净 + 构图裁得出字位）；只有主体虚构 / 无可用许可对应物 / 构图无论如何裁都不成立，才退回生成并写理由；进场处理（16:9 裁切 2400×1371、图里调色、CSS 滤镜收到 ~1.0）；`photo_search.py` 速查；v5 落地记录
- `references/13-open-assets.md` §9 第 5 条：场景照片不进 pack、进工程，且实拍优先；`references/22-visual-quality.md` §5.0：底图来源原则 + v5 覆盖统计
- `SKILL.md`：version 0.6.8；速查表加「要底图 / 不要全靠生成」一行；脚本索引加 `photo_search.py`
- 新增 `examples/silent-film/v5/`：实拍版两条成片源 + 10 底图 + `CREDITS-photos.md` + README（与 v4 的差别只有底图与滤镜）
- 工程 `_vertical-samples/v5/`：`chayidian-v5.mp4`（48.89s）与 `zhiban-v5.mp4`（34.01s），39 镜里 17 镜实拍底图、15 镜虚构物生成、7 镜纯纸面；BGM/卡点复用 v4；−14.0 LUFS / TP −2.6 dBFS

## v0.6.7 — 画面品质层：纸感 / 胶片 / 编辑排版（2027-01-01）
- 新增 `references/22-visual-quality.md`：
  - 参考项目硬规范：remotion-cinema-kit（Zero Boxed Cards、调色板、衬线排印参数、mono 相机、真重叠转场）+ video-shotcraft（素材优先、语言从题材生长、一镜一手法、全片整画面冲击 ≤3、确定性渲染、每轮抽帧）
  - 八层叠层配方表（底图 brightness 拉起 → 方向性 scrim → 纸纹 → SVG 颗粒 → 灰尘 → 漏光 → 暗角 → 闪白/震屏）与 6 种 scrim 选法
  - 字体分工表（SerifSC/得意黑锚词、SansSC 正文、Kai 批注、Bebas 数字、Grotesk/Mono 小标）+ 层级三条硬规矩
  - 九种编辑版式 + 暗/纸交替节奏；v4 执行记账；抽帧排错 7 坑；渲前 10 条自检
- 新增 `examples/silent-film/v4/`：`core.css`、`core.js`、`chayidian.html`（23 镜 / 48.89s）、`zhiban.html`（16 镜 / 34.01s）、10 张 2400px 底图、README（怎么跑 / 新片只改三处）
- `scripts/bgm_cut.py`：`add_sfx` 改为依次尝试 `music_synth` / `audio_synth2` 导入，修「No module named audio_synth2」
- `SKILL.md`：version 0.6.7；速查表「画面素材差」行补 22 与 10 条自检，新增「重做静默短片视觉（v4）」行；参考索引加 22
- 工程 `_vertical-samples/v4/`：《差一点》v4（48.89s）与《值班》v4（34.01s）成片 + 封面，−14.0 LUFS / −2.6 dBFS 真峰值

## v0.6.6 — 本地开放素材包（2027-01-01）
- 新增 `assets/pack/`（17.6MB / 149 文件，全 CC0·OFL·ISC，可商用可再分发）：
  - `fonts/` 10 款：得意黑、思源宋体/黑体 Bold 子集（6942 字）、霞鹜文楷子集、Bebas Neue、DM Serif Display、Playfair Display、Space Grotesk、Inter、JetBrains Mono（含 OFL 全文）
  - `textures/` 7 张：ambientCG 纸张 ×3、纸板、暗混凝土、灰尘/划痕叠加层 ×2（1600px JPG）
  - `icons/` 100 个 Lucide SVG（ISC）
  - `sfx/` 32 个 CC0 音效：Kenney Interface 22 个 ogg + CardSounds 10 个 wav
  - `MANIFEST.json`（sha256/bytes/license/source）、`CREDITS.md`、`README.md`（含 @font-face 与叠层用法）
- `references/13-open-assets.md` 新增 §9 本地素材包：四条使用规矩（贴图是叠层不是背景 / 中文字体四分工 / 子集掉字检查 / 不塞非再分发许可素材）
- `SKILL.md`：version 0.6.6；速查表加「画面素材差」一行

## v0.6.5 — 静默片配乐回到参考曲（2027-01-01）
- 纠正：v0.6.4 的静默短片快车道默认走 `music_synth.py` 自编曲 → 被用户提醒「我说的那个背景音乐要求呢？」（「以后就用这个配乐」是长期指令，静默片不是例外）
- 新增 `scripts/bgm_cut.py`：把外部 BGM 按小节**重排成配合画面的结构**（`--map "成片小节:原曲小节"`，跳剪处 4ms 零长度淡接、不漂移；`--sfx/--sfx-scale/--sfx-gain` 叠音效；印出成片逐小节能量作验收）
- 新增 `references/16-beat-sync.md` §16.8：静默片用同一支曲的两条路——**画面 `TIME_SCALE` 缩放对齐 112.907 BPM 网格**（推荐，音乐零拉伸）/ atempo 只限 ±2%；原曲能量结构表 + 两条片的 `--map` 实录 + 验收（drop 小节比前一小节高 ≥4 dB）+「自编曲只补得了结构补不了质感」的教训
- `assets/silent-film/README.md`：起步命令改为「TIME_SCALE + bgm_cut 剪参考曲」为默认，`music_synth.py` 降为「明确规避版权时才用」
- `SKILL.md`：version 0.6.5；快车道行改写；速查表加「静默片配乐不对味」一行；脚本索引加 `bgm_cut.py`
- 工程 `_vertical-samples/`：`ban2.html` / `zhi2.html` 加 `TS`（1.018534 / 0.885683），`bgm_cut.py` + `out/ban_bgm.wav` / `out/zhi_bgm.wav`，v3 成片用参考曲（SFX 设计时间 × TS 叠加、gain 0.5）

## v0.6.4 — 静默短片工具包入库（2027-01-01）
- 新增 `scripts/html_film.py`：单 HTML 帧驱动渲染器（Playwright 逐帧 → ffmpeg，`--audio` 自动 loudnorm −14 LUFS + 立体声、`--crf/--fps/--keep-frames`）
- 新增 `scripts/music_synth.py`：四段原创编曲合成器（build/drop/break/drop2/outro + 假 sidechain + riser + impact + 多抽头混响；`--section` 按小节、`--sfx` 打点）
- 新增 `assets/silent-film/`：`template.html`（时钟钩子 → 锚词 slam → 格阵点亮的 3 镜骨架）+ `README.md`（写静默片的 10 条硬规矩）
- 新增 `examples/silent-film/`：`chayidian-v2.html`（23 镜 / 48s）、`zhiban-v2.html`（14 镜 / 33.6s）两条真实成片源
- `SKILL.md`：version 0.6.4；新增「无旁白静默短片 / 要原创配乐」快车道一行；脚本索引补两行；`21-motion-refs.md` 补 §4.1 可复用件表

## v0.6.3 — 静默短片反 PPT 体检 + 动效项目参考（2027-01-01）
- 新增 `references/21-motion-refs.md`：**「PPT 体检」9 条**（切镜 ≤2.4s、构图轮换、每 3 屏 1 件道具、3 种入场、镜头缩放、≥3 种转场、字体分工、数字里程表、背景呼吸）；opus-motion-library（616 动效/97 转场，点名 20 个 id）、snapcn（73 组件「看起来像软件」）、Remotion 资源表；静默短片镜头模板；两条 v2 的执行记账
- `SKILL.md`：version 0.6.3；速查表加「别像 PPT」一行；索引加 21
- 工程 `_vertical-samples/`：`ban2.html` / `zhi2.html`（23 镜/48s、14 镜/33.6s）；`audio_synth2.py`（四段编曲 + riser + sidechain）；`notes-v2-motion-refs.md`

## v0.6.2 — 节奏带 / 锚词 / 垂直选题（2027-01-01）
- 新增 `references/20-anchor-rhythm-bands.md`：三条节奏带（冥想 1–5 字/秒 · 信息 6–12 · 蒙太奇 18–40）与选题材对应；四幕+回扣与三条硬规则（每 6–10s 换信息、结尾回扣）；**锚词法**（2–4 字、三个标准、开头困境→结尾重定义）＋四个量化动作（第 2 秒视觉焦点 / 14s 半句→17s 砸锚词 / 结尾抛可回答的问题 / 同元素转场）；六叙事原型；标题 10 式与金句模板；**垂直选题三判据**（身份/处境/黑话）；模型味四来源；静默知识电影口径；观众视角 12 项自评
- `SKILL.md`：version 0.6.2、速查表加「选题太大众 / 想改静默叙事」一行、参考索引加 20
- 工程 `chinese-education/research/`：`vibe-landscape-2027.md`（7 条爆款拆解+7 个账号）、`self-review-as-viewer.md`（观众视角自评 2.9/5，14 格卡片+3 个最痛差距）、`vertical-topics.md`（8 个垂直选题）
- 新增 `_vertical-samples/`：两条 60s 静默样片《差一点》（抽卡玩家）《值班》（规培医生）——无旁白、无字幕带、锚词+视觉母题、原创合成 BGM（115/100 BPM，drop 精确 17s/16s），帧驱动单 HTML + Playwright 逐帧渲染

## v0.6.1 — GitHub / npm 检索 + npm `vibe-knowledge-video` 吸收（2027-01-01）
- 新增 `references/19-npm-skill-absorption.md`：四路检索证据（GitHub API / npm Registry / 18500 条 `dsh-plugin-catalog` / `dsh-plugin-updates`），确认 `vibe-video-generator V7.5` 公开渠道查无同名；记录 npm `vibe-knowledge-video@1.0.0` 的 7 条纪律吸收与 3 条不采纳边界
- `beat_grid.py` 输出加 `source_sha256`；`check_project.py` N5 加 `_audio_fingerprint_check`，源音频换了直接 FAIL「必须重跑 beat_grid → bgm_bed → build_timeline」，杜绝新曲配旧卡点
- `storyboard_lint.py` 加首句钩子 >10 汉字 WARN（cps=5 → 2 秒阅读预算）
- `16-beat-sync.md §16.5` 补 120 BPM 脉冲 12 秒 = 24 拍（误差 ≤1 帧）自测基准、无配音分镜的全局最优吸附对照；`06-motion.md §3.5–3.6` 补首句 2 秒建冲突、主动作单调 vs 环境呼吸


## v0.6.0 — 吸收 dsh-lovideo 的制作纪律（2026-12-31）
- 新增 `scripts/storyboard_lint.py`：分镜硬校验（出静帧前）——一句口播 ≤60 字符且 ≥8 汉字、一镜 ≤6 句、屏幕文字 ≤14 字且每段 ≤4 条、口播总字数 ≤ 目标片长×3.5×1.15、`style-spec.md` 要有 ≥60 字「画面设定」段、shots 覆盖；FAIL 先改分镜
- 新增 `scripts/motion_sync.py`：**画面-旁白同步率**（lovideo `quality.js` 口径）——5fps / 长边 160 灰度 / 像素差 >8 / 面积 >0.05% 算动；句内动步 <25% 判静止句；静止句时长 ≥ 本段旁白 1/3 退回；逐段或整片跑
- 新增 `references/18-lovideo-absorption.md`：插件吸收笔记——分镜硬校验、文字停留公式（1.5s + 0.22s/汉字）、字号 3.5%H、画面跟着旁白动、联系表 6/9 帧 + 10 条缺陷、铺满围栏、多画幅（16:9/9:16/3:4）、风格包协议、参考片蒸馏七件事 + 8×6 像素特征、改片指令表
- 更新：`06-motion.md`（§3.5 文字停留与字号、§3.6 静止句、§5 联系表口径、§7 N5 加 motion_sync）、`05-storyboard.md`（§5.1 分镜硬校验）、`11-pitfalls.md`（§2.18 静止句、§2.19 字来不及读/太小/换画幅）、`SKILL.md`（version 0.6.0、速查、N5 门、脚本表、索引）、`PIPELINE.md`
- 参考工程 chinese-education 实测：`storyboard_lint` FAIL 0 / WARN 4；`motion_sync` 26 段抓出 2 段静止句（seg-008「囚徒困境」17%、seg-015 四象限 24%/9%）→ 已补持续低幅运动并重渲


## v0.5.2 — 配图扩到 11 张 + 全局相机加强
- `references/17-visual-assets.md` 补「亮暗叙事」与「人/物叠图约定」：底图只出环境，人物剪影/点阵由代码画在环境里，且不越 y=868 安全线
- 全局相机：`stage.js` 推拉 4.5% → 6.5%，加横移 ±8px；底图段再叠内部缓推 1.05→1.15
- 参考工程 chinese-education 落位 11 张底图 / 14 段，`layout_audit --sweep` 0 条


## v0.5.1 — 2026-12-31

### 新增
- `references/17-visual-assets.md`：**配图与真实素材**——拆解「Vibe 知识大赏」系三个开源项目（vibe-knowledge / vibe-knowledge-video / vibe-knowledge-film）的配图规范后沉淀：
  - 何时用图：只补「代码画不好的写实时代场景 / 情绪锚点 / 首尾呼应」，讲解/数据/机制仍用代码；一集 4–7 张。
  - 图源授权分层：本机生图（主力）> 公有领域/CC0 > CC-BY（须署名）> Unsplash/Pexels License；禁新闻社图/影视截图/带水印图；**生成图不得冒充实证**。
  - 生图提示词规范：风格后缀六件事（题材氛围/色板 hex/负面清单无文字/只剪影背影/下四分之一留空/16:9）+ 六条规则（一图一场景、不画文字、不画脸、首尾同场景两时刻、先出 1 张再批量、文件名先定）+ 到货总览检查。
  - 落地手法：全屏底图（四周多留 60px 给推近）+ 压暗层（文字侧 .88–.96）+ `scale 1.04→1.12` 缓推 + `brightness` 做亮度叙事（历史场景先亮后暗）+ 卡片用 `.card-dark` 而非 `.paper`。
  - 验收三问 + 常见坑表。
- `SKILL.md`：流程新增 6a 配图步骤；阶段索引加 17。

### 修改
- 《中国式教育》一集：5 段改为「全屏底图 + 代码叠加」（seg-001 深夜书桌 / seg-005 教室 / seg-009 1970s 讲堂 / seg-019 夜晚补习班 / seg-026 清晨空桌呼应开场），全片去掉右上角「AI 辅助制作」角标（封面同）。

## v0.5.0 — 2026-12-31

### 新增
- **卡点链路（外部 BGM 驱动剪辑）**：`scripts/beat_grid.py`（测 BPM/拍点/小节线/逐小节能量）→ `scripts/bgm_bed.py`（按小节线铺床，t=0 对齐 `--start-bar`，小节对齐循环 + 1 小节等功率交叠）→ `build_timeline.py --quantize`（段首/章首吸小节线、句首吸 1/8 音符，只往后推；产出 `out/beat-sync.json`）→ `synth_audio.py` 音效 cue 自动吸 1/8 网格（`VV_SFX_ONLY=1` 可跳过自制编曲）。
- `check_project.py` N5：开了 `beat_bpm/quantize` 即必查 `out/beat-sync.json`（切点全在小节线上）+ `audio/beatgrid.json` + `audio/bgm.wav`。
- `references/16-beat-sync.md`：参考片实测（127s / 112.91 BPM / 40 次硬切 27 次落 1/8 网格 / 切点集中固定相位 R=0.71）、6 条可抄的优点（问题句小节、2 个现场小测、片尾二选一 CTA、单一世界单色语法、仪表盘小标注、配乐推进剧情）、量化规则表、逐小节能量排情绪、验收、默认曲目与版权。
- `make_ass.py --hl-words`：字幕关键词上色（数字自动标金 `#FFB454`、概念词标红 `#E2563F`）——参考片字幕的强调语法。
- `build_timeline.py --quantize` 支持 `beat_pre_bars`（句前整小节静默 → 现场小测卡）与 `beat_tail_bars`；`references/16-beat-sync.md §16.7` 写清场景写法与坑（静默期底层元素要 opacity:0）。
- `references/11-pitfalls.md §2.17`：卡点四坑（量化负时长、音效未吸附、BGM 原点不一致/整数 BPM 漂移、循环点跨段落）；`14 §7` 第 9c 行；`07 §2.0` 指向 16。

### 修改
- 实测（《中国式教育》237.1s → 250.8s / 118 小节 / 7525 帧）：切点 26/26 落小节线，字幕全部落 1/8 音符，音效落点吸附；0.5s 密集排版体检 0 条。


## v0.4.3 — 2026-12-31

### 新增
- `references/07-finish.md §2.0`：先选曲再制作——华语知识区/社会观察/教育类热门片的真实配乐来源表（钢琴留白、纪录片弦乐、Einaudi/Ólafur 型推进、坂本龙一/久石让型沉重段、Varqa Buehrer《高考》型教育题材、预告片弦乐），以及授权分层（Epidemic/Artlist 订阅、Scott Buckley/Kevin MacLeod CC-BY、耳聆网/爱给网）与决策建议。

## v0.4.2 — 2026-12-31

### 新增
- `scripts/scene_lint.py`：渲染前的**场景静态 lint**（秒级，无需浏览器）——`RESERVED_ID`（撞 `grid`/`bg`/`scene`/`chrome-*` 等舞台保留 id）、`DUP_ID`、`ABS_MISSING`（写了 `left/top` 但无 `position:absolute`，如 `pill` 漏 `abs`；已识别场景/theme 自带 `position` 的类避免误报）、`DATA_IN_XFORM`、`SMALL_FONT`（<28px）、`CROSSFADE?`（同 progress 同时淡出淡入）、`MISSING_TARGET`（querySelector 找不到 id）、`CHROME_FALLBACK`（`stage.js` 章节条区间命中）。
- `check_project.py`：N4/N5 自动跑 `scene_lint`（有场景即检查，0 FAIL 才过）；N3 的 style-spec 必查新增「安全区」；**N5 必查 `out/layout-audit-sweep.json` 存在且为 0 条**（渲染前几何关）。`layout_audit.py` 退出码改为「任何类型有问题即 1」（原来 SMALL/EDGE 不影响退出码）。
- 文档：`references/06-motion.md §3.4`（写场景 7 条硬约定 + 命令）、`references/11-pitfalls.md §2.16`（三道闸门：静态 lint → sweep 0.5 → 门禁复验；事故复盘口径）、`references/14 §7` 第 9b 行、`PIPELINE.md` 命令、`SKILL.md` 路由/流程/脚本表。

### 修改
- 理念：**体检是兜底，不是流程**——能静态判定的一律前移到 `scene_lint`；只有几何/时间类（碰撞、越界）留给 `layout_audit`。本集教训（124 条体检、`id="grid"`、`.pill` 漏 `abs`、章节条跳章）全部已变成「写场景时就拦」的规则。


## v0.4.1 — 2026-12-31

### 新增
- `references/11-pitfalls.md` §2.14：章节标头在章间停顿（`pause_chapter_ms`）里因 `findIndex` 区间未命中而跳到最后一章；改用「上一个已开始的章」的写法与验收办法。
- `references/11-pitfalls.md` §2.15：场景 id 撞舞台 id（`grid`/`bg`/`scene`…）导致样式错位；`.pill` 等 inline-flex 元素绝对定位必须带 `abs` 类。

### 修改
- 实测（237s「中国式教育」新分集，26 段 7113 帧）：0.5s 密集排版体检从 124 条清到 0 条；film_gate GREEN（motion_share 0.656 / worst30 0.484 / blank 0.0s / 蓝紫 0.0）；响度 −14.1 LUFS / TP −1.3 dBFS / LRA 2.5；发现并修复章尾段章节条跳章（重渲 5 段）。

## v0.4.0 — 2026-12-31

### 新增
- `references/15-explanation-design.md`：讲解设计（配图 vs 讲解、六种画法、什么时候不画、找形象六问、每镜三问、分镜表 method/screen/note、口播片适配、量化预算、看图改图表）。蒸馏自 vibe-knowledge-film（MIT），对照 20+ 同类 skill。
- `scripts/film_gate.py`：反 PPT 门禁（只读 mp4，numpy+ffmpeg）。门禁 `fast_ratio` / `blank_run_s` / `blue_purple_share`（阈值来自 huashu-art-motion 13 支标定片）；`--profile explainer` 用本片 + 翻页负控重标（`motion_share` 0.25/0.40、`worst30_motion_share` 0.10/0.20）；`--allow-blue-purple` 豁免、`--json`、`--no-gates`。
- `scripts/layout_audit.py --sweep SEC`：密集采样（0.5s），抓交叉淡变中途叠字。
- `references/11-pitfalls.md` §2.13：旧块淡出与新块淡入同时开始 → 0.3s 交叉叠字；先 out 再 in 的修法与 `--sweep 0.5` 验收。

### 修改
- `references/13-open-assets.md` §2.2–2.4：扩搜 2026-12 生态（794 仓库索引、16 skill 实测；新增讲解/知识片、动效/宣传、平台/索引三表 40+ 条）。
- `references/10-resources.md` §1.3：扩搜选型结论（vibe-knowledge-film / huashu-art-motion / anything2explainer / explainroo / OpenMontage / awesome 实测）。
- `references/14-camera-craft.md` §7 验收表加第 10 行（film_gate）；`SKILL.md`（0.4.0：路由两行、N5/N6 命令、脚本与文档索引）、`PIPELINE.md`（film_gate / sweep 命令）、`README.md`。
- 实测（208s 工程 v1.6）：`--sweep 0.5` 抓到 seg-007/011/015/018/021 交叉叠字并修复；film_gate explainer 档运动门禁通过、蓝紫底 1.0 红灯（记为用户待定风格项）。

## v0.3.2 — 2026-12-30

### 新增
- `scripts/layout_audit.py`：程序化排版体检（Playwright + Range 墨迹盒 + overflow 裁剪；含相机层实际坐标）。检查 SUBBAND（>868 字幕带，两行字幕上沿 ≈870）、OVERLAP（>25% 小盒）、SMALL（<28px）、EDGE（<56px）、BLOCK（有描边/实色底主体块下沿越界）；`--seg` 局部、`--json` 落盘、有问题退出码 1。
- `references/11-pitfalls.md` §2.10：`data-in` 与 inline `transform: scale()` 冲突（舞台每帧覆盖 transform → 缩放丢失 / 入场位移被 update 覆盖），定位/入场/缩放三层分离修法。
- `references/11-pitfalls.md` §2.11：字幕带按两行算（y≥870）+ 用排版体检代替肉眼抽帧；常见修法四条。
- `references/11-pitfalls.md` §2.12：标注线动画与淡出同时发生 → 线等于没画（在「被划对象」那一句里画完并停留 ≥1s；验收抽该句结束前 0.3s 的帧）。

### 修改
- `references/14-camera-craft.md` §7 验收表加第 9 行（排版体检退出码 0）；`SKILL.md`（0.3.2，路由/脚本表/N5 命令；version→0.3.2）、`PIPELINE.md`、`README.md`。
- `scripts/qa_frames.py`：`--expect` 时长在 ±1s 容差内不再记 WARN（原来容差内也会塞一条 duration 警告，让报告看起来不干净）。
- 实测（208s 工程 v1.5）：体检初测 13 段压字幕带或字号<28、2 段缩放被吞（seg-011 手机 300×600 原大、seg-020 老虎机 1.0×）；修完二次体检 0 条（SUBBAND/OVERLAP/SMALL/EDGE/BLOCK）。

## v0.3.1 — 2026-12-30

### 新增
- `scripts/synth_audio.py`：自制配乐/音效合成模板（numpy/scipy，零外部素材）——六种章节编曲型（night / lab / groove / build / drive / resolve）、旋律动机表、12 种乐器/鼓组合成（加性带限锯齿 pad、FM 电钢、马林巴、双振荡器主奏、bell、kick/snare/clap/hat/shaker/rim/tom）、合成 IR 混响、附点八分乒乓延迟、kick 侧链泵感、riser/impact/黑胶底噪；分轨按参考段 RMS 定标，输出自归一 −19.0 LUFS。
- `references/07-finish.md` §2.1「自制配乐：章节叙事编曲」：六型对照表、写作规则（和声服务叙事 / 每章记忆点 / 按章首重新起拍 / 延伸填章间空隙 / riser+impact 分工）、混音链路参数、5 条无耳朵自检（LRA≥4、分章 RMS 阶梯、章界 0.3s 窗无深谷、频段分布、L/R 相关 0.6–0.8）。
- `references/11-pitfalls.md` §4.3：配乐像循环 BGM（LRA 1.3）的识别与三个易漏点。

### 修改
- `scripts/build_final.py`：配乐在侧链前先线性归一到 −19 LUFS（与 07 文档一致；实测 208s 成片：bgm −19.0 / 侧链后 −22.1 / 成片 −14.0 LUFS / 真峰 −1.2 dBFS）。
- `SKILL.md`（0.3.1，路由与脚本索引）、`PIPELINE.md`（synth_audio 命令）、`README.md`、`references/13-open-assets.md`（指向模板）。

## v0.3.0 — 2026-12-29

### 新增
- `references/14-camera-craft.md`：镜头与动效工艺（反 PPT）——四病根、七层镜头模型、G1 极缓推拉相机 / G3 让位 / G5 线稿示意、六式转场（推穿/甩镜/过曝/黑震/后拉/粒子）、排版预算 12 条 + 版式轮换、动效 token、字幕素排、hyperframes 舞台落地代码（相机 + 质感层 8 条）与验收 8 项。方法对标 video-talkcraft（PolyForm Noncommercial：只学方法不抄代码）与 video-shotcraft（Apache-2.0）。
- `references/13-open-assets.md`：开源素材库与工具全景——引擎/动效库、同类视频 Agent Skill 与组件库（含 GitHub 星标快照）、图标/字体/音效/配乐/语音/实拍/纹理/3D、许可红线速查与接入流程。
- `scripts/fetch_assets.py`：零依赖素材助手（`list` / `search` / `icon`），Iconify 图标 SVG 下载 + `CREDITS.md` 自动写许可与来源。
- 成片视觉 v2（208s 工程）：相机层（段间 push/pull 交替、切点 scale 连续、首尾 zoom+blur 承接）、质感层（多层渐变底/三光斑/网格/顶光锥/噪点/暗角/玻璃卡/金属发光主体/字影）、开场角色重绘、seg-004 重排。
- 修复：seg-002 红线改按 **canvas 字形墨迹盒**（`actualBoundingBox*` + 字体 ascent/descent）定位，不再压字脚或划进「？」；seg-003 手机缩放/位移导致与说明文字、字幕带重叠。

### 文档联动
- `references/06-motion.md`（相机/转场/质感层/规则）、`references/05-storyboard.md`（版式轮换/相机与转场行）、`references/11-pitfalls.md`（§2.8 PPT 味、§2.9 行盒 vs 墨迹盒、§2.10 缩放后重叠）、`references/10-resources.md`（§1.2 新发现项目 + 13/14 指引）、`references/PIPELINE.md`（fetch_assets 命令）、`SKILL.md` / `README.md`。

## v0.2.1 — 2026-12-29

### 修复
- 场景里的「划线/圈选/箭头」等标注图形禁止写死像素：开场「没自制力？」的红线原用 `left:186px;top:74px;width:430` + 写死 `d`，实际偏右上、切字脚并划到问号上。改为 `init()` 按目标 span 的 `offsetLeft/Top/Width/Height` 计算 SVG 位置、`viewBox` 与曲线（`references/11-pitfalls.md` §2.7 附代码与验收法）。

### 新增
- `references/12-benchmark.md`：6 条头部知识视频（Kurzgesagt / 小Lin说 / 王阿华 / 歌白说 / 溪子心理 / 行者道荣）同口径实测：切点/分 6.6–36.2、镜头中位 1.6–7.6s、响度 −13.6 ~ −22.1 LUFS、停顿 0.5–1.8%；沉淀「开场 15 秒三拍」「段长 6–12s + 每 10s ≥2 次可读变化」「字幕 54–64px/≤16 字」「−14±1 LUFS」「停顿 0.5–2%」「每 15–25s 知识锚点图形」等规则与 N5/N6 自查表；并与本技能 208s 成片（21 段中位 10.4s、−14.0 LUFS/−1.5 dBTP、停顿 0.3%）逐项对照。
- `scripts/bench_scan.py`：对标基准扫描（ffprobe / scene 切点 / 镜头分位 / ebur128 / silencedetect + 前 12s hook 与全片联系表，输出 `bench-stats.json`）。

### 文档补强
- `references/05-storyboard.md`：开场 15 秒三拍、段长 6–12s、知识锚点图形间隔 ≤25s。
- `references/06-motion.md`：§3.1 加「标注线按实测盒定位」；新增 §3.2「节奏密度（对标基准）」。
- `references/04-voice.md`：加全片停顿占比 0.5–2% 与口径。
- `references/07-finish.md`：加响度参照区间与 `bench_scan.py` 成片对标命令。
- `SKILL.md` / `README.md` / `PIPELINE.md`：路由表、阶段索引、脚本索引、命令参考与版本号（0.2.1）。

## v0.2.0 — 2026-12-29

按一次完整长片实战（208s / 6 章 / 53 句 / 21 段，hyperframes 自建 HTML 舞台，无 DeepSeek Key）回收的修复与补强。

### 新增
- `references/11-pitfalls.md`：实战踩坑手册（环境、字幕安全区、空窗、残影、巨型字符块、防 freeze 环境动效、响度链路、成片 4s 复检）。
- `scripts/tts_edge.py`：edge-tts 句级配音（`text_hash` 幂等 + WordBoundary 字级时间）。
- `scripts/make_ass.py`：`timeline.json` → 烧录用 `out/captions.ass`（1080p 安全边距，标点断行，按分辨率缩放）。
- `scripts/build_final.py`：分段直拼 + 旁白/配乐/音效混音（压缩 → 两遍 loudnorm → 侧链 → 限幅）+ 烧字幕 + 成片编码，`--draft` 出 720p 审阅版。

### 修复
- `vvcommon.ffmpeg_bin()`：自动挑选带 libx264 的 ffmpeg（`VV_FFMPEG` → PATH → imageio-ffmpeg）；`build_timeline.py`、`qa_frames.py`、`ref_extract.py`、`ds.py` 全部改用它（此前系统 ffmpeg 无 libx264 时拼接/成片直接失败）。
- `check_project.py --doctor`：新增 libx264 编码器检查与 edge-tts 可用性检查。
- `references/04-voice.md`：补充 `tts_edge.py` 用法与解释器坑。
- `references/05-storyboard.md`：写明字幕安全区（1080p 字幕占 y 870–1030，场景内容下沿 ≤ 840）。
- `references/06-motion.md`：新增「画面安全区与防冻结」（安全区、环境动效、无缝循环、SVG 图标、残影、片尾卡 2s）与成片复检步骤；补收尾命令。
- `references/07-finish.md`：写入实测混音链路（-14.0 LUFS / 真峰 -1.5 dBTP）与收尾脚本。
- `references/10-resources.md`：增补 2026 年相邻 skill 项目（awesome-claude-video-skills、brief2mp4、explainer-video-skills、video-spec-builder、animated-explainer-skills、guizang-product-video-skill 等）与可借鉴做法。
- `references/PIPELINE.md`：命令参考与排障表补充新脚本与常见坑。
- `SKILL.md` / `README.md`：路由表、脚本索引、版本号更新。

## v0.1.0 — 2026-12-28
- 初始开源：六节点门禁流水线、参考片拆解、抽帧 QA、分段渲染与影响面分析脚本；DeepSeek 适配（路由、前缀缓存、JSON、TTS 批量、视觉/ASR）。
