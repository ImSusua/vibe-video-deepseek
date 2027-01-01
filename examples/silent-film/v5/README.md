# silent-film v5 样例（实拍优先）

在 v4（纸感 / 胶片 / 编辑排版）基础上，把「能实拍就用实拍」落到底图：**6 张实拍照片替换了 10 张生成图里的 6 张**，覆盖 39 镜里的 17 镜；生成只保留给虚构物（抽卡卡面 / 概率公示屏幕 / 金卡 / 排班表）。

| 文件 | 内容 |
|---|---|
| `core.css` · `core.js` | 与 v4 相同（八层叠层 + 小节网格时间轴） |
| `chayidian.html` | 《差一点》23 镜 / 48.89s；实拍：S0/S13/S19/S21/S22（床上手机夜景/晨景 ×2 张） |
| `zhiban.html` | 《值班》16 镜 / 34.01s；实拍：S0/S2/S3/S5/S6/S7/S10/S11/S12/S13/S14/S15（手术室/走廊/白大褂/病床 ×4 张） |
| `assets/img/` | 10 张底图 = 6 张实拍（`real-*.jpg`，已裁切调色）+ 4 张生成（`pull-cards/pull-screen/pull-gold/ward-roster.jpg`） |
| `CREDITS-photos.md` | 每张实拍的 Commons 来源页 / 作者 / 许可 / 改动，CC BY 2.0 的署名写法，4 张生成图的「为什么只能生成」，以及看过没用的 7 个备选 |

## 与 v4 的差别只有两处

1. **底图换成实拍**：`pull-bed` → `real-bed11-night`（裁到手机、压暗 0.52 + 冷蓝 0.24）；`pull-dawn` → `real-morning11`；`ward-room` → `real-room06`；`ward-corridor` → `real-corr04`；`ward-coat` → `real-coat12`（裁掉脸）；`ward-dawn` → `real-ward09`。
2. **CSS 滤镜收回到 ~1.0**：调色在图片里做完（PIL Brightness/Contrast/Color + 叠色），HTML 里 `filter` 只留 `brightness(1.0–1.12)`，避免和 v4 的 `brightness(1.7)` 叠加过曝。

时间轴、BGM（`ban_bgm.wav` / `zhi_bgm.wav`）、转场、闪白、震点全部没动。

## 怎么跑

```bash
cd examples/silent-film/v5
cp -r ../../../assets/pack ./assets/pack          # 字体 / 纸纹 / 灰尘（不入样例）
python3 ../../../scripts/html_film.py --html chayidian.html --out out/chayidian.mp4 --dur 48.89 --crf 17
python3 ../../../scripts/html_film.py --html zhiban.html --out out/zhiban.mp4 --dur 34.01 --crf 17
# 配乐用 v4 的 --map（见 references/16-beat-sync.md §16.8）；渲完量 ebur128 → 线性 volume 到 −14 LUFS 再 mux
```

## 换自己的题材时：先找实拍

```bash
python3 ../../../scripts/photo_search.py "hospital corridor" -n 12
python3 ../../../scripts/photo_search.py "corridor" --category "Hospital corridors" -n 12
python3 ../../../scripts/photo_search.py "woman bed phone" -n 12 --download 3 --out assets/real
```

只用 CC0 / PD / CC BY；下载会自动写 `assets/real/CREDITS-photos.md`。**能用实拍就用实拍**——只有主体是虚构的（卡面、UI、不存在的物件）才生成，并在清单里写明理由。
