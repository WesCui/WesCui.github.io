---
title: "营销活动多智能体平台"
excerpt: "采用 Runtime、Supervisor、Specialist 与 Domain Skill 四层架构，将自然语言需求转化为可澄清、可确认、可恢复的营销活动执行流程。"
collection: portfolio
permalink: /portfolio/agenthub/
---

这是一个面向复杂营销活动配置场景的多智能体协作平台。系统以统一对话入口承接用户需求，经由 Supervisor 完成意图识别与需求澄清，再将任务交给领域 Specialist 和可版本化 Skill 执行。

## 架构设计

平台采用四层职责划分：

1. **通用 Runtime：** 提供模型、会话、工具、Skill、工作流、上下文治理和遥测等基础能力。
2. **Supervisor 调度层：** 负责意图路由、需求澄清、计划确认、多专家执行与结果聚合。
3. **领域 Specialist：** 承接营销活动配置、页面设计和交付等垂直任务。
4. **Domain Skill：** 以 Markdown 与脚本沉淀领域知识、执行约束和外部系统操作流程。

层间使用 A2A 协议管理任务生命周期，面向前端使用 AG-UI SSE 传递文本、状态卡片与工具交互事件。

## 关键工程问题

- **跨协议事件语义：** 对齐 AG-UI、Agent 事件、A2A 任务与上游 SSE 的 partial、final、input-required 和 completed 状态。
- **人机协同：** 将澄清、计划确认、表单选择和重试统一建模为可挂起、可续轮的 HITL 状态。
- **长任务恢复：** 传输断开时优先使用订阅重连恢复实时流，并以消息轮询作为兜底；页面刷新后复用既有任务，而不是重新创建任务。
- **确定性控制点：** 在任务转交、终态判定和交付终点使用规则约束，降低模型偶发偏离流程造成的状态错误。
- **领域知识工程：** 将活动配置经验拆为独立 Skill，通过阶段化状态文件与显式终点提升流程的可审计性和可演进性。

## 当前边界

项目已形成主要代码链路与开发联调资产，覆盖需求澄清、活动配置、体验环境交付和说明书生成。正式审批、生产发布、完整监控告警和大规模生产验证不在当前公开能力范围内。

## 延伸阅读

- [从工具调用到领域 Skill：让智能体能力可复用、可治理](/posts/2025/04/agent-domain-skill-design/)
- [AG-UI 与 A2A 之间：多智能体流式事件如何保持语义一致](/posts/2026/05/agui-a2a-event-semantics/)
- [可恢复的长任务：SSE 断流、页面刷新与双路径恢复](/posts/2026/06/recoverable-long-running-agent-task/)

<div class="tech-tags"><span>Go</span><span>tRPC-Go</span><span>ADK-Go</span><span>A2A</span><span>AG-UI</span><span>SSE</span><span>HITL</span><span>OpenTelemetry</span></div>