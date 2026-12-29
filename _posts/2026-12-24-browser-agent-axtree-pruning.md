---
title: "浏览器 Agent 里的无障碍树裁剪与增量 Diff"
date: 2026-12-24
series: agent
permalink: /posts/2026/12/browser-agent-axtree-pruning/
tags: [AI 智能体, 浏览器自动化, CDP]
excerpt: "整页 DOM 噪声大且易导致点错控件。拆解 Chrome MV3 + CDP 链路里的 AX Tree 裁剪规则、跨框架引用编号、增量 diff 退回阈值和视觉兜底。"
---

**导语**　浏览器 Agent 常见的瓶颈并非推理能力，而是页面感知输入过长且噪声过高。本文记录在 Chrome MV3 + CDP 链路中，如何通过 **无障碍树（AX Tree）语义裁剪**、**跨 Shadow DOM/iframe 引用映射** 和 **增量 diff** 压缩每步上下文，同时配合受限沙箱批处理减少无效往返，并列出 AX Tree 明确覆盖不到的死角。

## 1　背景

企业后台表格页的原始 HTML 动辄数十万字符。即便改用 CDP 返回的无障碍树，仍存在四个问题：

1. **布局容器嵌套过深。** 大量无语义的 `generic` / `group` 节点稀释了有效控件占比。
2. **全量重传破坏前缀缓存并抬高成本。** 每次下拉展开或小弹窗变化都重发整页，大量 token 消耗在未变更区域。
3. **跨边界节点缺失或 ID 冲突。** 微前端、Shadow DOM 和多层 iframe 导致主文档 AX Tree 看不到弹窗或子表单。
4. **单步往返拖垮端到端耗时。** 批量勾选、逐行填表如果每点一次都问一次模型，整体耗时远高于操作本身。

## 2　AX Tree 裁剪与跨边界定位

### 2.1　三类裁剪规则

**裁剪目标不是尽量短，而是删减后模型仍能区分“这是哪个按钮、属于哪一行”。**

- **必须保留的锚点**：可交互控件（`button`、`link`、`textbox`、`combobox`、`checkbox`、`tab` 等）、带语义边界的容器（`dialog`、`form`、`table`、`row`、`navigation`）及可见标题。
- **直接丢弃的噪声**：`ignored: true` 节点、不可见元素（零尺寸或 `display: none`）、无 `name` 且不可交互的装饰性 `image` / `svg`。
- **压平的单子包装层**：自身不可交互、无 `name`、且只有一个子节点的 `generic` / `group`，直接将子节点上提，通常可砍掉一半层级。

```text
# 裁剪前
generic -> generic -> region "内容" -> generic -> table -> row -> cell -> generic -> button "提交"

# 裁剪后（保留 row 摘要，避免多行“提交”按钮无法区分）
region "内容"
  table
    row "差旅报销 · 2026-12"
      button [e12] "提交"
```

### 2.2　iframe、Shadow DOM 与快照版本号

**引用 ID 必须绑定快照版本和 frame 上下文。**

1. **iframe 按 frame 隔离**：通过 `Page.getFrameTree` 遍历子 frame 并挂载到宿主节点下。服务端维护 `ref -> (sessionId, frameId, backendNodeId)` 映射表，对外仅暴露短 ID（如 `e12`）。
2. **Shadow DOM 走 `backendDOMNodeId`**：传统 CSS 选择器在嵌套或 closed shadow root 中容易失效，直接通过 CDP 后端节点 ID 定位并滚入视口更稳定。
3. **禁止跨快照复用短 ID**：每次生成快照绑定递增的 `snapshot_id`。执行点击或输入前先校验 `snapshot_id` 是否过期；页面导航或重渲染后过期即刷新快照，避免把内容输进错误表单。

## 3　增量 Diff 与退回全量的阈值

相邻两步之间多数页面结构不变。按结构签名（`role + name + 状态位 + 父容器路径`）对比上一帧和当前帧，仅输出新增（`+`）、状态变更（`~`）和消失（`-`）三类行。

<figure class="timing">
  <div><b>全量快照</b><span>导航/路由切换</span><span>变更 &gt; 40%–50%</span><span class="changed">操作失败重同步</span><span>长会话定期锚点</span></div>
  <figcaption>图 1　增量 diff 仅用于局部变化；满足任一触发条件时直接退回全量快照，避免模型丢失全局状态。</figcaption>
</figure>

```text
@snapshot 7 -> 8 (url unchanged)
~ textbox [e4] "报销金额": "" -> "1280.00"
~ button [e12] "提交": disabled -> enabled
+ dialog [e31] "确认提交金额 1280.00？"
  + button [e32] "取消"
  + button [e33] "确认"
```

**两个场景必须主动退回全量：** 一是变更比例超过 40%–50% 或 URL 路径发生变化（如翻页、切路由），此时 diff 文本反而比全量更冗长；二是连续多轮 diff 后定期插入全量锚点，或在执行失败后立即重发全量，防止模型遗忘早期控件状态。

## 4　批处理执行与收益对比

裁剪和 diff 压低了单步 token，但对于“批量勾选、逐行读取汇总、固定顺序填表”等高频重复动作，**减少模型往返轮次收益更大**。

在受限 **Node.js 沙箱** 中开放封装好的页面操作 API（快照、点击、读取），允许模型一次下发小段批处理脚本，将原本约 **2 小时** 的逐点交互或重复操作压至 **30 分钟以内**。**不可逆的提交、审批和资金操作仍必须在脚本边界暂停并等待人工确认。**

## 5　AX Tree 覆盖不到的死角

| 页面类型 | 典型表现 | 推荐兜底方式 |
| --- | --- | --- |
| 虚拟滚动列表 | 视口外的数据行不在树中 | 封装“滚动 + 增量采集”为显式组合动作 |
| Canvas / 自定义绘图控件 | 树里只有空白 `canvas` 节点 | 切换截图与视觉定位路径 |
| 无 `aria-label` 的图标按钮 | 易被纯装饰规则误删 | 对有点击事件/光标样式的图标保留并附邻近上下文 |

## 6　总结

1. **语义裁剪保留行级上下文。** 去噪声和压平空层的同时，不能把控件与所在表格行、弹窗的归属关系切掉。
2. **用 `snapshot_id` 和 `backendNodeId` 保障定位准确。** 隔离 iframe 编号，拒绝过期引用直接落库或点击。
3. **增量 diff 与批处理各管一段。** 局部变化走 diff，高变化率及时退回全量；重复多步动作交给受限沙箱批处理。
