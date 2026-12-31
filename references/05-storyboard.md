# 05 · N4 关键静帧：逐句分镜

目标：**每一句旁白配一张画面，并确认「这一格表达的意思」和「这一句稿子」一致。** 先看意思对不对，再看好不好看——动画是为了更好地呈现内容，要防着它喧宾夺主。

产出：`storyboard/storyboard.yaml`（逐句分镜 + 分段）+ `storyboard/renders/*.png`（关键静帧）+ 批注闭环。

## 1. 分镜的三层结构

```text
故事（哪几章，每章问什么）
  └─ 每个关键帧（1 张静帧 = 1 个画面状态）
       └─ 段 seg-NN（两张关键帧之间的过渡动画，2–6 秒）
句子（narration 的每一句）挂在某个关键帧上，说明这一段里画面在做什么
```

- **关键帧**：一张静帧，画面状态（构图 + 元素 + 文字）。一句一帧是下限，几格共用一张静帧也可以（12 字左右一格）。
- **段**：相邻两张关键帧之间的一段动画，是**渲染的最小单元**。命名 `seg-001` 起，与场景文件同名（`Seg001.tsx`）。
- **句子**：每句必须挂到一个关键帧，并且至少有一个 `anchor`（元素 id + 动作），声明这句话对应画面的哪个变化。

## 2. `storyboard.yaml` 格式

```yaml
# storyboard/storyboard.yaml
version: 1
canvas: { width: 1920, height: 1080, fps: 30 }
keyframes:
  - id: kf-001
    at_sentence: c01-s001          # 此关键帧从这句开始生效
    still: storyboard/renders/kf-001.png
    screen_text: "30 岁不上班，需要多少钱？"   # 画面大字（≠口播）
    caption: "字幕可直接用口播，这里只放大字"
  - id: kf-002
    at_sentence: c01-s002
    still: storyboard/renders/kf-002.png
    screen_text: "300 万 → 3000 万"
segments:
  - id: seg-001
    keyframes: [kf-001, kf-002]
    scene: video/src/scenes/Seg001.tsx
    motion: "数字从 300 万滚到 3000 万，中间弹出四个问号"
    note: "强调色只给 3000 万这一处"
shots:           # 逐句（与 narration 句 id 一一对应）
  - sentence: c01-s001
    keyframe: kf-001
    visual: "黑底，中央一个大问号，下方一张工资条缓慢淡入"
    anchor:
      - element: figure.worker
        action: "从右侧走入，停在问号下"
  - sentence: c01-s002
    keyframe: kf-002
    visual: "四个数字并排，镜头拉远露出全景"
    anchor:
      - element: chart.number-roll
        action: "300 万 → 3000 万 滚动"
```

字段约定：

| 字段 | 必填 | 说明 |
|---|---|---|
| `keyframes[].id` | 是 | `kf-NNN`，不复用 |
| `keyframes[].at_sentence` | 是 | 生效句 id，必须存在于 narration |
| `keyframes[].still` | 是 | 静帧 png 路径（相对分集工程） |
| `keyframes[].screen_text` | 否 | 画面大字；须与口播不同（避免图文完全重复） |
| `segments[].scene` | 否 | `null` 表示用上一段默认，或「一张静帧停住」的静帧段 |
| `shots[].anchor` | 是 | ≥1 条；`element` 必须存在于 `elements.yaml` |
| `shots[].visual` | 是 | 一句话画面说明，给编码与审阅共用 |

## 3. 逐句出静帧

- **顺序**：按章做，先做第一章的开场与最难镜头；一章的静帧定稿后再开下一章（避免风格漂移）。
- **怎么出**：能用场景代码直接渲静帧的（Remotion `renderStill`），就写最简版场景再 `npx remotion still`；纯概念草图可以先 HTML/Canvas 截图。参考图排版可用 `ref_extract.py --sheet` 拼成联系表供审阅。
- **命名**：`renders/kf-001.png`；覆盖时保留旧版 `kf-001.v2.png` 以便对比（文章里的 v2/v4 对比非常有用）。
- **首帧必须带**：构图、元素到位、屏幕文字、安全区。没有动效没关系。
- **字幕安全区（写死，别凭感觉）**：1080p 成片底部字幕（54px、MarginV 58、最多两行）占 **y ≈ 870–1030**，且烧录发生在最后一步——**出静帧时你还看不见它**。所以静帧里所有必须可读的元素（标题、正文、标签、pill、卡片、人偶）下沿留在 **y ≤ 840**，底部 200px 只放装饰。画在 860 以下的大字，到成片里一定压字幕。

## 4. 审帧规则（人看，逐句）

审的是：**这一格要表达的意思，和这一句稿子讲的是不是一致。**

先过「意思层」，再看「好看层」：

1. 这句在讲什么？画面第一眼能不能看出同一件事？
2. 画面里的数字/文字/结论与口播一致吗？（最容易错：口播说 33%，图上写 40%）
3. 元素朝向/位置对不对？该用 2D 的地方是不是又做成了 3D？
4. 信息是否过载？（一句话塞 3 个视觉事件 = 没有重点）
5. 强调色是不是只有一处？
6. 最后才看：好不好看、和参考片差在哪。

