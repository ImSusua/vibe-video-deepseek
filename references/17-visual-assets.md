# 17 · 配图与真实素材：生图、公开图片、怎么融进画面

> 读完能得到什么：**什么时候该用图、图从哪来（授权不踩雷）、提示词怎么写、图进画面怎么处理才不土**。
> 配套：`13-open-assets.md`（工具/图标）、`06-motion.md`（动效）、`08-compliance.md`（合规）、`15-explanation-design.md`（讲解设计）。
> 来源：拆解头部「Vibe 知识大赏」系作品（vibe-knowledge / vibe-knowledge-video / vibe-knowledge-film）的配图规范 + 本 skill 2026-12-31 在《中国式教育》一集的实拍验证。

---

## 1. 先想清楚：图是来补什么的

头部作品的共识（vibe-knowledge 官方口径）：

- **基础档 0 积分**：画面全部由代码画（SVG 分层插画、粒子、数据组件）。
- **增强档才用图**：只把**代码画不好的镜头**交给生图——「写实的时代场景」「最需要被记住的 1–3 个时刻」。
- **配图不是讲解**（vibe-knowledge-film 的反面教材《折叠》）：一屏星点连成的折线换给任何文案都成立，那是配图不是讲解。

所以本 skill 的硬规矩：

| 用途 | 用不用图 | 例子 |
|---|---|---|
| 讲解机制、数据、对比、流程 | **不用图**，代码画 | 四象限、收益矩阵、柱状图、计时器 |
| 写实时代场景 / 情绪锚点 | **用图**（全屏底图） | 深夜书桌、1970s 讲堂、夜晚补习班 |
| 观众处境（开头 / 结尾呼应） | **用图**（同一场景两个时刻） | 深夜书桌 ↔ 清晨空桌 |
| 提问、命名、结论、引文 | **不配新图** | 「空心病」「囚徒困境」上字 |
| 实证（截图、文件、报道） | **真截图**，不用生成图冒充 | 政策原文、论文页 |

**一集 4–7 张就够**（3–4 分钟的片子），不要每段都换图——图多了会变成 PPT 换背景。

---

## 2. 图源与授权分层

| 来源 | 能不能用 | 必须做什么 |
|---|---|---|
| **本机生图**（WorkBuddy `ImageGen` 等） | 能，无版权风险 | 风格后缀统一（§3）、无文字无脸、文件名先定 |
| **公有领域 / CC0**（Wikimedia Commons 的 PD、Openverse 的 `license=cc0,pdm`） | 能 | 记下 来源页 + 作者 + 许可，片尾来源条写清 |
| **CC-BY / CC-BY-SA** | 能，但**必须署名** | 片尾来源条 + 发布文案写「图：作者 / 许可」 |
| **Unsplash License / Pexels License** | 能（免费商用，不强制署名） | 仍建议记来源，避免二次分发争议 |
| **新闻社图（新华社等）、影视截图、商业图库预览图、带水印图** | **不能** | 换图或换生成 |
| **生成图冒充「实证照片」** | **不能** | 生成图只做氛围/场景，不做「这是真实发生过的证据」 |

**授权记录**：下载即写进 `research/image-sources.md`（文件名 / 来源 URL / 作者 / 许可 / 用在哪段），片尾来源条从这份文件生成。

> 2027-01-01 实测更新：Openverse / Pexels / Pixabay / Unsplash 的网页与匿名 API 在沙箱里被 Cloudflare 拦或超时，**但 Wikimedia Commons 走 `w/rest.php/v1/search/page`（REST 搜索）+ `action=query` 取 imageinfo 是通的**——用 `scripts/photo_search.py` 即可匿名搜、看许可、下载、自动登记。规则见 §2.5。

---

## 2.5 实拍优先：能用实拍就用实拍（2027-01-01 起硬规矩）

