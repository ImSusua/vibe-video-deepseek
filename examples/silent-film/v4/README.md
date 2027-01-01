# silent-film v4 样例（纸感 / 胶片 / 编辑排版）

两条真实成片源，配 [references/22-visual-quality.md](../../../references/22-visual-quality.md) 看。

> 底图全是生成图（v4 的做法）；**v5 已把其中 6 张换成实拍照片（17/39 镜实拍）**，见 [../v5/README.md](../v5/README.md)。

| 文件 | 内容 |
|---|---|
| `core.css` | 八层叠层系统：底图 `.plate` / 方向性 `.scrim`（l·r·b·t·c·hard）/ 纸纹 / 颗粒 `#grain` / 灰尘 `#dust` / 漏光 `#leak` / 暗角 `#vignette` / 闪白 `#flash`；纸面 `.paper-card` + 印章 `.stamp`；字体类 `.serif .kai .bebas .kick .cnk .tag .tsh` |
| `core.js` | 时间轴引擎：`BAR = 2.12564`（112.907 BPM 一小节）；`KB()` 缓推、`rise()` mask-rise、`pop()` 缩放去模糊、`stampIn()` 落章、`whip` 真重叠横移（两镜同时在场）、`flash` / `shake`；`window.__setT(ms)` 确定性跳帧，等底图与字体就绪后置 `window.__ready` |
| `chayidian.html` | 《差一点》23 镜 / 48.89s（抽卡玩家）；drop 在 S8（17.01s）与 S17（36.14s） |
| `zhiban.html` | 《值班》16 镜 / 34.01s（规培医生）；drop 在 S3（6.38s）与 S12（25.51s） |
| `assets/img/` | 10 张 2400×1371 底图（5 张抽卡 + 5 张医院），随样例附上 |

## 怎么跑

```bash
cd examples/silent-film/v4
cp -r ../../../assets/pack ./assets/pack          # 字体 / 纸纹 / 灰尘（17.6MB，不入样例）
# 配乐：按小节映射剪参考曲（--map 见 references/16-beat-sync.md §16.8）
python3 ../../../scripts/bgm_cut.py --source <bgm.mp3> --grid <beatgrid.json> \
  --map "0-6:0-6,7:6,8-14:7-13,15-16:35-36,17-21:7-11,22:73" --out out/ban_bgm.wav \
  --sfx "0.12:ding,2.2:whoosh,17.03:impact" --sfx-scale 1.0 --sfx-gain 0.5
# 逐帧渲染（渲完再量 ebur128，线性 volume 校到 −14 LUFS 后 mux）
python3 ../../../scripts/html_film.py --html chayidian.html --out out/chayidian.mp4 --dur 48.89 --crf 17
```

## 写新片子时只改三处

1. **时间**：`T(n) = n × BAR`，一镜 ≈ 一小节；锚词镜（drop）对准 `bgm_cut.py` 印出的能量峰小节。
2. **版式**：从 [22 §4](../../../references/22-visual-quality.md) 的九种版式里挑，相邻两镜不同底色、不同骨架。
3. **底图**：暗图在 `.plate` 上 `filter:brightness(1.7)` 拉起；纸面镜用 `paper-006.jpg`，纸纹伪元素务必 `z-index:-1`。
