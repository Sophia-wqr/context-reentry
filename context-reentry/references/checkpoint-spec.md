# Checkpoint specification

Use UTF-8 JSON. Keep each checkpoint to one reusable conclusion and use the same `id` across all artifacts. The renderer composes that conclusion into a scrollable page; it is not constrained to a single 1600×900 frame.

When `--output-root` is omitted, the renderer writes inside the current workspace at `./outputs/Context/<project>/`. Pass `--output-root` to choose another folder inside the workspace. The renderer does not discover or write to Obsidian.

## Common fields

| Field | Required | Meaning |
| --- | --- | --- |
| `id` | yes | Stable ID such as `CP-001` |
| `project` | yes | Human-readable task or conversation name |
| `title` | yes | Image title, preferably no more than 24 Chinese characters |
| `summary` | yes | One-sentence conclusion, not a topic label |
| `visual_type` | yes | `data-overview`, `comparison-matrix`, `structure-map`, or `decision-checkpoint` |
| `created` | no | ISO date or datetime; renderer supplies local time when omitted |
| `trigger` | no | `explicit`, `stage_complete`, `before_switch`, or `resume` |
| `status` | no | `draft`, `confirmed`, or `superseded` |
| `previous` | no | Previous checkpoint ID |
| `evidence_boundary` | no | Scope and limits of the evidence in one sentence |
| `source` | no | Object containing `thread_id`, `turns`, and optional `links` |
| `next_actions` | no | Up to four short actions |
| `open_questions` | no | Up to four unresolved questions |
| `tags` | no | Up to six short navigation labels shown below the summary |
| `metrics` | no | Up to four verified headline values; omit when no real metrics exist |
| `blocks` | no | Up to four additional `table`, `bar-list`, or `note` sections |

## Routing

- Choose `data-overview` only when numeric magnitude or change is part of the conclusion. Supply exactly two primary panels; add a detail table only when it helps recover the result.
- Choose `comparison-matrix` when 3–4 comparable sources share the same questions and converge into one product or decision chain.
- Choose `structure-map` for a genuinely ordered process, conceptual skeleton, or causal chain. Supply 3–8 steps and mark no more than one `pivot`.
- Choose `decision-checkpoint` for the current working state. Keep confirmed results, evidence, open questions, and next actions separate.
- Do not fabricate numbers or extra cards just to resemble a dashboard. Default to `decision-checkpoint` when uncertain.

## Optional page sections

Use `metrics` only for verified values that materially orient the reader:

```json
"metrics": [
  {"label": "研究", "value": "4 篇", "note": "三篇开放全文，一篇出版商入口"},
  {"label": "核心链路", "value": "4 步", "note": "保存 → 提示 → 重建 → 判断"}
]
```

Use `blocks` to append supporting material after the result-specific sections. Keep the first screen and primary result useful without these blocks.

```json
"blocks": [
  {
    "kind": "table",
    "title": "原文与核验状态",
    "note": "链接指向官方页面或开放全文。",
    "columns": ["节次", "论文", "状态"],
    "rows": [
      ["6.1", {"text": "认知卸载元分析", "href": "https://example.com"}, "已核验"]
    ]
  },
  {
    "kind": "bar-list",
    "title": "高频来源",
    "unit": "链接数",
    "items": [{"label": "github.com", "value": 33}]
  },
  {
    "kind": "note",
    "title": "恢复提示",
    "body": "回来后先核验 6.4 的最终出版版本。",
    "tone": "action"
  }
]
```

For table cells, use either plain text or `{"text": "…", "href": "https://…"}`. Keep tables to 2–6 columns and 20 rows. Keep `bar-list` to 2–12 non-negative values. Use `note.tone` as `neutral`, `boundary`, or `action`.

## `data-overview`

```json
{
  "id": "CP-001",
  "project": "试稿修改器",
  "title": "文章分类与时间分布",
  "summary": "120 篇长文中，Skills/Prompt 是最大目标类，4 月发布量达到峰值。",
  "visual_type": "data-overview",
  "status": "confirmed",
  "evidence_boundary": "统计范围为 2026-01-12 至 2026-08-07 的 120 篇 X 长文；分类允许交叉。",
  "panels": [
    {
      "kind": "horizontal_bar",
      "title": "文章分类",
      "unit": "篇 · 多标签",
      "items": [
        {"label": "Vibe Coding 工具/产品", "value": 15},
        {"label": "Skills/Prompt 分享", "value": 25},
        {"label": "Agent workflow 搭建", "value": 13},
        {"label": "模型实测/对比", "value": 20},
        {"label": "其他", "value": 54}
      ],
      "note": "四类共覆盖 66 篇，其中 7 次为交叉归类。"
    },
    {
      "kind": "vertical_bar",
      "title": "月度发布量",
      "unit": "篇/月 · 峰值 22",
      "items": [
        {"label": "1月", "value": 11},
        {"label": "2月", "value": 12},
        {"label": "3月", "value": 17},
        {"label": "4月", "value": 22},
        {"label": "5月", "value": 16},
        {"label": "6月", "value": 19},
        {"label": "7月", "value": 19},
        {"label": "8月", "value": 4}
      ]
    }
  ],
  "next_actions": ["进一步拆分 54 篇“其他”文章，判断是否存在新的稳定类别。"]
}
```

Supported panel kinds are `horizontal_bar` and `vertical_bar`. Use 2–8 non-negative numeric items per panel. The renderer assigns the shared palette unless an item supplies a valid hex `color`.

