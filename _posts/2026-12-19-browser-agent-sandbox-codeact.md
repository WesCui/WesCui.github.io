---
title: "Browser Agent 的受限沙箱代码执行与控制台自愈"
date: 2026-12-19
series: agent
permalink: /posts/2026/12/browser-agent-sandbox-codeact/
tags: [AI 智能体, 浏览器自动化, CodeAct, 沙箱]
excerpt: "把重复的逐点工具调用升级成受限 Node.js 沙箱内的批处理脚本，拆解 API 暴露边界、控制台报错分类自愈和不可逆操作暂停。"
---

**导语**　传统 Browser Agent 按“看一眼页面 → 调一次 click/type → 再看一眼页面”循环推进。遇到需要翻 15 页表格、逐行核对并批量填写的场景，几十轮大模型往返既慢又贵。我们引入了**受限 Node.js 沙箱批处理（CodeAct 模式）**，让模型一次下发小段受控脚本完成重复流程，配合结构化控制台报错采集做局部自愈，将原本约 **2 小时** 的重复操作压至 **30 分钟以内**。本文记录这套执行层的隔离边界、自愈分类和防死循环控制。

## 1　背景

单步工具调用（One-Tool-Per-Turn）适合探索未知页面，但在真实企业办公流程里很快会撞上四个瓶颈：

1. **模型往返次数被机械循环放大。** 表格里有 50 行待核对数据，每勾选一行或翻一页都要完整重跑一次 LLM 推理，绝大多数耗时花在网络等待和重复序列化上下文上。
2. **上下文窗口被中间数据撑爆。** 把 50 行的字段全吐到对话历史里再让模型做汇总计算，既消耗大量 token，又容易在算术和漏行上出错。
3. **脚本偶发报错后整段重来代价高。** 页面某个异步列表多加载了 200 ms、或者某一行缺少某个可选列，如果直接把整段脚本判死并从头重跑，前面已经填好的几十行会全部白费。
4. **直接放开脚本执行存在明显安全风险。** 如果允许模型在宿主机运行任意 JS/Python，文件读取、环境变量泄露或越权发 HTTP 请求都会失控。

设计目标是：**把“高频重复动作与确定性计算”下沉到受限沙箱脚本中跑，把“异常判断与不可逆确认”留给模型和人工。**

## 2　受限沙箱的 API 暴露边界

不要把完整的 CDP 连接、原始 Playwright 对象或 Node.js 系统模块直接暴露给模型生成的脚本。我们在隔离的 Node.js 沙箱进程（配合 `vm` 隔离上下文、独立超时与内存上限）里，只注入一组极窄的业务原语 `pageApi`：

<figure class="timing">
  <div><b>沙箱调用链</b><span>模型生成脚本</span><span>AST 静态检查</span><span class="changed">受限 Node.js 沙箱</span><span>pageApi 代理</span><span>CDP 执行器</span></div>
  <figcaption>图 1　脚本无法直接访问文件系统、环境变量或任意外网；所有页面操作必须经由宿主侧的 pageApi 代理校验。</figcaption>
</figure>

| 能力类别 | 沙箱内允许 | 沙箱内禁止 |
| --- | --- | --- |
| 页面读取 | `snapshot()`, `queryRows()`, `getText(ref)` | 裸执行任意跨域 `fetch`、窃取 `document.cookie` |
| 页面操作 | `click(ref)`, `fill(ref, val)`, `scroll()`, `waitFor()` | 未经审批的提交/删除类动作（由代理层拦截） |
| 数据处理 | 纯 JS 过滤、分组、求和、结构化结果返回 | `fs`、`child_process`、`process.env`、`net` |
| 运行预算 | 单次脚本最长执行时间与最大动作步数 | 无限 `while(true)` 循环或无上限翻页 |

**所有动作配额在宿主代理层计数，而不是相信脚本自己写 `for` 循环上限。** 每次脚本调用 `pageApi.click` 或 `pageApi.fill`，宿主侧都会递增步数计数器并校验 `snapshot_id`；超出单次预算（例如 100 步或 90 秒）立即中断并把当前进度返回给模型。

