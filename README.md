# context-checkpoint-v0.3

一个面向 Codex 的阶段成果可视化 Skill：把长对话中的已验证结论、证据边界、结构关系和下一步动作，整理成可恢复的 HTML 页面、Markdown 旁注和 JSON 规格。

## 能做什么

- 生成离线可打开、可滚动的响应式 HTML checkpoint 页面
- 将研究比较、证据链、结构图、决策状态和关键词统计结构化
- 明确区分原文发现、产品推论、开放问题与下一步动作
- 支持从 JSON 规格重新生成页面，便于迭代和复盘
- 默认只写入当前工作区，不自动写入 Obsidian

## 目录

```text
context-checkpoint/
├── SKILL.md
├── agents/openai.yaml
├── assets/
├── references/checkpoint-spec.md
└── scripts/
```

## 使用

将 `context-checkpoint/` 安装到 Codex 的 skills 目录，然后在长对话中要求 Codex 保存阶段成果、生成可视化 checkpoint，或把一组来源整理为对比表和证据链。

HTML 渲染器默认把结果写入当前工作区的 `outputs/Context/`；它不会自动发现或写入 Obsidian。

## 校验

在发布前运行 Codex Skill 校验器：

```bash
python3 <skill-creator>/scripts/quick_validate.py context-checkpoint
```

当前发布版本：`v0.3`。
