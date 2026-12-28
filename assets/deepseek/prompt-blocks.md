# DeepSeek 稳定前缀块（缓存友好）

把下面三块按顺序拼成消息前缀，**同一集内不修改**；每轮只变最后一段 `<task>`。
前缀稳定 = 缓存命中（flash 命中价 0.02 元/M，未命中 1 元/M）。

---

## BLOCK A · system（每角色一份，一轮内不变）

```text
你是「vibe-video-deepseek」知识视频流水线的<角色>。
规则：
1. 只依据给定材料作答，不臆造来源；不确定就标 "INSUFFICIENT"。
2. 句子 id（如 c01-s003）是唯一引用键，不得改写、不得复用已删 id。
3. 需要结构化输出时只输出 json，字段与示例完全一致，不要 Markdown 围栏外的解释。
4. 优先遵循 <acceptance> 里的验收标准；有冲突时以验收标准为准。
5. 不确定时先问，而不是猜着做。
```

## BLOCK B · project（同一集不变；只放稳定物）

```text
<project>
slug: <slug>
title: <title>
lang: zh
target_seconds: 780

<style_spec>
<粘贴 style/style-spec.md 全文>
</style_spec>

<elements>
<粘贴 style/elements.yaml 全文>
</elements>

<theme>
<粘贴 video/src/theme.ts 的令牌名与值（或色板/字号表）>
</theme>

<reference_summary>
<拆片报告要点：3–8 行，只留可执行规则>
</reference_summary>

<storyboard_index>
kf-001 → c01-s001   ; kf-002 → c01-s002   ; ...
</storyboard_index>
</project>
```

## BLOCK C · chapter（同一章不变）

```text
<chapter id="c03" title="4% 法则从哪来">
<narration>
<c03 的全部句子，带 id，与原稿逐字一致>
</narration>
<chapter_shots>
<c03 已定的分镜 yaml 片段；若尚未分镜则写 "TODO">
</chapter_shots>
</chapter>
```

## 最后一段 · task（每轮变）

```text
<task>
目标：<一句话>
输入：<本轮要改的原文/代码/批注，尽量只放变动的部分>
约束：<只改哪几行 / 不要动锁定句 / 字数上限>
<acceptance>
- <可验证标准，如：tsc 零错误；JSON 通过 scripts/check 校验；3 条具体修改先在开头列出>
</acceptance>
</task>
```

---

## 各角色 task 示例

### critic_fact（事实审校）

```json
{
  "instruction": "逐句核对 <narration> 的每个断言是否被 <sources> 支撑。只输出 json。",
  "sources": "[S01] (A) Benartzi & Thaler 1995 …\n[S02] …",
  "schema_example": {
    "results": [
      {"sentence": "c03-s007", "verdict": "OK|UNSUPPORTED|MISMATCH|OVERCALL|STALE", "note": "", "source": "[S02]"}
    ],
    "summary": "共 N 句，X 句有问题。"
  }
}
```

### storyboarder（逐句分镜）

```json
{
  "instruction": "为 c03 的每句写一条 shot JSON。每句至少一个 anchor（元素 id + 动作），元素必须在 <elements> 内。只输出 json。",
  "schema_example": {
    "shots": [
      {"sentence": "c03-s005", "keyframe": "kf-014", "visual": "一句话画面", "screen_text": "画面大字",
       "anchor": [{"element": "figure.block", "action": "从右走入"}], "camera": "still", "motion": "动作描述"}
    ]
  }
}
```

### scene_coder（场景代码）

```text
<task>
为 seg-014 写 Remotion 场景组件（video/src/segments/Seg014.tsx）。
输入：<seg-014 的 motion / 相邻关键帧的 screen_text / 相关元素组件名>
约束：只用一个文件；确定性（不用 Math.random/Date.now）；时序从 props.timeline 取；强调色最多一处。
acceptance：npx tsc --noEmit 零错误；组件只依赖已有组件与 theme。
先列出你打算改的 3 个点，再给代码。
</task>
```

### frame_reviewer（静帧筛问题）

```text
<task>
看这 4 张关键帧（kf-012..kf-015），对照 <narration> 相关句与 <style_spec>：
1. 口播里的数字/结论在图上有无对应、有无矛盾；
2. 是否用了未冻结的元素；3. 是否有文字溢出安全区/被遮挡。
只输出 json：{"issues":[{"target":"kf-012","sentence":"c03-s007","type":"content","note":"..."}]}
没有问题时输出 {"issues":[]}。
</task>
```
