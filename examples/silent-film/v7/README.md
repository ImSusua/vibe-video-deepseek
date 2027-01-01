# v7 样例：BGM 段落均衡（只换音轨，视频流同 v6）

> ⚠️ **已被 v8 取代**：v7 的映射仍有两处接缝（`7:6` 重复、`21-22:72-73` 跳尾），用户听出「切剪过、不自然」。定稿做法见 [`../v8/README.md`](../v8/README.md)：整段原曲从 0s 起，不剪不均衡。

> 由来：v6 成片被用户打回「背景音乐突然高突然低，感觉很不配」。画面一帧不动，只重剪 BGM 床并对它做慢速包络均衡。

![v6 → v7 逐小节 RMS](bgm-v7-before-after.png)

## 数据（成片音轨，逐小节 RMS）

| 指标 | 差一点 v6 | 差一点 v7 | 值班 v6 | 值班 v7 |
|---|---|---|---|---|
| 主体起伏 | 6.2 dB | **1.4 dB** | 5.5 dB | **1.3 dB** |
| 最大相邻小节跳变 | 5.8 dB | **1.2 dB** | 5.1 dB | **1.0 dB** |
| 逐小节标准差 | 2.08 dB | **0.32 dB** | 2.02 dB | **0.34 dB** |
| 成片 LRA | 3.1 LU | **2.4 LU** | 3.2 LU | **2.1 LU** |

## 怎么做的

1. **映射改连续段**（不再跨段硬拼）：
   - 差一点 23 小节：`0-6:0-6,7:6,8-20:7-19,21-22:72-73`
   - 值班 16 小节：`0-2:0-2,3-14:7-18,15:73`
2. **`bgm_polish.py` 慢包络均衡**（0.35s RMS 包络、±6 dB、0.3s 平滑，保留鼓点瞬态；首尾增益渐回 0 dB）；
   `--arc "17.01=1.2,36.14=1.2"`（差一点）/ `"6.38=1.2,25.51=1.2"`（值班）在情绪点留 +1.2 dB 小弧。
3. **重测响度再 mux**：`volume` 差一点 −1.3 dB / 值班 −1.1 dB → −14.0 / −14.2 LUFS，TP −1.7 / −1.2。

> 下面的 `--source` / `--grid` 路径按你的工程填（参考曲《We Never (Remix)》有版权，不在本仓库内；工程里是 `episodes/chinese-education/audio/`）。

```bash
T=/root/vibe-video-deepseek/scripts
python3 $T/bgm_cut.py   --source ../../chinese-education/audio/bgm-source.mp3 \
  --grid ../../chinese-education/audio/beatgrid.json \
  --map "0-6:0-6,7:6,8-20:7-19,21-22:72-73" --out out/ban_cut.wav
python3 $T/bgm_polish.py --in out/ban_cut.wav --out out/ban_bgm.wav --arc "17.01=1.2,36.14=1.2" --warn 2.5
ffmpeg -y -i out/ban_v6_silent.mp4 -i out/ban_bgm.wav -map 0:v:0 -map 1:a:0 -c:v copy \
  -af volume=-1.3dB -c:a aac -ac 2 -ar 44100 -b:a 192k -shortest -movflags +faststart out/chayidian-v7.mp4
```

画面与工程文件见 `../v6/`（v7 只改音轨）；规范见 [16 §16.8](../../../references/16-beat-sync.md) 与 [22 §6](../../../references/22-visual-quality.md)。
