# silent-film 模板（无旁白 / 静默知识短片）

给「没有旁白解说、只靠屏幕文字 + 图形 + 音乐」的短片用。配套：

| 文件 | 作用 |
|---|---|
| `template.html` | 最小可跑骨架：3 镜（时钟钩子 → 锚词 slam → 格阵点亮），含镜头/闪光/颗粒/光斑 |
| `scripts/html_film.py` | Playwright 逐帧渲染 + 合音轨 + loudnorm(−14 LUFS) + 立体声 |
| `scripts/bgm_cut.py` | **默认配乐路线**：按小节映射把参考曲剪成配合画面的结构 + 叠 SFX + 印逐小节能量 |
| `scripts/music_synth.py` | 备选：四段原创编曲（build/drop/break/drop2/outro）+ riser + 落点 + 音效（仅在要规避版权时用） |
| `examples/silent-film/` | 两条真实成片源（23 镜 / 14 镜），照它抄 |
| `examples/silent-film/v4/` | **v4 视觉样例**（core.css 八层叠层 + core.js 引擎 + 《差一点》23 镜 / 《值班》16 镜 + 10 张底图）：纸感/胶片/编辑排版，直接按小节网格写 `T(n)=n×BAR`，不用 `TIME_SCALE`；配套 [22](../../references/22-visual-quality.md) |
| `examples/silent-film/v5/` | **v5 实拍样例**：同 v4 时间轴，6 张底图换成 Commons 实拍（床/手机/走廊/手术室/白大褂/病床），17/39 镜实拍；附 `CREDITS-photos.md` 与「为什么这 4 张只能生成」；配套 [17 §2.5](../../references/17-visual-assets.md) |
| `examples/silent-film/v6/` | **v6 夜化 + 抽帧验收样例**：实拍底图全部按「夜化四步」重做（保黑位）、新增空病床/窗外夜景、修 4 处版式（光晕矩形/落版印章/S20 压卡面/小票印章压数字）；`core.css` 带 `.stamp-lit`，`core.js` 暴露 `__SHOTS` 给 `preview_film.py --shots`；配套 [22 §8](../../references/22-visual-quality.md) |

## 起步命令

**配乐默认就是参考曲《We Never (Remix)》**（112.907 BPM，`audio/bgm-source.mp3` + `audio/beatgrid.json`）——「以后就用这个配乐」是长期指令，静默片不是例外。做法：画面仍按顺手的 BPM 设计，用 `TIME_SCALE` 把整条时间轴缩放到曲子网格，再用 `bgm_cut.py` 按小节把曲子剪成配合画面的结构（详见 `references/16-beat-sync.md` §16.8）。

```bash
# 0) 画面末尾加时间缩放（TS = 2125.64 / 你的设计小节长ms），渲染时长 = 设计时长 × TS
#    const TS = 2125.64/2086.96;  window.__setT = ms => apply(ms/1000/TS);   // 例：48.0s → 48.89s
# 1) 配乐：按小节映射剪参考曲（跳剪处 4ms 零长度淡接），并叠 SFX
python3 scripts/bgm_cut.py --source audio/bgm-source.mp3 --grid audio/beatgrid.json \
  --map "0-6:0-6,7:6,8-21:7-20,22:73" --out out/bgm.wav \
  --sfx "0.12:ding,2.05:whoosh,5.22:thud" --sfx-scale 1.018534 --sfx-gain 0.5
# 2) 逐帧渲染（--audio 自动 loudnorm −14 LUFS + 立体声）
python3 scripts/html_film.py --html film.html --audio out/bgm.wav --out out/film.mp4 --dur 48.89
```

> 只有在**明确要规避版权 / 要一支独一无二的曲**时，才用 `music_synth.py` 自己编（四段式 build/drop/break/drop2/outro，`--section a,b,kind` 按小节、`--sfx` 打点）。默认别走这条。

## 写场景的 10 条硬规矩

1. 单镜 ≤ 2.4s（1 小节 @100–125 BPM）；全片 3.1s/镜 是爆款基准上限。
2. 连续两镜不许同构图；居中纯文字镜 ≤ 全片 10%。
3. 每 3 镜至少 1 件可命名道具（按钮 / 卡牌 / 环形仪表 / 格阵 / 输入框）。
4. 入场用 3 种以上：slam（1.3→1 去模糊）、逐字 mask-rise、逐字 stagger、缩放穿入。
5. 每镜有镜头：入场缩放 1.06–1.14→1，叠加全局 1.045 缓推 + 手持 ±1.6px + 落点震屏。
6. 转场 ≥3 种：闪白、缩放穿入、同元素承接（同一个格阵/卡片换状态）。
7. 字体分工：标题用展示体（得意黑等），说明用 Noto；数字用展示体。
8. 数字用里程表滚动；条形与数字一起到位。
9. 每镜配 1 个声音事件（whoosh/thud/ding/tick/card），drop 处 impact。
10. 背景：预模糊底图（PIL blur 26 + brightness 0.6）+ 缓慢漂移缩放 + 冷暖光斑 + 颗粒 0.055。