> 复盘：v4 两条静默片的 10 张底图全是 AI 生成，被用户点名「不一定全用图片生成啊，先去网络中搜索图片」，随后又纠正「不是先搜实拍再生成，我是说**尽量能用实拍就用实拍**」。
> 真拍的质感（皮肤、布料、荧光灯、走廊反光）是生成图最容易露怯的地方。**默认答案就是实拍**：实拍能成立（场景真实 + 许可干净 + 构图裁得出字位）就用实拍；只有实拍真的不可得，才退回生成，并在清单里写明理由。

**默认走实拍，生成是例外（不要理解成「先搜一遍、然后还是生成」）**

1. **找实拍**：`python3 scripts/photo_search.py "<英文检索式>" -n 12`（默认 Wikimedia Commons，免 key；有 key 才走 Pexels/Pixabay/Unsplash）。
2. **筛**：看 `--download K` 下来的联系表，按「构图留不留得出字的位置 / 分辨率 ≥1600 / 许可干净」三条挑；不够再换词（题材 + 场景 + 光线，如 `hospital corridor night`、`woman bed phone morning`）。
3. **实拍不可得才生成**：三条硬理由之一才允许——① 主体是虚构的（游戏卡面/概率公示 UI/金卡/排班表）；② 图库没有可用许可的对应物；③ 实拍构图无论怎么裁都成立不了。生成图要写进清单并注明理由。

**哪些用实拍 / 哪些才允许生成**

| 镜头类型 | 先搜 | 例子（v5 实测） |
|---|---|---|
| 真实场所（走廊、病房、值班室、教室、街道） | ✅ 搜 | `hospital corridor` → CC0 医院走廊；`hospital room` → CC0 手术室全景 |
| 真实人物动作（床上刷手机、穿白大褂、通勤） | ✅ 搜 | `woman bed phone` → CC BY 2.0 床上手机（裁切去脸 + 夜间调色） |
| 真实自然/天光（清晨、雨、窗外） | ✅ 搜 | `dawn`、`window hospital` |
| 虚构界面 / 游戏 UI（抽卡十连、概率公示、排班表） | ❌ 生成 | `pull-cards` `pull-screen` `ward-roster` |
| 虚构物件（金卡、特定徽章） | ❌ 生成 | `pull-gold` |
| 需要精确构图（左边必须空出 45% 放 372px 大字） | 搜到的图可裁则可，否则生成 | 生成图按「左暗右亮」出 |

**`scripts/photo_search.py`（找实拍的工具，免 key）**

```bash
python3 scripts/photo_search.py --example                       # 8 组常用检索式
python3 scripts/photo_search.py "hospital corridor" -n 8        # 只列：标题 / 尺寸 / 许可 / 作者 / 来源页
python3 scripts/photo_search.py "corridor" --category "Hospital corridors" -n 8   # 走分类更准
python3 scripts/photo_search.py "hospital room" -n 8 --download 3 --out assets/real
# 结果自动写 assets/real/CREDITS-photos.md + photo-manifest.json（title/author/license/url/本地路径）
# Pexels / Pixabay / Unsplash 需环境变量：PEXELS_API_KEY / PIXABAY_API_KEY / UNSPLASH_ACCESS_KEY
```

- 许可默认只留 **CC0 / Public Domain / CC BY**（`--license free`）；`BY-SA / NC / ND` 需显式 `--license all`，BY-SA 会让衍生帧同许可，商用片**别碰**。Pexels/Unsplash 可用但**不可再分发原图**（不要塞进 `assets/pack/`，只进工程并登记）。
- 下载默认拿 2000px 缩略（Commons `iiurlwidth`），够 1080p 底图；要更大改 `imageinfo` 里的 `url` 原图。
- 用之前先过「许可 + 脸」：人物正脸要么裁掉要么只当远景；CC BY 必须署名（写进 `CREDITS-photos.md`，发布文案照抄）。

**进场处理（真照片 → 画面底图）**

