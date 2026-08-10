# context-checkpoint

把长对话中已经形成的一项阶段成果，整理成可恢复的 HTML 页面、Markdown 旁注和 JSON 规格。

## 适合什么时候使用

- 保存已经形成的阶段结论
- 把研究比较整理成对比矩阵和证据链
- 把复杂讨论整理成结构图或决策状态
- 在切换对话、暂停任务或交接前保存对话现场
- 需要之后从 JSON 重新生成或迭代页面

## 不适合什么时候使用

- 普通短摘要或单个问答
- 没有持久化需求的文字润色
- 没有真实数据支撑的图表
- 要求它自动补全来源、数字或完成状态

它不会自动保存每一轮对话，不会自动恢复缺失上下文，也不会替你完成最终核验和判断。

## 输出物

默认写入当前工作区的 `outputs/Context/<project>/`：

```text
outputs/Context/<project>/
├── pages/<checkpoint-id>-<slug>.html       # 可滚动、离线可打开的主页面
├── checkpoints/<checkpoint-id>-<slug>.md   # 可搜索、可恢复的旁注
└── specs/<checkpoint-id>-<slug>.json       # 可重新渲染的规格文件
```

HTML 是主要阅读产物；Markdown 保存证据边界、来源和下一步；JSON 用于重新生成页面。默认不生成 PNG，只有在明确要求静态导出时才使用旧版渲染器。

## 页面类型

根据阶段成果的结构选择页面类型：

- `data-overview`：数字变化或数量关系构成结论时使用
- `comparison-matrix`：多个来源围绕同一问题比较，并收束为一个结论时使用
- `structure-map`：内容具有明确的顺序、层级或因果链时使用
- `decision-checkpoint`：保存已确认结果、证据、开放问题和下一步时使用

没有充分数据或有序结构时，优先使用 `decision-checkpoint`。页面只保留一个中心结论，不为填充版面添加图表。

## 使用

将仓库中的 `context-checkpoint/` 目录安装到 Codex 的 skills 目录，然后输入：

```text
使用 $context-checkpoint，把当前阶段成果整理成一个
decision-checkpoint，并保存 HTML、Markdown 和 JSON。
区分事实、推断、开放问题和下一步动作。
```

也可以直接把 [context-checkpoint/](https://github.com/Sophia-wqr/context-checkpoint-v0.3/tree/main/context-checkpoint) 目录交给支持 Agent Skills 的 Agent 安装。

适合的自然语言请求包括：

- 保存阶段成果
- 切换对话前生成 checkpoint
- 把一组来源整理成对比表和证据链
- 把复杂讨论整理成结构图或脑图
- 把真实数据整理成数据概览
- 把决策状态保存下来，方便之后恢复

普通短摘要、单个问答和没有持久化需求的文字润色不会触发这个 skill。

## 文件与渲染

Agent 根据 [checkpoint-spec.md](./context-checkpoint/references/checkpoint-spec.md) 创建 JSON 规格，通常先写入工作区的 `work/` 目录，再运行 HTML 渲染器：

```bash
python3 context-checkpoint/scripts/render_checkpoint_html.py \
  --input <checkpoint.json>
```

用户指定输出目录时，增加 `--output-root <workspace-output-folder>`。客户端支持在对话中展示 HTML 时，可以增加 `--fragment-output <thread-visualization-folder>/<slug>.html`。

## 事实与质量边界

- 不捏造数字、来源、证据或完成状态
- 分开记录事实、推断、开放问题和下一步动作
- 研究发现与产品推论保持区分
- 每个页面保留一个中心结论和 2–5 个有目的的区块
- 图表只在真实数据有助于表达结论时使用
- 不自动发现或写入 Obsidian 及其他外部笔记系统
- 交付前检查桌面和窄屏布局、文字换行、表格溢出、来源链接、交互和键盘焦点

## 目录

```text
context-checkpoint/
├── SKILL.md
├── agents/openai.yaml
├── assets/
├── references/checkpoint-spec.md
└── scripts/
```

## 校验

在发布前运行 Codex Skill 校验器：

```bash
python3 <skill-creator>/scripts/quick_validate.py context-checkpoint
```

当前发布版本：`v0.3`。
