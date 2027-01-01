# v8 样例：整段原曲，只换音轨（视频流同 v6）

> 由来：v7 被用户再打回——「这个音频衔接不自然，因为你把它切断了，尽量使用原音频」。v7 的映射仍有 `7:6`（重复第 6 小节）与 `21-22:72-73`（跳尾）两处接缝，4ms 淡接挡不住「乐句被截断」的听感。v8 一刀不剪：原曲 **0s** 起整段截到片长，只做尾部 0.95s 淡出 + 整体线性增益。

![v7 → v8 逐小节 RMS](bgm-v8-whole-track.png)

## 数据（成片音轨）

| 指标 | 差一点 v8 | 值班 v8 |
|---|---|---|
| 与原曲前 N 秒相关度 | **0.99978** | **0.99978** |
| 残差（vs 原曲） | −47.2 dB（只剩 aac 编码噪声） | −47.5 dB |
| 整体增益 | −3.82 dB | −3.62 dB |
| drop（第 8 小节）落点 | **17.01s**＝锚词 | **17.01s** |
| 逐小节起伏 | 5.9 dB（原曲自身：引子 −16.6 → drop −12.3） | 5.8 dB |
| 响度 / LRA / TP | −14.0 LUFS / 2.6 LU / −3.4 dBFS | −14.1 / 2.9 / −3.3 |
| 视频流 | 与 v6 逐字节相同（`-c:v copy`） | 同 |

## 怎么做

```bash
# 路径按你的工程填（参考曲有版权，不在本仓库内）
# 1) 整段取原曲：0s → 片长，只做尾部 0.95s 淡出
ffmpeg -y -i audio/bgm-source.mp3 -t 48.889 \
  -af "afade=t=out:st=47.94:d=0.95" -ac 2 -ar 44100 -c:a pcm_s16le out/ban_bgm.wav
ffmpeg -y -i audio/bgm-source.mp3 -t 34.009 \
  -af "afade=t=out:st=33.06:d=0.95" -ac 2 -ar 44100 -c:a pcm_s16le out/zhi_bgm.wav

# 2) 量响度，算一个整体 volume（不画增益曲线）
ffmpeg -hide_banner -i out/ban_bgm.wav -filter_complex ebur128=peak=true -f null - | grep -E "I:|LRA:|Peak:"
#    → 差一点 I −10.2 → 目标 −14.0 ⇒ volume=−3.8dB；值班 I −10.4 ⇒ −3.6dB

# 3) mux：只换音轨，视频 -c:v copy
ffmpeg -y -i out/ban_v6_silent.mp4 -i out/ban_bgm.wav -map 0:v:0 -map 1:a:0 -c:v copy \
  -af volume=-3.8dB -c:a aac -ac 2 -ar 44100 -b:a 192k -shortest -movflags +faststart out/chayidian-v8.mp4
ffmpeg -y -i out/zhi_v6_silent.mp4 -i out/zhi_bgm.wav -map 0:v:0 -map 1:a:0 -c:v copy \
  -af volume=-3.6dB -c:a aac -ac 2 -ar 44100 -b:a 192k -shortest -movflags +faststart out/zhiban-v8.mp4
```

## 验收（机器可证「没剪过」）

```python
# 成片音轨 vs 原曲前 N 秒
r = np.corrcoef(src[:n], out[:n])[0, 1]      # ≥ 0.999 → 通过（v8: 0.99978）
resid = out[:m] - k * src[:m]                  # 残差 rms < −45 dB（v8: −47 dB）
```
- 逐小节 RMS 的「起伏 5.9 dB」是原曲引子→drop 的设计，**不要**拿去和 v7 的 std 0.32 比「平不平」；
- drop 位置对锚词：第 8 小节 = 17.01s；
- 视频流 md5 与 v6 相同：`ffmpeg -i x.mp4 -map 0:v:0 -c copy -f md5 -`。

## 为什么从 0s 起而不是从 `bars[0]`（2.079s）

`beatgrid.json` 的 `bars[0].start_ms = 2079`。从 `bars[0]` 起，原曲 drop（第 8 小节）会落成片 14.88s，比锚词早 1 小节；**从 0s 起**（把那 2 秒前奏也放进来），drop 正好落 17.01s。素材自带的巧合，别剪、也别对齐 `bars[0]`。