## `comparison-matrix`

Use this type when the page must show both a horizontal comparison and the single logic chain that follows from it. Keep row text short; move abstracts and detailed limitations to Markdown or an explicit detail table.

```json
{
  "id": "CP-005",
  "project": "Context 产品设计",
  "title": "四篇论文如何收束为 Context",
  "summary": "外部化负责保存与重建任务现场，人仍保留理解、核验和最终判断。",
  "visual_type": "comparison-matrix",
  "status": "confirmed",
  "evidence_boundary": "四篇研究只支持设计约束，不是产品的直接效果试验。",
  "comparison_rows": [
    {
      "section": "6.1",
      "title": "认知卸载",
      "method": "META · 2 ANALYSES",
      "question": "外部工具能否改善记忆任务？",
      "finding": "通常提升表现并缩小差异；研究异质性极高。",
      "constraint": "保存目标、证据与进度；不能直接承诺产品效果。",
      "color": "#087C77"
    },
    {
      "section": "6.2",
      "title": "中断提示",
      "method": "EXPERIMENTS · 15 / 25",
      "question": "回来时提示上一步还是下一步？",
      "finding": "下一动作提示更有效；疲劳时优势更明显。",
      "constraint": "每张卡固定一条回来后的第一步。",
      "color": "#4CB3CF"
    },
    {
      "section": "6.3",
      "title": "动态恢复",
      "method": "DYNAMIC TASK · N=110",
      "question": "中断期间环境变化后如何重新进入？",
      "finding": "长中断后既要恢复记忆，也要重建当前现场。",
      "constraint": "显示新增、修改、失效与待确认状态。",
      "color": "#94B25A"
    },
    {
      "section": "6.4",
      "title": "理解负债",
      "method": "QUAL · 621 DIARIES",
      "question": "AI 产出快于人的理解会发生什么？",
      "finding": "缺少解释与核验会持续积累理解负债。",
      "constraint": "事实、推断、人工确认分层，并保留原文回链。",
      "color": "#D96750"
    }
  ],
  "chain": [
    {"section": "6.1", "label": "保存现场"},
    {"section": "6.2", "label": "提示下一步"},
    {"section": "6.3", "label": "重建状态"},
    {"section": "6.4", "label": "保留判断"}
  ],
  "product_boundary": "Context = 保存现场 + 指出下一步 + 显示变化；理解、核验与最终判断仍归人。"
}
```

Use exactly one chain item for each comparison row. Each row requires `section`, `title`, `method`, `question`, `finding`, and `constraint`; `color` is optional.

## `structure-map`

```json
{
  "id": "CP-002",
  "project": "试稿修改器",
  "title": "四类文章共用一条叙事生产线",
  "summary": "四类文章的差别不在骨架，而在作者身份和每一步采用的证据。",
  "visual_type": "structure-map",
  "status": "confirmed",
  "role": "第一人称亲历者：先把自己放进事件，再从过程里长出观点。",
  "formula": "亲历现场 → 制造冲突 → 找到线索 → 亲手实操 → 展示证据 → 给出判断 → 回到人的主体性",
  "steps": [
    {"phase": "起笔", "label": "我在场", "detail": "把抽象主题变成正在发生的个人经历。"},
    {"phase": "冲突", "label": "有问题", "detail": "交代不满、代价、信息差或悬念。"},
    {"phase": "线索", "label": "被触发", "detail": "说明这次探索从哪里开始。"},
    {"phase": "行动", "label": "亲手下场", "detail": "自己安装、搭建、开发或测试。", "pivot": true},
    {"phase": "证据", "label": "展开 Case", "detail": "用数字、截图、Prompt、代码或失败过程证明。"},
    {"phase": "判断", "label": "明确裁决", "detail": "说清好不好、值不值、适合谁及边界。"},
    {"phase": "升华", "label": "回到人", "detail": "回到判断、审美、创造力与主体性。"}
  ],
  "next_actions": ["分别标出四类文章在作者身份、实操证据和最终落点上的变化。"]
}
```

## `decision-checkpoint`

```json
{
  "id": "CP-003",
  "project": "Context 产品设计",
  "title": "阶段成果改为可滚动页面",
  "summary": "Context 的最小单位是一项阶段成果页面，而不是一张固定尺寸海报。",
  "visual_type": "decision-checkpoint",
  "status": "confirmed",
  "confirmed": [
    "页面可以在对话框中查看或从工作区打开",
    "同一成果同时保存 HTML、Markdown 与 JSON",
    "页面模块由成果结构决定"
  ],
  "evidence": [
    "数据成果适合分类和趋势图",
    "概念成果适合流程图或脑图",
    "历史任务已有两类真实案例"
  ],
  "open_questions": [
    "自动触发的最佳时机尚未实测"
  ],
  "next_actions": [
    "实现四种确定性页面组合",
    "用历史任务生成验收页面"
  ]
}
```

Each decision section accepts up to four strings. At least one section must be non-empty.

## Quality checks

Before presenting the artifact, verify:

1. The title states the result rather than merely naming the topic.
2. The summary could stand alone after a week-long interruption.
3. Counts, dates, and source scope match the conversation or files.
4. Open questions are not presented as confirmed results.
5. The HTML is readable at desktop and narrow widths, with no clipped text or broken interaction.
6. Research findings and product implications remain visually distinct when both are present.
7. The Markdown sidecar links the HTML and includes the evidence boundary and next action.
