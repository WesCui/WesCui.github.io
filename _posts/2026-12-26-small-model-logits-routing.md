---
title: "用小模型单步 Logits 做 Agent 路由：为什么不用生成式分类"
date: 2026-12-26
series: agent
permalink: /posts/2026/12/small-model-logits-routing/
tags: [AI 智能体, 模型路由, LLM 推理]
excerpt: "把路由判断从生成 JSON 改为单步前向传播读取候选 token logits，说明非对称代价、阈值标定、灰区回退和规则优先边界。"
---

**导语**　在浏览器 Agent 中，请求复杂度跨度极大：简单操作只需点一次按钮，复杂任务则需要跨多页核对和异常处理。我们用微调后的 **Qwen3-0.6B（LoRA）** 做前置路由，去掉自回归 decode、仅执行 **1 步 prefill** 读取候选标签 token 的 logits。路由准确率达到 **97.5%**，复杂任务误降级率为 **0%**，付费模型输入 token 下降 **43.2%**，整体任务 P50 从 **150s** 降至 **46.9s**。

## 1　背景

请求全部直通大模型会带来高昂的 token 成本和等待时间；但在入口再挂一次生成式大模型做分类，同样会引入额外开销。常见的生成式小模型路由（输出 JSON）面临三个实际问题：

1. **decode 阶段拉长了路由延迟。** 路由结果只需很少信息（如简单 / 复杂），但自回归逐 token 生成需要反复读取 KV Cache。
2. **输出需要解析和容错。** 小模型偶尔会漏引号、补充解释文字或输出近义词，业务代码不得不堆砌正则修复和重试逻辑。
3. **缺少可直接使用的连续置信度。** 如果不额外开启 `logprobs`，上层无法区分“99% 确定”和“51% 猜测”。

**设计目标是把路由变成一次确定性的单步评分**：没有 JSON 解析错误，不进入 decode 循环，直接输出校准后的概率用于非对称阈值判决。

## 2　单步 Logits 推理路径

将所有路由类别映射为词表中的**单个独立 token**（如 `A` 表示简单、`B` 表示复杂，提前验证分词后长度均为 1），prompt 结尾固定停在 `Route: `。推理时只调用一次 forward，直接截取最后一个位置的候选 token logits。

<figure class="timing">
  <div><b>传统生成</b><span>Prefill</span><span>Decode t1</span><span>Decode t2</span><span>...</span><span>JSON 解析</span></div>
  <div><b>单步 Logits</b><span>Prefill</span><span class="changed">取末位 [A, B] logits</span><span>Softmax(T)</span><span>非对称阈值 τ</span></div>
  <figcaption>图 1　单步 Logits 省去自回归 decode 和字符串解析，直接输出连续概率分布。</figcaption>
</figure>

```python
import torch
import torch.nn.functional as F

LABEL_TOKENS = ["A", "B"]  # A: simple, B: complex
label_ids = [tokenizer.encode(t, add_special_tokens=False)[0] for t in LABEL_TOKENS]

with torch.inference_mode():
    out = model(**inputs)
    # 仅取最后一个位置的候选 token logits，不调用 model.generate()
    last_logits = out.logits[:, -1, label_ids]
    probs = F.softmax(last_logits / temperature, dim=-1)
    p_simple, p_complex = probs[0, 0].item(), probs[0, 1].item()
```

输出空间被严格锁定在 $K$ 个浮点数上，不仅消除了格式解析失败，也为后续阈值控制和灰区回退提供了直接输入。

## 3　非对称代价与阈值标定

只看总体准确率（Accuracy）会掩盖线上真正昂贵的错误。两类错判的业务代价明显不对称：

| 错判方向 | 实际后果 | 代价特征 |
| --- | --- | --- |
| 简单任务 → 误判为复杂 | 多消耗一次大模型费用和少量等待时间 | 有上限，用户通常无感 |
| 复杂任务 → 误判为简单 | 轻量路径中途卡死或漏步骤，最终仍需重试或回退 | 延迟翻倍、体验变差，甚至写脏状态 |

**因此不能直接使用 `argmax`（`p_complex > 0.5`）做切分。** 应将判定改为显式的非对称阈值：

```python
# 仅当复杂概率低于低阈值 tau 时，才允许走轻量路径
route = "simple" if p_complex < tau else "complex"
```

标定流程分为两步：

1. **温度缩放（Temperature Scaling）**：如果模型输出过度自信（概率集中在 0.01 和 0.99 附近），先在留出验证集上拟合标量 `temperature`，使概率分布更接近真实正确率。
2. **按误降级底线选 $\tau$**：在验证集上绘制“$\tau$ — 复杂任务误降级率 — 节省 token 比例”曲线，先卡住误降级率上限（如接近 0%），再在这个约束下选择节省 token 最多的 $\tau$。

## 4　训练数据与线上回退

**标签必须来自真实执行轨迹，而非只看 prompt 长度。** “把上个月报销单全重填一遍”字数很短，但涉及跨表核对和多页操作，属于典型的重任务。用历史轨迹里的实际步数、工具调用次数和是否触发人工介入来打标签，比让另一个模型看文本猜分类准确得多。

**对分布漂移保留灰区与回退通道。** 新接入业务系统或调整工具描述后，小模型的 logits 分布可能偏移。线上可设置灰区：置信度落在不确定区间时默认升级给大模型并记录采样；同时持续回收“走轻量路径但中途失败/回退”的样本，它们是最有价值的误降级补充数据。

## 5　指标拆解与适用边界

**需要区分路由本身收益与整体任务 P50 收益。** P50 从 **150s** 降至 **46.9s** 并非仅靠省下一次路由分类耗时，而是因为路由将大量可模板化的简单任务隔离到轻量路径或批处理脚本上，让长尾慢任务退出主队列。

**规则能判断的入口不需要上模型。** 若入参已经包含明确的任务类型、固定命令前缀或用户显式选中的 SOP，直接用规则路由更稳定。若真实流量中简单任务占比不到三四成，专门维护一套微调和推理服务的投入产出比通常也不高。

## 6　总结

1. **用单步 prefill logits 替代生成式分类。** 省去自回归 decode 和 JSON 解析，天然获得连续概率。
2. **用非对称阈值保护复杂任务。** 宁可多放一部分简单请求上大模型，也不轻易把复杂任务误降级。
3. **用执行轨迹打标，用灰区和失败回退兜住漂移。** 上线前先统计简单任务占比，规则优先，确有高频模糊入口再引入小模型。
