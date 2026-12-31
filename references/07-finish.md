# 07 · N6 成片放行：混音、看板、发布

## 1. 问题看板（贯穿全流程，不是到 N6 才有）

`review/board.jsonl`：一行一个问题，**所有阶段的批注都进这里**——这是文章踩过的坑：成片出完才发现一个事实错误没被修正，又回头改+渲+审。

```json
{"id": "r-0007", "stage": "N4", "target": "kf-012", "sentence": "c03-s007",
 "type": "meaning", "note": "画面讲复利，口播在讲亏损，曲线反过来。",
 "status": "open", "owner": "art", "reply": "", "created_by": "user", "created_at": "2026-10-20"}
```

- `stage`: N1–N6；`type`: `meaning|content|style|layout|motion|asset|voice|compliance`；`status`: `open|fixed|closed|wontfix`。
- agent 修完把 `status` 改 `fixed`，在 `reply` 写怎么改的；**用户复查后才 `closed`**。
- 任何 `type in (meaning, content, compliance)` 且 `status=open` 的条目都会拦住 N5/N6 门。
- 每周（或每章结束）把 board 汇总一次：open 数、各类型分布、平均关闭轮次；发布后回看哪类问题最多（文章：用来迭代流程本身）。

## 2. 混音

统一在时间轴上做（**不要各段带音轨**）：

| 轨 | 响度目标 | 处理 |
|---|---|---|
| 旁白（主） | -14 LUFS，真峰 ≤ -1 dBTP | 逐句拼接 + 句间静音；词间紧、句间 0.2–0.3s |
| 配乐 | 旁白下 -18 ~ -20 LUFS；无旁白段可提到 -16 | 旁白出现时自动侧链压低 4–6 dB，过渡 0.3s |
| 音效 | 比配乐高 3–6 dB，短促 | 只挂动作点（出现、切换、数字滚动、冲击）；一段 ≤2 个 |

ffmpeg 混音参考（完整时间轴：旁白 concat → 与配乐 sidechain → 混入音效）：

```bash
# 1) 旁白轨（按 timeline 的句起点放置）
python3 $T/scripts/build_timeline.py --project $P --voice-mix      # 产出 out/narration.wav
# 2) 配乐侧链压低后混合
ffmpeg -i out/narration.wav -i bgm.wav -filter_complex \
 "[1:a]volume=0.35[bg];[bg][0:a]sidechaincompress=threshold=0.05:ratio=6:attack=20:release=300[bgd];[0:a][bgd]amix=inputs=2:duration=first:normalize=0" \
 -c:a aac -b:a 192k out/mix_pre.wav
```

- 配乐**逐首核许可**（见 [08](08-compliance.md)），片尾按许可要求署名。
- 音效优先本地算法合成（正弦/噪声包络，零版权），避免第三方素材风险（chao-remotion 的做法）。

**本技能的收尾脚本（实测链路）**：

```bash
python3 $T/scripts/build_timeline.py --project $P --voice-mix   # out/narration.wav
python3 $T/scripts/make_ass.py --project $P                     # out/captions.ass（烧录用）
python3 $T/scripts/build_final.py --project $P                  # out/final.mp4（+out/mix_audio.wav）
```

`build_final.py` 内部：旁白 `acompressor` + 两遍 `loudnorm`（I=-14, TP=-1）→ 配乐（若 `audio/bgm.wav` 存在）先 -19 LUFS 再侧链压低 → `amix` 混入 `audio/sfx.wav` → 量综合响度并线性补到 -14 → `alimiter=limit=0.80` → 直拼分段 + 烧 ASS + libx264 编码。实测成片：**-14.0 LUFS / 真峰 -1.5 dBFS**。`--draft` 出 720p 审阅版，`--no-burn-subs` 可跳过烧字幕。
- **响度参照**（[12](12-benchmark.md) §1）：头部知识视频实测 −13.6 ~ −17.2 LUFS；−7 LUFS 的短平快素材流不要学（会被平台再压限、长听疲劳），−22 LUFS 偏轻观众要手动调音量。守住 **−14 ±1 / TP ≤ −1.0**。
- **成片对标自查**：`python3 $T/scripts/bench_scan.py out/final.mp4 --out out/bench` —— 输出响度/停顿/切点/镜头分位与联系表，可和任何本地参考片放一起比（`bench_scan.py a.mp4 b.mp4 --out bench`）。
- 烧字幕字体目录：`video/assets/fonts/` 或 `assets/fonts/`（放 Noto Sans CJK / 得意黑等 OFL 字体文件）。

### 2.0 选曲先行：这一类片子实际在用什么音乐（先查清，再决定自制还是买授权）