批注格式（写进 `review/board.jsonl`，一条一行）：

```json
{"id": "r-0042", "stage": "N4", "target": "kf-012", "sentence": "c03-s007", "type": "meaning", "note": "这格画的是复利曲线，但口播在讲亏损，把曲线反过来放。", "status": "open", "created_by": "user"}
```

`type`：`meaning`（意思不对）/ `content`（数字/文字错）/ `style`（风格）/ `layout`（构图/朝向）/ `motion`（动效）/ `asset`（素材/许可）。AI 修完后把 `status` 改 `fixed` 并写 `reply`；用户复查后 `closed`。**所有 open 的 meaning/content 类批注必须清零才能进 N5。**

## 5. 逐句分镜的节奏约束

- 一句话一格 → 一格画面至少存在 2–3 秒（对得上配音时长）。
- 深度超过 15 分钟的片子，每 3–5 分钟安排一次「画面换景/构图大变」作为章节呼吸点。
- 数字、结论、答案类句子的静帧要有明确视觉重音（更大字号 / 更强色彩 / 单独一格 / 留白）。
- 时间类句子（「三年后」「下一秒」）优先用空间变换表达（推进、拉远、翻页），不要只改文字。
- **开场 15 秒三拍**（对标实测 6/6 头部一致，见 [12](12-benchmark.md) §2）：0–3s 抛冲突/反常识/共鸣画面（不做片头 logo）；3–8s 给情境或「跟你以为的不一样」的认知缺口；8–15s 给承诺（这条片子要解释什么）。数字型钩子把数字做成屏上大字，不只靠字幕。
- **段长 6–12s**（中位约 10s）；单段 >18s 必须拆。章长 25–50s。逐句分镜时按这个预算把 anchor 分到段里。
- **每 15–25s 一个知识锚点图形**（对照表 / 流程 / 脑区或结构图 / 大数字），同屏停留 ≥4s 让人读完；连续 3 段都是纯文字卡就要补一个图形。
- **每段写清三件事：相机方向、与上一段的转场、版式**（详见 [14](14-camera-craft.md)）：相机 `push`/`pull` 交替；段边界处置（推穿/甩镜/过曝/黑震/后拉/粒子，默认推穿）；版式在本段与邻段至少换一个维度（主体位置 / 容器：全屏 / 居中卡 / 左右分屏 / 时间轴 / 数据图 / 大字）。**同一构图不连用 3 段**。
- **排版预算**：同屏主体组 ≤3、至少留一个空象限、一屏只有一个 hero（大字号/色块）；画面文字 ≤12 字提炼、不与字幕整句重复；旧主体说完 0.3–0.5s 内退场或降权（不留满屏静物）。
- **标注类镜头**（红线划掉/圈注/箭头/放大镜）在分镜里标明"目标元素 + 几何由实测反推"，不许写死坐标。

## 5.1 分镜硬校验（出静帧之前先过，[18](18-lovideo-absorption.md) §1）

lovideo 在出图之前就把「写不下、读不完」卡住；本 skill 用 `storyboard_lint.py` 做同一件事：

```bash
python3 $T/scripts/storyboard_lint.py --project $P --json out/storyboard-lint.json
```

| 指标 | 阈值 | 级别 |
|---|---|---|
| 一句口播 | ≤ 60 字符（含标点），≥ 8 个汉字 | >60 FAIL / <8 汉字 WARN |
| 一镜（段）句数 | ≤ 6 句 | FAIL |
| 口播总字数 | ≤ `target_seconds` × 3.5 字/秒 × 1.15 | FAIL |
| 屏幕文字 | 每条 ≤ 14 字，每段 ≤ 4 条 | WARN |
| 段时长 | < 8s 提醒（快节奏体裁不按 15s 卡） | WARN |
| 整片画面设定 | `style-spec.md` 有 ≥60 字的「画面设定」段：主体/位置/主色与强调色/字位字号/镜头节奏 | WARN |

FAIL 先改分镜（拆句、合并短句、删信息量最少的句子）再出静帧；WARN 人工复核，别当没看见。

## 6. 通过门（N4）

```bash
python3 $T/scripts/check_project.py --project $P --node N4
```

- `storyboard.yaml` 合法、句全覆盖（每句至少 1 shot）、每句 anchor 非空且元素在 `elements.yaml` 中、`at_sentence` 都在 narration 中、`still` 文件都能找到。
- 段与关键帧一一衔接，无孤立关键帧。
- `board.jsonl` 无 open 的 meaning/content 批注。
- 用户点头（`--approve`）。

## 7. DeepSeek 用法

- 逐句写分镜 JSON：`deepseek-flash`，思考 `high`，**按章分批**（一次 20–40 句），带上 `style-spec + elements.yaml + narration 本章` 的稳定前缀；输出结构用 JSON 模式。
- 静帧评审辅助：先自己用 `ds.py vision` 看图，对照口播句、元素表与规范，输出「可能的问题」清单；再由人看。**模型看帧是筛子，不是终审。**
- 批量生成静帧提示/构图时，一次不要超过 8 张图，长边 ≤1024px。