## 3　把“检查点”写进批处理脚本

批处理最怕跑到第 42 行报错，重跑时把前 41 行重复点一遍。在给模型的脚本规范里，要求对每一条业务记录维护幂等跳过逻辑，并把已处理的主键列表通过 `pageApi.checkpoint(key)` 回传给宿主持久化：

```js
// 模型在受限沙箱中生成的批处理片段示意
const doneKeys = new Set(await pageApi.loadCheckpoints());
const rows = await pageApi.queryRows({ tableRef: "e8" });
const summary = { processed: 0, skipped: 0, failed: [] };

for (const row of rows) {
  if (doneKeys.has(row.billNo)) {
    summary.skipped++;
    continue;
  }
  await pageApi.fill(row.amountRef, row.expectedAmount);
  await pageApi.click(row.saveDraftRef);
  await pageApi.checkpoint(row.billNo);
  summary.processed++;
}
return summary;
```

这样做之后，哪怕第 42 行因为网络抖动失败，修复后重跑脚本时前 41 行会自动跳过，不会重复写入。

## 4　控制台报错采集与分类自愈

脚本执行失败时，只把一行 `Error: element not found` 抛给模型，模型往往只能盲猜重来。我们在宿主代理层同时采集四类现场信息打包返回：

1. **脚本堆栈与出错行号**（对应模型刚生成的代码位置）；
2. **浏览器 Console `error` 与未捕获异常**（通过 CDP `Runtime.consoleAPICalled` / `Runtime.exceptionThrown` 捕获）；
3. **最近几条失败的网络请求状态码**（通过 `Network.responseReceived` 过滤 `>= 400`，屏蔽敏感请求头）；
4. **出错瞬间的局部 AX Tree 增量快照**。

拿到现场后，按错误类别决定是否允许自动修复，而不是一股脑重试：

| 错误类型 | 典型信号 | 处置策略 |
| --- | --- | --- |
| 脚本语法 / 引用字段错 | `TypeError` / `ReferenceError` | 喂回出错行与当前快照，允许模型局部修正脚本 |
| 异步渲染未就绪 | 目标 `ref` 过期或暂不可见 | 宿主自动刷新快照，提示补充 `waitFor` 条件 |
| 业务校验失败 | 页面弹出红字提示、接口返回 `400/422` | 停止重试该行，记录失败原因跳过或交人工处理 |
| 登录态失效 / 权限不足 | 接口返回 `401/403` 或跳转登录页 | **立即终止自愈**，挂起任务等待用户重新鉴权 |

**自愈必须设硬重试上限**（例如同一类错误最多自动修正 2–3 次）。超过上限仍失败时，立刻退出代码执行模式，切回单步探索或人工介入，防止 Agent 在一个坏页面上反复改脚本烧光 token。

## 5　不可逆边界与适用场景

**批处理脚本只负责“准备、核对、草稿保存”，不越过不可逆边界。** 只要 `pageApi.click` 命中的是最终提交、审批通过、批量删除或资金划转控件，代理层直接抛出 `NeedHumanConfirm` 挂起执行，由用户核对 `summary` 汇总后再手动放行。

并不是所有任务都该写脚本。如果整个任务只需点两三次按钮、或者每一步跳转的页面结构完全不可预测，直接单步工具调用反而比“先写脚本再调试”更快。批处理沙箱最适合**结构重复、数据量大、包含算术或字段比对**的流程。

## 6　总结

1. **用受限沙箱承接重复动作与确定性计算。** 既砍掉大量 LLM 往返轮次，又避免把大表格全塞进上下文。
2. **安全隔离和步数预算放在宿主代理层。** 只暴露极窄 `pageApi`，配合检查点保证失败重跑不重复操作。
3. **自愈先分类再重试。** 收集脚本堆栈、Console 报错和 HTTP 4xx/5xx 现场；鉴权失效和业务校验错误立刻停手，不盲目循环。