实测抽样（B 站知识区/社会观察、人物解说、教育议题类热门的配乐来源；来源：UP 主公开 BGM 歌单、热门片尾曲单、纪录片原声带）：

| 情绪位置 | 高频出现的曲目/作者（华语知识区） | 音响特征 |
|---|---|---|
| 开场/收尾（留白、讲述） | 石进《夜的钢琴曲五》《夜的钢琴曲四》；李闰珉《River Flows in You》《Kiss the Rain》；Pianoboy《The Truth That You Leave》 | 单钢琴为主，60–76 BPM，弱起音、长混响，A 小调/五声音阶，旋律短句反复 |
| 家国/社会/教育叙事（中段抬升） | 王备《航拍中国》系列（`Intro` / `02-2` / `结尾钢琴`）；中宣部/央视纪录片类弦乐 | 弦乐主奏 + 钢琴/大提琴，开阔五声旋律，不做鼓点或只用军鼓滚奏 |
| 分析/论证（需要推进感） | Ludovico Einaudi《Experience》《Nuvole Bianche》《Una Mattina》；Ólafur Arnalds（《Near Light》《1440》）；Goldmund / Fabrizio Paterlini | 钢琴固定分解音型（ostinato）+ 弦乐逐层叠加，80–100 BPM，机械但克制 |
| 沉重/代价/反思段 | 坂本龙一《Merry Christmas Mr. Lawrence》；久石让《Summer》（慢版）；Max Richter《On the Nature of Daylight》 | 大提琴/低音弦 + 钢琴，小调下行，长音撑底，少鼓或无鼓 |
| 教育题材专用感 | Varqa Buehrer《Examination（高考）》；各类「高考/考研/毕业」题材片中的校园钢琴 | 上行分解和弦 + 少年感旋律，略带胶片颗粒 |
| 提气/燃（结语或片尾） | Ivan Torrent《Human Legacy》《Before I Leave This World》；Audiomachine 类预告片弦乐 | 弦乐齐奏 + 低频鼓，只适合最后 10–20 秒，整片用会「油」 |

- **这类片子的共同点**（比具体曲名更重要）：① 钢琴 + 弦乐是底色，电子鼓/合成 lead 很少；② BPM 60–100，段落靠「加配器」而不是「加鼓」推；③ 每章换一个动机，但主旋律重复回来，让观众记得住；④ 旁白频段（1–4 kHz）留空，配乐始终低于人声 6–10 dB；⑤ 结尾一定收在钢琴/弦乐大调式的解决，而不是停在悬置和弦。
- **授权分层（不要直接搬运热门曲）**：上表几乎全是商业版权（唱片公司/影视原声），B 站大量 UP 主属于未授权使用，会被 Content ID / 平台限流或下架风险。合规路径：
  1. **订阅制曲库**：Epidemic Sound / Artlist / Soundstripe / Musicbed（全库自有版权，订阅期内发布永久授权，个人档约 US$8–15/月）；
  2. **CC 协议**：Scott Buckley（CC-BY，管弦/纪录片向，最适合本类）、Kevin MacLeod（incompetech，CC-BY）、Pixabay Music / Free Music Archive（逐曲核协议，注意 CC-NC 不可商用）；国内耳聆网（CC0/CC-BY/CC-BY-NC）、爱给网（需逐条看协议）；
  3. **自制（`scripts/synth_audio.py`）**：零版权风险、可按章节精确对齐，适合量产与自动化；代价是音色质感不及实录钢琴/弦乐。
- **决策建议**：正片正片若要走「纪录片质感」，优先从 Scott Buckley CC-BY 或订阅曲库里挑 1 支钢琴/弦乐主曲做全片主题（剪三段：前奏/中段变奏/结尾），再叠自制音效；若要求零外部素材与完全可控，再退回自制编曲（`assembly` 主题动机 + 逐章加配器）。
- **验收仍按 §2.1 的自检数据**：LRA ≥ 4 LU、分章 RMS 阶梯、旁白响度 -14 LUFS / 配乐 -19 LUFS 侧链，与自制还是外购无关。

> **Vibe 知识大赏类片子的默认配乐**：《We Never (Remix)》（113 BPM，小调，成片从曲目 4.22s 的小节线起播）。用外部曲目时务必按 [16 卡点](16-beat-sync.md) 走：`beat_grid.py` 测网格 → `bgm_bed.py` 按小节线铺床 → `build_timeline.py --timeline` 量化时间轴；版权风险与替身方案见 16 §16.6。

### 2.1 自制配乐：章节叙事编曲（`scripts/synth_audio.py` 模板）

