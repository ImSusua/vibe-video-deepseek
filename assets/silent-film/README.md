# silent-film 模板（无旁白 / 静默知识短片）

给「没有旁白解说、只靠屏幕文字 + 图形 + 音乐」的短片用。配套：

| 文件 | 作用 |
|---|---|
| `template.html` | 最小可跑骨架：3 镜（时钟钩子 → 锚词 slam → 格阵点亮），含镜头/闪光/颗粒/光斑 |
| `scripts/html_film.py` | Playwright 逐帧渲染 + 合音轨 + loudnorm(−14 LUFS) + 立体声 |
| `scripts/music_synth.py` | 四段原创编曲（build/drop/break/drop2/outro）+ riser + 落点 + 音效 |
| `examples/silent-film/` | 两条真实成片源（23 镜 / 14 镜），照它抄 |

## 起步命令

```bash
# 1) 配乐（bar 计；drop 处自动 riser + impact + 前 0.5s 抽空）
python3 scripts/music_synth.py --out out/track.wav --dur 48 --bpm 115 --drop 16.70 \
  --section "0,8,build" --section "8,14,drop" --section "14,18,break" \
  --section "18,21,drop2" --section "21,23,outro" --sfx "4.2:whoosh,5.2:thud,5.6:ding"
# 2) 渲染（逐帧 → mp4；带 --audio 时自动响度归一）
python3 scripts/html_film.py --html film.html --audio out/track.wav --out out/film.mp4 --dur 48
```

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
