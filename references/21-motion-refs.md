# 21 · 动效项目参考与「PPT 体检」

> 来源：2027-01-01 复盘。上一版静默短片被用户判「比前面还差」「特别像 PPT」。
> 本页记录**实际去查的开源项目**、**把 PPT 感量化成 9 条体检**、以及一条可复用的静默短片镜头法。
> 与 [14-camera-craft.md](14-camera-craft.md) 的关系：14 是通用工艺，本页只解决「无旁白短片怎么不像 PPT」。

## 1. 九个体检项（渲染前逐条打勾，任一条不过就返工）

| # | 体检项 | 不通过的样子 | 通过的样子（本片实测） |
|---|---|---|---|
| 1 | 切镜密度 | 单屏 4.5–8s | **≤2.4s 一镜**（23 镜 / 48s；爆款基准 3.1s） |
| 2 | 构图重复 | 连续 2 屏都是居中一行字 | 23 屏里「居中单行」≤5 屏，其余为左文右物 / 通栏 / 环形 / 全屏格阵 / 数据面板 / 三列 / 输入框 |
| 3 | 画面里有没有「物件」 | 只有字 + 进度条 | 每 3 屏至少 1 件可命名的道具：卡背扇形、按下的按钮、翻面卡牌、环形仪表、90 格阵列、输入框 |
| 4 | 入场只有淡入 | 全是 opacity / translateY | 至少用 3 种：slam（1.3→1 + 模糊收）、mask-rise（逐字）、逐字 stagger、落位回弹 |
| 5 | 镜头有没有动 | 全片只有 1.05 缓推 | 每屏有入场缩放（1.08–1.14→1）＋全局缓推＋手持漂移＋落点震屏 |
| 6 | 转场有没有类型 | 只有白闪 | 至少 3 种：闪白、缩放穿入、同元素承接（格阵 / 卡片）、横向推镜 |
| 7 | 字体分工 | 标题=说明文字体 | 标题用展示体（得意黑 Smiley），说明用 Noto；数字用展示体 |
| 8 | 数字是不是死的 | 78% 直接出现 | 里程表式滚动（35.9% 从 0 数上来）、条形与数字同时到位 |
| 9 | 背景有没有呼吸 | 静帧压暗 | 预模糊底图 + 缓慢漂移/缩放 + 冷暖光斑 layer + 胶片颗粒 |

**一句话判据**：把任意两帧抽出来并排，如果**只有字变了、画面骨架没变**，就是 PPT。

## 2. 查过的项目（可继续借的）

### opus-motion-library（GitHub `GovinduSasanka/opus-motion-library`，MIT）
- 616 个参数化动效 / 97 个场景转场 / 148 种风格 / 33 个配方；Remotion 4 + React 19；每个动效是「时间的纯函数 + JSON props」。
- 直接可借的 id：`blur-in-title`、`mask-rise-title`、`kinetic-type-slam`、`stacked-repeat-echo`、`number-counter`、`flashcard-flip-deck`、`split-flap-board`、`text-scramble-decode`、`bar-race`、`callout-labels`、`flashcard`、`level-up-burst`、`price-tag-drop`、`dolly-zoom`、`whip-pan`、`rack-focus`、`match-cut`、`light-leak-wash`、`bokeh-drift`、`film-look`。
- 合成方式：`layers`（backdrop / subject / type / accent）+ `from` 延迟帧 + blend mode + 全局 `film-look` overlay。

### snapcn（GitHub `shadcn-labs/snapcn`，MIT，73 个 Remotion 组件）
- 主张：**「视频组件看起来像软件」** —— device frame、terminal、AI 流式回答、cursor & clicks、charts、captions。
- 手感：`spring({frame,fps,damping:12,stiffness:120})`；文字缩放要按实测基线做 pivot（否则整像素跳变）。

### Remotion 官方资源表
- 点名做法：Light-leak Transition、Glitch、Noise、Motion Blur、Path animations、Typewriter、Text morphing。

## 3. 静默短片的镜头模板（可直接抄）

```
hook(时钟/地点) → 一个物件出现 → 物件被操作(按/翻/扫) → 结果与预期差 1
→ 锚词 slam(重拍) → 机制图形(环/条/点阵) → 数字对比(条形+里程表)
→ 手/人 的代价(格阵熄灭) → 回扣(同物件再亮一格) → 可回答的问句 → 落版
```

- 一屏一件事，屏内必须有 2–3 个内部动作（不是一屏只播一个入场）。
- 重拍（drop）落在**锚词**或**最扎眼的数字**上，前后各留 0.3s 静默抽空。
- 母题物件至少出现 4 次，且形态要变（圆点→方格→放大→熄灭）。
- 每屏配 1 个声音事件（翻牌 tick / 按钮 thud / 数字 ding / 切场 whoosh）。

## 4. 本片（《差一点》v2 / 《值班》v2）执行记账

| 手法 | 差一点 | 值班 |
|---|---|---|
| 镜数 / 时长 | 23 镜 / 48.0s（115 BPM，1 镜=1 小节） | 14 镜 / 33.6s（100 BPM，1 镜=1 小节） |
| 字体 | 标题得意黑 + 说明 Noto | 同 |
| slam | S5 还差1抽 / S9 差一点 / S16 不是良心 / S21 是设计 | S5 三词 / S8 是代价 / S10 是一个人 / S12 多少小时 |
| 逐字 | S1 / S7 / S12 / S14 / S17 / S19 | S4 / S6 / S7 / S11 |
| 物件 | 卡背扇、十连按钮、翻面 10 卡、环仪、90 格阵、第 90 格放大、输入框 | 24 格排班表、对比条、24 时刻度盘、输入框 |
| 里程表 | 89/90、70/90、0.6→1.6% | 18 小时、35.9%、35.9/22.7 |
| 落点 | drop 16.70 =「差一点」；drop2 37.57 =「那一格里」 | drop 7.2 = 对比条；drop2 26.4 =「多少小时？」 |
| 响度 | −15.1 LUFS / 立体声 | −14.5 LUFS / 立体声 |

## 4.1 已落进 skill 的可复用件（v0.6.4）

| 件 | 位置 |
|---|---|
| 静默片骨架（3 镜：时钟 → 锚词 slam → 格阵点亮） | `assets/silent-film/template.html` + `README.md`（10 条硬规矩） |
| 逐帧渲染器（Playwright + loudnorm −14 LUFS + 立体声） | `scripts/html_film.py` |
| 四段原创编曲（build/drop/break/drop2/outro） | `scripts/music_synth.py` |
| 两条真实成片源（23 镜 / 14 镜） | `examples/silent-film/chayidian-v2.html`、`zhiban-v2.html` |

## 5. 还没做（下次优先）

1. `match-cut` 严格版：8px 红刻度 → 环指针 → 第 90 格边线，做形状连续，不做「同母题」。
2. `whip-pan` / `dolly-zoom` 真转场（本次只有屏内缩放 + 闪白）。
3. `rack-focus`：紫卡亮起时把背景虚焦。
4. 音乐质感：仍是合成器，不是唱片级；下一步找可商用曲库，只保留结构与 drop 点。
5. 事实注释放屏幕内小字（35.9% 的样本量 n=2932 已在《值班》S4 顶部），其余片同做。
