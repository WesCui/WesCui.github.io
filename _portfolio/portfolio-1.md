---
title: "AgentHub：多智能体协作平台"
excerpt: "一个即时通信式协作工作台，通过 Go 编排器将用户目标路由至十类专业智能体，并基于 A2A 协议实时返回执行过程。"
collection: portfolio
permalink: /portfolio/agenthub/
---

AgentHub 是一个围绕完整产品执行链路设计的多智能体协作平台：

**React/TypeScript 客户端 → Go 网关 → Go 编排器 → 专业智能体 → 结果合成 → SSE 流式返回客户端。**

## 核心能力

用户通过即时通信式界面提交目标。编排器负责校验并执行计划，将任务分发给专业智能体、汇总结果，并持续向前端推送状态与输出。

## 工程亮点

- **十类专业智能体：** 覆盖代码、网页、文档、视觉、上下文、测试、审查、安全、部署和差异分析。
- **灵活编排：** 支持单智能体、有序并行和顺序执行模式，并提供计划校验。
- **开放智能体协议：** 服务间采用 A2A SSE 流式通信，面向前端输出 AG-UI 事件。
- **运行韧性：** 具备服务注册、健康检查、降级重试、结果合成，以及 Mock/LLM 双执行模式。
- **产品化交付：** 完成五服务纵向链路、Docker 部署与自动化测试。

<div class="tech-tags"><span>Go</span><span>React</span><span>TypeScript</span><span>A2A</span><span>AG-UI</span><span>SSE</span><span>Docker</span></div>