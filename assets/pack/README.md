# vibe-video-deepseek 素材包（v1.0）

这是一份**随 skill 一起走的离线素材底**：字体、贴图、叠加层、图标、音效，全部 CC0 / OFL / ISC，可商用、可再分发。
目标不是堆量，而是「打开就能用」：做静默片/知识片时不再临时上网找图、找字、找声音，也不再只有黑底大字。

> 总大小约 17.6 MB（149 个文件）。逐文件 sha256、许可、来源见 [MANIFEST.json](MANIFEST.json)，许可与署名见 [CREDITS.md](CREDITS.md)。

## 目录

| 目录 | 内容 | 许可 | 数量 |
|---|---|---|---|
| `fonts/` | 得意黑（标题）、思源宋体/黑体子集（编辑感正文）、霞鹜文楷子集（手写批注）、Bebas Neue（大数字）、DM Serif Display / Playfair（英文衬线）、Space Grotesk、Inter、JetBrains Mono | OFL-1.1 | 10 |
| `textures/` | 纸张 ×3、纸板、暗调混凝土（底图），灰尘/划痕叠加层 ×2 | CC0 | 7 |
| `icons/` | Lucide 线性图标（时钟、卡牌、医院、概率、箭头等 100 个） | ISC | 100 |
| `sfx/kenney-interface/` | 点击/确认/落下/滴答/开关/开场/故障等 22 个 `.ogg` | CC0 | 22 |
| `sfx/card-sounds/` | 发牌/出牌/洗牌/敲击/掷骰等 10 个 `.wav` | CC0 | 10 |

## 字体怎么用（HTML 直接 @font-face）

```css
@font-face{font-family:'Disp';src:url('assets/pack/fonts/SmileySans-Oblique.otf')}
@font-face{font-family:'SerifSC';src:url('assets/pack/fonts/NotoSerifSC-Bold-subset.otf')}
@font-face{font-family:'SansSC';src:url('assets/pack/fonts/NotoSansSC-Bold-subset.otf')}
@font-face{font-family:'Kai';src:url('assets/pack/fonts/LXGWWenKai-Regular-subset.ttf')}
@font-face{font-family:'Bebas';src:url('assets/pack/fonts/BebasNeue-Regular.ttf')}
@font-face{font-family:'DMSerif';src:url('assets/pack/fonts/DMSerifDisplay-Regular.ttf')}
@font-face{font-family:'Grotesk';src:url('assets/pack/fonts/SpaceGrotesk.ttf')}
@font-face{font-family:'Mono';src:url('assets/pack/fonts/JetBrainsMono.ttf')}
```

- 中文字体是**6942 字子集**（GB2312 全集 + 常用符号 + 领域词），生僻字会掉回系统字体；需要新字时用 `fonttools` 重做子集。
- 中文标题优先 **得意黑**（斜切、年轻）或 **思源宋体**（编辑感、贵）；手写/批注用 **霞鹜文楷**；大数字用 **Bebas Neue**；英文说明用 **Inter / Space Grotesk**。

## 贴图怎么用（做出「纸感 / 胶片感」的两层）

```html
<!-- 纸底：正片叠底 + 低透明度，让纯色背景有纤维 -->
<div style="position:absolute;inset:0;background:url(textures/paper-006.jpg) center/cover;mix-blend-mode:multiply;opacity:.35"></div>
<!-- 灰尘/划痕：screen 或 soft-light 0.12~0.25 -->
<div style="position:absolute;inset:0;background:url(textures/overlay-dust-015.jpg) center/cover;mix-blend-mode:screen;opacity:.18"></div>
<!-- 胶片颗粒：CSS 内联 SVG 噪声（无需文件） -->
```

## 图标怎么用

Lucide 是 24×24、1.5 描边的线性 SVG，直接 `stroke:currentColor` 改色；在 HTML 里内联或 `<img>` 都行。
查找更多：https://lucide.dev/icons/

## 音效怎么用

- `.ogg`（Kenney）与 `.wav`（CardSounds）可直接被 ffmpeg 混音，或 `new Audio()` 试听。
- 建议映射：`click_001`→按钮、`drop_001`→落位、`confirmation_001`→数字/结果、`tick_001`→进度条、`back_001`→转场 whoosh、`glitch_001`→反转；卡牌片用 `draw.wav`/`playcard.wav`/`shuffle.wav`。
- 配乐仍默认用参考曲《We Never (Remix)》（见 `references/16-beat-sync.md §16.8`）；只有要规避版权时才用 `scripts/music_synth.py` 自己编。

## 复现 / 扩充

所有文件均可从公开源重新下载（来源 URL 见 `MANIFEST.json` 的 `source` 字段）：
ambientCG（`https://ambientcg.com/view?id=<Asset>`，CC0）、Lucide（jsdelivr `lucide-static`，ISC）、Google Fonts（`google/fonts`，OFL）、OpenGameArt（CC0 音效包）、GitHub Releases（得意黑、霞鹜文楷，OFL）。

## 与 skill 的关系

- 清单与选型规则：[references/13-open-assets.md](../../references/13-open-assets.md) §7「本地素材包」
- 视觉用法（纸感/胶片感/字体分工/图文叠压）：[references/22-visual-quality.md](../../references/22-visual-quality.md)
