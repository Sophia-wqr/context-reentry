# context-checkpoint

把长对话中已经形成的一项阶段成果，整理成可恢复的 HTML 页面、Markdown 旁注和 JSON 规格。

## 适合什么时候使用

- 保存一个已经形成的阶段结论
- 把研究比较整理成对比矩阵和证据链
- 把复杂讨论整理成结构图或决策状态
- 在切换对话、暂停任务或准备交接前保存当前现场
- 需要之后从 JSON 重新生成或迭代页面

## 不适合什么时候使用

- 普通短摘要或单个问答
- 没有持久化需求的文字润色
- 没有真实数据支撑的图表
- 要求它自动补全缺失来源、数字或完成状态的场景

它不会自动保存每一轮对话，不会自动恢复缺失上下文，也不会替用户完成最终核验和判断。

## 输出物

默认写入当前工作区的 `outputs/Context/<project>/`：

```text
pages/<id>-<slug>.html          # 可滚动、离线可打开的主页面
checkpoints/<id>-<slug>.md      # 可搜索、可恢复的旁注
specs/<id>-<slug>.json          # 可重新渲染的规格文件
```

HTML 是主要阅读产物；Markdown 保存证据边界、来源和下一步；JSON 用于重新生成页面。

页面根据成果形状选择四种类型：

- `data-overview`：数值概览
- `comparison-matrix`：研究比较与证据链
- `structure-map`：有序结构或概念骨架
- `decision-checkpoint`：当前已确认结果、证据、开放问题和下一步

## 使用

将仓库中的 `context-checkpoint/` 目录安装到 Codex 的 skills 目录，然后向 Codex 输入：

```text
使用 $context-checkpoint，把当前阶段成果整理成一个
decision-checkpoint，并保存 HTML、Markdown 和 JSON。
区分事实、推断、开放问题和下一步动作。
```

也可以将 [context-checkpoint/](https://github.com/Sophia-wqr/context-checkpoint-v0.3/tree/main/context-checkpoint) 目录交给支持 Agent Skills 的 Agent 安装。

详细字段和页面类型见
[checkpoint-spec.md](./context-checkpoint/references/checkpoint-spec.md)。

## 事实与质量边界

- 不捏造数字、来源、证据或完成状态
- 每个页面只保留一个中心结论
- 研究发现与产品推论必须分开
- 不自动写入 Obsidian 或其他外部笔记系统
- 不为了“看起来像 dashboard”而硬加图表
- 交付前检查桌面和窄屏布局、表格溢出、来源链接和交互可用性

## 校验

在发布前运行 Codex Skill 校验器：

```bash
python3 <skill-creator>/scripts/quick_validate.py context-checkpoint
```

当前发布版本：`v0.3`。