1. 统一裁成 16:9 → 2400×1371（PIL `crop + resize LANCZOS`），焦点按镜头定（文字放左 → 主体放右 55%）。
2. **在图片里先调到位（要保黑位）**：`Brightness 0.28–0.34` → `Contrast 1.26–1.30` → `Color 0.40–0.55` → `ImageChops.multiply(图, 冷色 (140,170,215))`。**不要用 `Image.blend(图, 冷色, 0.24)` 混色**——它把黑位抬到 ~(10,18,30)，加上 scrim/纸纹/灰尘后整屏发灰（v5 的教训，v6 全返工）。日景可保留但降饱和；图里调完，CSS `filter` 回到 1，scrim 只负责压出文字位。
   另：夜景底图上的「亮色道具」（排班表、白大褂）要再压（`#p1{filter:brightness(.62) saturate(.8)}`）或换图；有患者脸/正脸人像整张弃用。
3. 每张仍走 v4 的八层叠层（scrim → 纸纹 → 颗粒 → 灰尘 → 漏光 → 暗角）——真照片同样需要 scrim 压出字位。

**落地记录（v5《差一点》《值班》，2027-01-01）**

- 6 张实拍替换了 v4 的 10 张生成图：床上手机（夜景/晨景两版）、医院走廊、手术室（当值班室）、白大褂（裁去脸）、病床与护士。
- 覆盖：39 镜里 **17 镜用实拍底图**（差一点 S0/S13/S19/S21/S22；值班 S0/S2/S3/S5/S6/S7/S10/S11/S12/S13/S14/S15），15 镜仍是生成（全是虚构物：抽卡卡面、概率公示屏幕、金卡、排班表），7 镜为纯纸面/纯字。
- 登记：`v5/CREDITS-photos.md`（6 条 title/author/license/来源页/改动说明 + 4 条「为什么只能生成」+ 7 张看过没用的备选）；CC BY 2.0 三张的署名写法也写在里面。
- 卡点未动（BGM 与时间轴原样复用 v4 的 `ban_bgm.wav` / `zhi_bgm.wav`），只换底图与滤镜。

---

## 3. 生图提示词规范（全片一套「风格后缀」）

提示词 = **场景描述 + 风格后缀**。风格后缀只写一次、全片复用，包含六件事：

1. **题材氛围**：与视觉世界一致（本 skill 的纸感暗场：「Moody editorial illustration」）。
2. **色板**：给出 hex 与主光方向——`charcoal black, cream paper (#F4E9D6), muted amber (#FFB454), one burnt-orange accent (#E2563F)`，单光源。
3. **负面清单**：`No text, no letters, no numbers, no logos, no watermarks`——AI 生成的文字几乎必错，**所有字由代码排版**。
4. **人物限制**：`no visible faces (people shown only as silhouettes or from behind)`——不露脸，不出名人肖像。
5. **留空**：`keep the lower quarter dark and uncluttered for captions`——下方四分之一留给字幕。
6. **画幅**：`cinematic 16:9 widescreen`。

**六条规则**：

1. 一张图对应一个场景：写清时代、地点、光源、主要物件、哪块留空。
2. 不画文字：书、黑板、纸只出空白面。
3. 不画脸：剪影、背影、或只画房间和物件。
4. 首尾呼应：开头结尾用同一场景的不同时刻（深夜书桌 ↔ 清晨书桌），提示词写明「same desk as a night study scene」。
5. 先出 1 张确认，再批量；以第一张为参考图，后续加「与参考图风格一致」。
6. 文件名先定后画（`desk-night.png` / `morning-desk.png`），代码引用不出错。

**到货检查**（拼一张总览）：同色温同质感？留空区真的空？有没有偷偷长出字？人物有没有露脸？

---

## 4. 图进画面：全屏底图 + 代码叠加（本 skill 的落法）

**不要**把图当小卡片贴在版式里（会像 PPT 配图）。**要**让图占满 1920×1080，文字和图表浮在压暗层上。

### 4.1 结构（照抄）