反例（v1 实测）：208s 全片同一组 4 小节 Am–F–C–G 循环、正弦 pad、整片同一密度 → 实测 **LRA 1.3 LU**、长听发木。v2 改成「按章节分段编曲 + 六种编曲型 + 刻意主题」，实测 **LRA 4.4 LU**，分章 RMS 阶梯 c1 −23.0 → c5 −19.0 → c6 −22.0 dBFS。

**六种编曲型**（`CHAPTER_CFG` 每章选一个；96 BPM，A 小调 → 末章 C 大调）：

| style | 叙事位置 | 配器 | 章均电平 |
|---|---|---|---|
| `night` | 开场钩子（留白） | 慢起暖 pad + FM 电钢动机 + 时钟 rim 滴答 + 底噪，无鼓；后段才进长音 sub / 贝斯 / 沙锤 | −23 LUFS |
| `lab` | 原理/实验段 | 木槌固定音型（8 分）+ 半拍 kick + rim + 8 分 hat；`lift_bar` 后转 4 拍 kick + 16 分 hat + 8 分贝斯 | −22 |
| `groove` | 现象/机制段 | 4 拍 kick（0 / 1.5 / 2 / 3.25）+ 军鼓&拍手 + 16 分 hat/shaker + 贝斯切分 + 16 分 pluck 琶音 + 主旋律 | −20 |
| `build` | 最长章节（>40s） | 5 个 phase：分解（电钢+sub+2 音木槌）→ 半拍 → 4 拍构建 → 落拍全奏 → 抽空 | −23 → −19 → −23 |
| `drive` | 最紧张段（峰值） | 全编制 + 高八度 E5 长音 + 8 分贝斯八度跳 + 16 分 hat + 末尾 fill（军鼓 16 分渐强 + 通鼓下行） | −19 |
| `resolve` | 收尾/解决 | 转关系大调 I–V–vi–IV（C–G/B–Am7–Fmaj9），电钢+钟琴主题，轻 kick/沙锤/木槌，末小节钟声琶音 + 渐弱 | −22 |

**写作规则**
- **和声服务叙事**：`hook_c`（`drive` 主题）每轮都落在 E7 的 G# 不解决，到下一轮才知道是「差一点」；末章 `resolve` 才解决到 Cadd9。旋律用同主音五声（A C D E G）就能盖住 Am–F–C–G 四个和弦，别的进行要逐小节核对和弦音。
- **每章一个记忆点**：`night` 是时钟滴答 + 电钢；`lab` 是木槌；`drive` 是 `hook_c`；`resolve` 是钟声主题（与 `night` 同动机、换大调）。
- **段间不写死拍点**：章节起止常不在小节线上（如 29.4 / 70.02 / 178.36），段落按「章首对齐重新起拍 + 截到下一章起点」写，别用全片统一 bar 网格，否则鼓点永远慢半拍落在章首之后。
- **填章间空隙**：timeline 里章尾到下一章首常有 1.2s 空档；段落要延伸到 `下一章 start`，让鼓/琶音一直走进 riser，否则会出现 −36 dB 的 1s 空窗（实测踩过）。末小节留 1–2 拍加 fill / 电钢 pick-up。
- **转场**：章首前 2.0–2.4s 放 `fx_riser`（噪声分段带通交叉淡化 + 上扫正弦），章首那一刻放 `fx_impact`（34Hz 下扫 + 短噪声冲击）。与 SFX 的 `whoosh`（峰值在章首）分工：whoosh 管高频，impact 管低频，别再用一个 whoosh 承担所有转场。

**混音（`mixdown` 已实现，改参考段即可复用）**
- 分轨按参考段 RMS 定标（参考段 = 全编制章，末章单独定 keys）：drums −16 / bass −18.5 / pad −21 / lead −21.5 / arp −23 / keys −21 / air −50 dBFS；这样段内强弱保留、段间阶梯由编配决定。
- kick 侧链泵感：pad 0.50 / bass 0.45 / arp 0.22 / keys 0.15（attack 即时，τ 85ms，0.6s 恢复）。
- 合成 IR 混响（RT60 2.4s、阻尼 5.2k、18ms 预延迟）+ 附点八分乒乓延迟（arp 0.30 / lead 0.24）。
- 母带：30Hz 高通 → `+0.30 × HP(2.5k)` 临场感轻抬 → `tanh` 轻削波 → 25ms 淡入 / 2.2s 淡出 → 自归一 **−19.0 LUFS**（`build_final.py` 侧链前还会再线性归一次，双保险）。

