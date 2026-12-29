---
title: "有界队列 + 异步批量写入：高并发落盘时的背压与崩溃丢数据权衡"
date: 2026-12-27
series: backend
permalink: /posts/2026/12/bounded-queue-batch-writer/
tags: [Go, MySQL, 并发控制, 背压]
excerpt: "把高频状态和日志事件从逐条同步 INSERT 改成有界队列 + 批量 flush，拆解刷盘触发、背压策略、停机排空与幂等重试。"
---

**导语**　多智能体任务运行时会产生高频的工具调用记录、进度事件和检查点。逐条同步写 MySQL 很容易打满连接池，而无界内存缓冲又会在数据库抖动时触发 OOM。本文介绍“有界队列 + 异步批量写入”的完整数据路径、三种背压策略的取舍、优雅停机排空顺序，以及它明确不适用的场景。

## 1　背景

在 200 并发的任务流中，如果每次状态变更都起一次短事务执行单条 `INSERT`，即使单次往返加刷盘只需 3 ms，也会很快暴露四个问题：

1. **连接池被短写请求占满。** 一旦夹杂少量慢查询，新写入开始在连接池排队，进而把业务热路径一起拖超时。
2. **事务提交和 RTT 被放大。** 100 条事件拆成 100 次网络往返和 100 次 redo log 刷盘，数据库有效吞吐远低于硬件上限。
3. **超时重试加剧写放大。** 上游看到超时后重试，压力叠加在已经堵塞的数据库上，形成雪崩。
4. **无界缓冲把数据库抖动转成进程崩溃。** 若为了解耦直接开无限 goroutine 或无限 slice，数据库卡顿 30 秒就可能耗尽服务内存。

设计目标是：**热路径只竞争固定大小的内存槽，后台按批次聚合落盘，并把“队列满了怎么办”和“停机时怎么排空”做成显式可控的行为。**

## 2　写入路径与刷盘触发

### 2.1　同步与异步批写的分层边界

并非所有表都适合异步批写。接入前先按持久性要求切分数据：

<figure class="timing">
  <div><b>热路径</b><span>业务协程</span><span>TryEnqueue</span><span class="changed">有界 channel</span><span>batchSize / timer</span><span>批量 INSERT</span></div>
  <figcaption>图 1　热路径不直接持有 DB 连接；后台 flush 协程按“凑够一批”或“超时到期”任一条件触发批量落盘。</figcaption>
</figure>

- **继续走同步事务**：任务租约抢占、不可逆状态迁移、账务或审批结果。调用返回前必须确认已持久化。
- **适合异步批写**：高频执行日志、步骤进度事件、可重放的观测指标。允许毫秒级到秒级的落盘延迟。

### 2.2　批写器核心实现

批写器只暴露三个关键参数：`queueCap`（内存队列上限）、`batchSize`（单批条数）和 `flushInterval`（最大滞留时间）。

```go
type BatchWriter[T any] struct {
    ch            chan T
    batchSize     int
    flushInterval time.Duration
    flushFn       func(context.Context, []T) error
    wg            sync.WaitGroup
}

func (w *BatchWriter[T]) run(ctx context.Context) {
    defer w.wg.Done()
    buf := make([]T, 0, w.batchSize)
    timer := time.NewTimer(w.flushInterval)
    defer timer.Stop()

    flush := func(flushCtx context.Context) {
        if len(buf) == 0 {
            return
        }
        if err := w.flushFn(flushCtx, buf); err != nil {
            // 需区分可重试错误与脏数据错误，并上报失败指标
        }
        buf = buf[:0]
    }

    for {
        select {
        case item, ok := <-w.ch:
            if !ok {
                drainCtx, cancel := context.WithTimeout(context.Background(), 5*time.Second)
                flush(drainCtx)
                cancel()
                return
            }
            buf = append(buf, item)
            if len(buf) >= w.batchSize {
                flush(ctx)
                if !timer.Stop() {
                    select {
                    case <-timer.C:
                    default:
                    }
                }
                timer.Reset(w.flushInterval)
            }
        case <-timer.C:
            flush(ctx)
            timer.Reset(w.flushInterval)
        }
    }
}
```

**停机时不能使用已取消的 `ctx` 排空缓冲。** 收到 `SIGTERM` 后，正确顺序是：先停止接收新请求，再关闭 `w.ch`，最后在 `!ok` 分支里用独立的短超时 `drainCtx` 把已入队的记录写完。

**不要在同一个 `select` 中同时监听 `ctx.Done()` 和 `w.ch`。** 多个分支同时就绪时 Go 会随机挑选，`ctx.Done()` 提前退出会让仍在 channel 里的数据直接丢失。

## 3　三种背压策略的取舍

有界队列满时必须在“阻塞、丢弃、退回同步”之间做明确选择，不存在同时满足“不阻塞、不丢数据、不涨内存”的方案。

| 策略 | 做法 | 适用场景 | 主要风险 |
| --- | --- | --- | --- |
| 非阻塞丢弃 | `select { case w.ch <- x: default: dropCount++ }` | 调试日志、可丢失埋点 | 静默丢数据，必须配丢弃计数告警 |
| 带超时阻塞 | `select { case w.ch <- x: case <-t.C: return ErrBusy }` | 状态事件，需向上游传递压力 | DB 长抖动会拉长上游接口时延 |
| 退回同步写 | 队列满时调用方自行落盘（caller-runs） | 关键事件不能丢，允许自然降速 | 突发流量下直接把调用方打成同步写 |

**线上应避免无超时阻塞 `w.ch <- x`。** 一旦主从切换导致写入卡顿数十秒，无超时阻塞会把所有业务协程挂死在入队处，连健康检查和降级逻辑都无法响应。

## 4　失败隔离与幂等重试

一批 100 条数据里如果混入 1 条脏数据（例如字段超长），整条批量 `INSERT` 都会失败；若遇到网络超时，调用方也无法判断数据库到底是否已提交。

1. **业务表必须带唯一幂等键。** 使用 `(run_id, seq)` 或 `event_id` 建唯一索引，批量 SQL 采用 `INSERT IGNORE` 或 `INSERT ... ON DUPLICATE KEY UPDATE`。超时重试时重复条目会被幂等吞掉，避免出现双倍记录。
2. **拆分可重试错误与脏数据错误。** 死锁（`1213`）、锁等待超时（`1205`）和连接断开可以退避重试；字段越界或格式错误重试无效，应二分拆分或转存死信日志，避免一条坏数据卡死整批写入。

## 5　验证与适用边界

上线前需要分别验证三个指标：**单批实际大小分布**（确认是否凑得满）、**入队到落盘的端到端延迟**（确认不超过 `flushInterval` 太多）、以及 **SIGKILL / SIGTERM 场景下的丢弃计数**。

**低 QPS 场景不建议使用异步批写。** 若每秒写入只有几条到几十条，同步写 MySQL 没有停机排空窗口，也不存在“接口返回成功但查库暂时不可见”的读写不一致，整体更可靠。

## 6　总结

1. **先分表再批写。** 仅对允许短暂异步落盘的高频事件启用批写，强一致状态迁移仍走同步事务。
2. **背压和停机顺序决定线上稳定性。** 避免无超时阻塞，仅通过关闭 channel 配合独立 `drainCtx` 完成优雅排空。
3. **批量重试必须依赖唯一键。** 用幂等键兜住超时重发，并用错误分类隔离脏数据。
