# 19. GitHub / npm 检索结论与 npm 版 vibe-knowledge-video 吸收

> 检索日期：2026-12-31 / 2027-01-01。用户提到的「DeepSeek Harness 插件生态中的 `vibe-video-generator V7.5`」在公开渠道查无同名，本文记录完整证据链，以及本轮从 npm 同名系 skill 吸收的硬纪律。

## 19.1 检索证据（四路交叉）

| 渠道 | 检索方式 | 结果 |
|---|---|---|
| GitHub Repositories API | `"vibe-video-generator"` / `in:name,description,readme` / `V7.5 dsh` / `org:deepseek-ai` | 精确名 6 条，均为同名无关项目（如 `harshil1712/vibe-video-generator` 是 Cloudflare Workers + Remotion 的网页生成器，1★，无 V7.5、无 DSH）；`V7.5 dsh` 0 条 |
| npm Registry | 精确包 `vibe-video-generator`、`dsh-vibe-video-generator`、`...-v7-5` 等 8 个变体 | 全部 HTTP 404；关键词搜索首屏是 `vibe-knowledge-video`、`vibe-video`、`@vibeframe/*` 等 |
| DSH 官方插件目录 npm 包 `dsh-plugin-catalog@2026.1231.44451`（18500 条） | 全量 JSON 扫描 `vibe-video-generator` / `vibe video generator` / `v7.5` | **0 命中**；`dsh-plugin-updates`（18420 条）同样 0 命中 |
| DSH 目录里的视频类条目 | 62 条命中过滤 | 最接近的是 `oceanz0312/dsh-lovideo`（已吸收进 v0.6.0）、`VeillessRose/dsh-ai-fastvideo`（341 条风格提示词）、`kingselyjoe/video-shotcraft-dsh`（152 张镜头配方卡）、`royrao2007/dsh-montagex`（161 工具） |

**结论**：`vibe-video-generator V7.5` 很可能是一个内部/本地改名的插件、群内流传的自定义版本，或把版本号与项目名记混了。公开可验证、且确实做「Vibe 知识大赏」类知识视频的是下面这个 npm 包。若用户能给出具体链接/截图，再按实际源码补一轮。

## 19.2 真正对口的 npm 包：`vibe-knowledge-video@1.0.0`

- 描述：`Vibe 知识大赏 | Agent Skill for Chinese short video scripts, beat-aligned storyboards, camera motion and export review`
- 结构：`skill/SKILL.md` + 8 份 `references/`（story/visual/audio/board/camera/motion/spec/review/intake）+ 7 个纯 Python 脚本（flow/board/accents/camera/motion/gate/accents）+ 6 个 unittest
- 设计核心：**一项目一待确认步骤**（`script → visual → sound → board → export`），SQLite 状态机 + 票号 + 音频 SHA256 指纹，任何上游改动撤回本级及后续确认；`EXPORT_ONCE` 只授权本次渲染，导出失败须 `reopen` 重问。

## 19.3 吸收对照表

| 上游纪律 | 本 skill 落地 |
|---|---|
| `board.py snap()`：按「阅读时间下限 + 全局最小切点偏差」做**排序前缀最优**吸附，而非逐句贪心就近 | 记入 `16 §16.3` 对照：本 skill 的 `quantize_timeline` 是「配音已合成后顺次往后推」，不能改 DP；但**无配音、按 cps 估时长的分镜**应优先用全局最优吸附。未来加 `--quantize-optimal` 模式 |
| `flow.py` 的 `audio_hash` / `voice_hash`：换曲或换旁白后自动撤回 sound 及后续所有确认 | **已落地**：`beat_grid.py` 输出 `source_sha256`；`check_project.py` N5 加 `_audio_fingerprint_check`，源音频指纹变了直接 FAIL「必须重跑 beat_grid → bgm_bed → build_timeline」，杜绝新曲配旧卡点 |
| `board.py` 首句钩子 `lengths[0] <= cps*2`（默认 cps=5 → ≤10 汉字，2 秒内建立冲突）；`story.md` 前 5 秒兑现一个信息、关键事实列 `sources` | **已落地**：`storyboard_lint.py` 加首句 >10 汉字 WARN；`05-storyboard.md` 补钩子与来源纪律 |
| `camera.py check_track()`：单次语义动作进度必须单调到 1，不允许回头/重播；`camera.md`「动作一次完成、停在结果供阅读，禁止取模重播和无关背景运动」 | **已落地**：`06-motion.md §3.5` 区分「主语义动作单调」与「持续环境呼吸」，并说明 `motion_sync.py` 的补动作只能用后者，不能用 `sin` 循环重播主动作 |
| `spec.md` 自测基准：120 BPM 脉冲 12 秒应检出 24 点，误差 ≤1 帧 | **已落地**：`16 §16.5` 加 `beat_grid.py` 的节拍自测基准 |
| `motion.py`：360×300 灰度、变化 >10 灰阶像素 <10 个记近静止；`pts_stats` 查 PTS 不规则 | 与本 skill `motion_sync.py`（5fps/长边160/差>8/面积>0.05%）口径互校，写进 `06 §3.6` |
| 逐阶段确认 + 票号 + `EXPORT_ONCE` | 本 skill 已有 N1–N6 门禁 + `review/approvals.json`，口径一致；不改现有审批流 |

## 19.4 未采纳（明确边界）

- **不引入状态机 SQLite**：本 skill 以工程目录文件为契约，多轮人工审片用 `review/board.jsonl` 与 `approvals.json`，状态机反而增加黑盒。
- **不把「无音乐 / 无旁白」当默认**：用户明确要求同类热门视频配乐 + 中文旁白，默认曲与 TTS 已固化在 `07 §2.0` 与 `16 §16.6`。
- **不套 DP 吸附到现有配音时间轴**：会移动已合成的配音起止点，破坏音画同步。