**无耳朵时的自检（数据代替试听）**
1. `ffmpeg -i audio/bgm.wav -filter_complex ebur128=peak=true -f null -` → **LRA ≥ 4 LU**（< 3 就是整片一个密度）、TP ≤ −5 dBFS。
2. 0.3s 窗分章 RMS：阶梯应从开场到峰值单调上行（允许末章回落）；章界 −1.2s ~ −0.3s 不应比章均电平低 10 dB 以上（有深谷 = 空窗）。
3. 频段分布：开场高频应为暗（2–8k 比全奏低 4 dB 以上），峰值章 >8k 能量回来（hat/shaker）；若 peak 章 2–8k 也低于 −20 dB 相对总能量，说明整片过暗，加弦/主奏泛音或提 2.5k 抬升量。
4. 立体声：L/R 相关 0.6–0.8、side/mid 约 −8 ~ −5 dB；相关 > 0.95 是单声道，< 0.4 低频会相位打架（检查 bass/kick 是否居中）。
5. 复测成片：bgm −19 → 侧链后约 −22 LUFS → 成片 −14.0 ±0.3 LUFS / TP ≤ −1.0 dBFS。

## 3. 全片审阅版与交付版

| 版本 | 分辨率 | 用途 |
|---|---|---|
| 草渲（N5） | 720p 或半分辨率 | 按章审，快 |
| 全片审阅版 | 720p，带旁白+配乐+音效 | N6 从头到尾看一遍；给 GPT/另一模型挑错 |
| 交付版 | 1080p（或 4K）30/60fps | 发布；发完不再改 |

```bash
python3 $T/scripts/build_timeline.py --project $P --concat --all --video out/review.mp4   # 审阅版
# 交付版：按项目设置渲染并封装音轨
```

**N6 看什么**：整片连起来顺不顺、前后有没有对不上、明显的渲染异常、音画是否同步、事实与来源是否一致（再看一遍关键数字）、片尾署名是否齐。

## 4. 通过门（N6）

```bash
python3 $T/scripts/check_project.py --project $P --final
```

- 六节点 `approvals.json` 全部有记录（快车道除外）。
- `board.jsonl`：`meaning/content/compliance` 无 open；其他类型 open 需注明「可带病发布」。
- `qa_frames.py` 对全片无 FAIL；`check_project.py` 的合规清单全 PASS。
- 成片 `out/final.*.mp4` 存在，`ffprobe` 的分辨率/帧率/时长与 `project.toml` 一致（±15% 时长窗）。
- 字幕 srt/vtt 与成片同目录同名；封面、标题、描述、章节时间点已备好 `out/publish.md`。
- **成片复检做过一遍**（见 [11 §3.5](11-pitfalls.md)）：每 4s 抽帧扫全片 + 可疑点原分辨率复核；修完重跑 `qa-*.json` 与 `--final`。
- 用户点头后才执行发布动作。

## 5. 发布

`out/publish.md` 模板：

```markdown
# 标题候选（3 个）
1. …
# 简介（含章节时间点）
00:00 钩子
01:20 第二章…
# 标签 / 封面
# 平台差异
- B 站：…（封面 16:9、分P/合集、简介换行）
- 抖音/视频号：…（竖屏裁切安全区、标题更口语）
- YouTube：…（章节必须从 00:00、英文标题）
```

- 上传、填表、存草稿可以交给 agent（Computer Use 或平台 API），**点发布由人做**。
- 多平台发布前对齐：竖屏版需要单独做「居中裁切 + 安全区」版本，不要拿横屏硬裁。
- 发布后 72 小时看数据：点击率、前 30 秒留存、平均播放百分比；把「哪一段流失最多」记回 board，作为下一集立项输入。

## 6. 归档

- 目录按 `series/<系列>/vN/` 或 `out/final.<lang>.vN.mp4` 命名；`v` 号在每次发布后 +1。
- 归档包应含：成片、字幕、封面、publish.md、`timeline.json`、`storyboard.yaml`、`style-spec.md`、`elements.yaml`、来源清单 `research/sources.md`、许可清单。
- 写 `CHANGELOG.md`：这一版改了什么（哪句、哪段）、数据源变化、合规变化。

## 7. DeepSeek 用法

- 全片终审：换一个干净会话，给 `final.mp4` 的抽帧联系表（每 5–10 秒一帧，分批发）+ narration，让它找「音画不一致 / 数字打架 / 字幕错字」，输出 JSON 问题表；**人复核**后写 board。
- 审阅不能代替人：模型看不到节奏快慢和情绪，只看得到帧与字。
- 发布文案：flash 思考 medium/high 各出 3 个标题候选；别用夸张标题党（误导性标题会伤长期账号权重）。
