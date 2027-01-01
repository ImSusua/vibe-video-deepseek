# v6 样例：实拍夜化 + 抽帧验收修掉的 4 个版式 bug（2027-01-01 晚）

> v5 交付后用户打回「很大的问题」：小缩略表看不出的三类毛病——实拍底图发灰发雾、落版印章在暗场里消失、
> 大字后面被 `overflow:hidden` 裁出矩形光晕。v6 把底图与版式按大格抽帧（3 列 × 640px）重做了一遍。

## 文件
| 文件 | 说明 |
|---|---|
| `core.css` / `core.js` | 同 v4/v5 的八层叠层引擎；v6 新增 `.stamp-lit`（暗场可见的亮色印章）；`core.js` 暴露 `window.__SHOTS` / `window.__DUR` 给 `preview_film.py --shots` |
| `chayidian.html`（23 镜 / 48.89s） | 差一点 v6：S8 光晕修好；S20 换 `n-bed` 暗图；S3 小票印章不再压 `89/90`；落版用 `.stamp-lit` |
| `zhiban.html`（16 镜 / 34.01s） | 值班 v6：落版/尾帧印章用 `.stamp-lit`；S1 排班表压暗 `filter:brightness(.62) saturate(.8)`；S11/S14/S15 换空病床、S13 换窗外夜景 |
| `assets/img/` | 7 张实拍夜化底图（`n-*.jpg`，6 张原图）+ 4 张生成图（`pull-*.jpg`、`ward-roster.jpg`） |
| `CREDITS-photos.md` | 7 张实拍的来源页 / 作者 / 许可 / 裁切调色 + 4 张生成的「为什么只能生成」+ 10 个备选 |

## 与 v5 的差别（时间轴 / BGM / 转场零改动）
1. **实拍全部夜化**：Brightness 0.28–0.34 → Contrast 1.26–1.30 → Color 0.40–0.55 → `ImageChops.multiply(冷色)`；**不用 `Image.blend`**（它抬黑位 → 灰雾）。CSS `.plate` filter 归 1。
2. 弃用带患者脸的 `real-ward09`；新增 `Hospital Bed 2011`（CC0，空病床）与 `The view from my hospital room`（CC BY 2.0，窗外夜景）。
3. `.stamp-lit`：暗场落版印章由 `multiply`（乘黑看不见）改 `normal` + 亮色 + 阴影。
4. `#s8t{overflow:visible}`：372px 锚词的 90px 光晕不再被 `.mr` 裁成矩形。
5. S20 由 `pull-cards` 换 `n-bed`（大字不再压金卡）；S3 小票删掉右下大 `89/90`，印章右下落位；值班 S1 排班表压暗。

## 跑法（在 v6/ 下）
```bash
# 1) 渲前预览（秒级）：每镜 72% 一帧，3 列 640px 联系表
python3 /root/vibe-video-deepseek/scripts/preview_film.py chayidian.html --shots --out _preview
# 2) 渲染 + 配乐：v6 交付时用的是 v4 的旧床（已弃用，忽高忽低）；新配乐按 ../v7/README.md 的
#    「连续段映射 + bgm_polish 均衡」生成，再重测 LUFS 定 volume。下面以 v7 床为例：
python3 /root/vibe-video-deepseek/scripts/html_film.py --html chayidian.html --out out/ban_v6_silent.mp4 --dur 48.89 --crf 17
ffmpeg -y -i out/ban_v6_silent.mp4 -i out/ban_bgm.wav -map 0:v:0 -map 1:a:0 -c:v copy -af volume=-1.3dB \
  -c:a aac -ac 2 -ar 44100 -b:a 192k -shortest -movflags +faststart out/chayidian-v6.mp4
# 3) 渲后强制抽帧验收 → 打开 sheet_*.jpg 逐格看 → report.md 签核
python3 /root/vibe-video-deepseek/scripts/qc_film.py --video out/chayidian-v6.mp4 --bar 2.12564 --count 23
```
`assets/pack/` 需从 skill 拷（`cp -r $T/assets/pack assets/`），或按 v4 README 的说明。

## 这一版欠账
- 值班 S2/S3/S4 等底部 20px 灰注释在 1080p 下偏小偏暗（v4 遗留，未改）。
- 7 张实拍底图里 3 张 CC BY 2.0（2 位作者）需署名；生成图 4 张仍是虚构物。
- 值班 S1 排班表压暗后仍比其它镜亮一档（是「纸上表格」的设定，可接受）。
