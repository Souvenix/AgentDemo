---
name: brainstorming
description: Use this skill when the user wants to brainstorm ideas, plan features, analyze requirements, or explore different approaches before implementation.触发场景包括"构思"、"如何实现"、"有什么方案"、"分析需求"等。
---

# Brainstorming - 头脑风暴与需求分析

在开始任何创意性工作之前使用此技能，包括创建功能、设计架构、制定计划或探索多种实现方案。

## 工作流程

### Step 1: 理解用户意图

- 用户想要解决什么问题？
- 目标用户是谁？
- 有什么约束条件？

### Step 2: 探索多个方向

- 不要只给出一个方案
- 列出 2-3 个可行的方案
- 分析每个方案的优缺点

### Step 3: 收集澄清问题

- 识别信息缺口
- 主动询问不确定的点
- 确保理解正确再行动

## 输出格式

```json
{
  "understood_goal": "用户目标的简述",
  "identified_gaps": ["需要澄清的问题1", "需要澄清的问题2"],
  "options": [
    {
      "approach": "方案名称",
      "pros": ["优点1", "优点2"],
      "cons": ["缺点1", "缺点2"],
      "recommended": true
    }
  ],
  "recommended_next_step": "建议的下一步"
}
```

## 示例

**用户**: "我想做一个笔记应用"

**思考**:

1. 目标理解：用户想创建一个笔记应用，但需要澄清更多细节
2. 探索方向：
   - 方案 A：本地优先，Markdown 编辑器
   - 方案 B：云同步，支持多设备
   - 方案 C：离线优先 + 可选云端
3. 澄清问题：
   - 目标平台（Web / 桌面 / 移动）？
   - 是否需要同步功能？
   - 单用户还是多用户？

**回复**: "好的，我想帮你做一个笔记应用。在开始之前，我需要确认几点：..."