```html
<!-- 底图：四周各多留 60px 给推近 -->
<div class="abs" id="photo" style="left:-60px;top:-40px;width:2040px;height:1160px;transform-origin:56% 50%;">
  <img src="../assets/gen/desk-night.png" style="width:100%;height:100%;object-fit:cover;display:block;">
</div>
<!-- 压暗层：文字在哪侧，哪侧压到 .88–.96 -->
<div class="abs" id="shade" style="left:0;top:0;width:1920px;height:1080px;
  background:linear-gradient(90deg, rgba(8,6,4,.94) 0%, rgba(8,6,4,.78) 34%, rgba(8,6,4,.34) 58%, rgba(8,6,4,.55) 100%);"></div>
<!-- 之后才是代码画的字、卡、图 -->
```

### 4.2 镜头（每段都要有）

```js
const k = U.p(t, 0, U.dur());
const sc = 1.05 + 0.10 * k;                       // 缓推 5%–10%
photo.style.transform = `translate(${-20*k}px, ${-8*k}px) scale(${sc})`;
photo.style.filter = 'brightness(' + (1 - 0.42 * dim) + ')';   // 亮度也能叙事
```

- `transform-origin` 对准主体（人/桌子），推近时主体不跑出画。
- 平移 10–26px 就够；不要摇摆。
- **亮度叙事**：历史场景开场亮（让观众看清是什么），开始讲道理时压暗 0.4–0.6，让卡片浮上来（seg-009 实测）。
- 亮图（阳光、讲堂）记得 `brightness(0.7)` 统一到全片暗调。

### 4.3 字和卡仍在代码里

- 图片只出**场景**，数字、标签、论文卡、柱状图仍用代码画——可改、可翻译、可卡点。
- 卡片用 `.card-dark`（半透明深色）而不是 `.paper`：纸卡压在图上是两层亮块，会脏。
- 每段最多 1 张图；同一张图全片最多用两次（且两次要有意义，如开头/结尾）。
- 文字压在图上必须满足对比度：压暗层 .85 以上，或文字自带 `text-shadow`。

### 4.4 验收（静帧三问）

1. 遮住字幕，这张图**认得出是什么场景**吗？
2. 底部字幕区干净吗（有没有亮块/人脸/高光）？
3. 全片几张贴图放一起，色温、质感、颗粒**像一套**吗？

---

## 5. 一集配图清单（模板）

| 文件 | 用在哪 | 内容 |
|---|---|---|
| `desk-night.png` | 开场 | 观众处境：深夜书桌、台灯、孩子背影 |
| `exam-hall-1970s.png` | 历史锚点 | 1970s 教室考场 |
| `lecture-hall-1970s.png` | 理论出场 | 1970s 讲堂、黑板、教授背影 |
| `tutoring-night.png` | 代价章 | 夜晚补习班、满座、低头 |
| `morning-desk.png` | 片尾呼应 | 同一张书桌的清晨，空椅子、阳光 |
| `cover-bg.png` | 封面 | 另出 3:4 / 4:3，主体在下半、上半留暗 |

生成后放进 `video/assets/gen/`，场景里用相对路径 `../assets/gen/xxx.png`（相对 `video/src/player.html`）。

---

## 6. 常见坑

| 症状 | 原因 | 改法 |
|---|---|---|
| 图像 PPT 贴图 | 图太小 / 加了边框 / 没压暗 | 全屏 + 压暗层 + 推近，文字浮上去 |
| 文字看不清 | 图上亮区压着字 | 压暗层加到 .9，或把字移到暗侧 |
| 几张图不像一套 | 每张提示词各写各的 | 固定风格后缀；用第一张当参考图 |
| 图上长出乱码字 | 提示词没写负面清单 | 加 `no text, no letters, no numbers`，文字全部代码排 |
| 字幕区被高光/人脸占 | 提示词没留空 | 加 `keep the lower quarter dark`，或裁切上移 |
| 生成图被当证据 | 把氛围图当实拍 | 生成图只做场景；证据用真截图/文献并写出处 |

---

## 7. 版本

- v0.5.1（2026-12-31）：首版。来自 vibe-knowledge / vibe-knowledge-video / vibe-knowledge-film 拆解 + 《中国式教育》一集 5 段底图实测（seg-001/005/009/019/026）。
