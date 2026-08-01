---
title: "AgentHub: Multi-Agent Collaboration Platform"
excerpt: "An IM-style collaboration workspace that routes user goals through a Go orchestrator to ten specialist agents with A2A streaming."
collection: portfolio
permalink: /portfolio/agenthub/
---

AgentHub is a multi-agent collaboration platform designed around a complete, product-oriented execution path:

**React/TypeScript client → Go gateway → Go orchestrator → specialist agents → synthesized result → SSE stream back to the client.**

## What it does

Users submit a goal in an IM-style interface. The orchestrator validates and executes a plan, dispatches work to specialist agents, aggregates results, and continuously streams state and output back to the frontend.

## Engineering highlights

- **Ten specialist agents:** code, web, document, vision, context, test, review, security, deployment, and diff.
- **Flexible orchestration:** single-agent, ordered-parallel, and sequential execution modes with plan validation.
- **Open agent protocols:** A2A SSE streaming between services and AG-UI events toward the frontend.
- **Operational resilience:** service registry, health checks, fallback/retry, result synthesis, and mock/LLM execution modes.
- **Productized delivery:** five-service vertical slice, Docker-based deployment, and automated tests.

<div class="tech-tags"><span>Go</span><span>React</span><span>TypeScript</span><span>A2A</span><span>AG-UI</span><span>SSE</span><span>Docker</span></div>