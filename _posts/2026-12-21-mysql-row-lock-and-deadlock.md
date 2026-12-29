---
title: "MySQL 8.4 业务事务里的锁放大与死锁排查"
date: 2026-12-21
series: backend
permalink: /posts/2026/12/mysql-row-lock-and-deadlock/
tags: [MySQL, 事务, 锁, Go]
excerpt: "两个并发事务更新不同主键却仍触发 1213 死锁。拆解 InnoDB Next-Key Lock 锁范围、INNODB STATUS 判读、事务瘦身与幂等重试。"
---

**导语**　在任务调度和内容版本管理中，并发更新不同 `task_id` 却触发 `Error 1213: Deadlock found when trying to get lock` 并不少见。根因通常不是业务写错，而是对 InnoDB 在 `REPEATABLE READ` 下锁范围的误判。本文按排查路径拆解锁放大成因、`SHOW ENGINE INNODB STATUS` 判读要点、四个收敛手段以及隔离级别选型边界。

## 1　背景

业务代码中常见的并发冲突来自四类写法：

1. **更新条件未走索引。** 即使表里只有几百行，`UPDATE` 退化成全表扫描时也会顺着聚簇索引锁住沿途记录和间隙，导致更新不同行的请求互相阻塞。
2. **非唯一索引范围更新。** 按 `WHERE status = 'pending' LIMIT 1` 抢任务时，多个 worker 扫描同一索引区间，间隙锁容易互相冲突。
3. **跨表加锁顺序不一致。** 接口 A 先锁父表 `run` 再锁子表 `node`，接口 B 先改 `node` 再回写 `run` 汇总字段，并发上来后必然成环。
4. **事务内夹带外部 IO。** 持有行锁期间发起 HTTP/LLM 调用，下游偶发抖动就会把短锁放大成数秒的长事务，拖满连接池。

## 2　锁范围与死锁现场判读

### 2.1　InnoDB 锁住的是索引，不是数据行

在默认 `REPEATABLE READ` 隔离级别下，只有**唯一索引的等值查询**且命中记录时，InnoDB 才会退化为单纯的记录锁（Record Lock）。其他范围扫描、非唯一索引查询或未命中记录的等值查询，均会持有 **Next-Key Lock**（记录锁 + 间隙锁）以阻止幻读。

<figure class="timing">
  <div><b>排查顺序</b><span>复现 1213</span><span>查 INNODB STATUS</span><span class="changed">定位索引与锁模式</span><span>核对 EXPLAIN 与加锁序</span></div>
  <figcaption>图 1　先看死锁现场的索引名和锁模式，再决定是补索引、改 SQL 还是调整加锁顺序。</figcaption>
</figure>

### 2.2　看 `SHOW ENGINE INNODB STATUS\G` 的三项重点

打开 `LATEST DETECTED DEADLOCK` 段落，重点核对三个字段：

- **各自执行的 SQL**：确认碰撞发生在哪两条业务语句上。
- **`HOLDS THE LOCK(S)`**：看清是纯记录锁（`rec but not gap`），还是包含了间隙。
- **`WAITING FOR THIS LOCK TO BE GRANTED`**：核对等待的索引名与锁模式。若出现 `locks gap before rec insert intention`，通常说明两个事务同时在相邻间隙插入或执行 `INSERT ... ON DUPLICATE KEY UPDATE`；若两个事务互相等待 `PRIMARY` 记录锁，才是典型的加锁顺序成环。

## 3　四个收敛手段

### 3.1　固定加锁顺序

同时操作多表或多行时，在代码层强制统一顺序：多表一律先锁父表（如 `run`）再锁子表（如 `node`）；多行先 `sort.Strings(ids)` 排序后按主键升序锁。

### 3.2　抢任务优先使用 `SKIP LOCKED`

多 worker 争抢同一批 `pending` 任务时，使用 MySQL 8.0/8.4 支持的 `SKIP LOCKED` 跳过已被其他事务锁住的行，消除无效排队。

```sql
SELECT id FROM tasks
WHERE status = 'pending'
ORDER BY priority ASC, id ASC
LIMIT 1
FOR UPDATE SKIP LOCKED;
```

### 3.3　将远端调用移出事务

采用两段短事务模式：第一段只把状态推进到中间态（如 `publishing`）并立即提交释放锁；远端 RPC/HTTP 在事务外执行；返回后再开第二段短事务，携带版本号或租约 `epoch` 条件写回终态。

### 3.4　对 1213 做有限次幂等重试

极高并发下二级索引维护仍可能偶发死锁回滚。在 Go 事务包装器中仅对错误码 `1213` 做 2–3 次带抖动的短退避重试。

```go
func withTxRetry(ctx context.Context, maxRetry int, fn func() error) error {
    var err error
    for i := 0; i <= maxRetry; i++ {
        if err = fn(); err == nil {
            return nil
        }
        var mysqlErr *mysql.MySQLError
        if !errors.As(err, &mysqlErr) || mysqlErr.Number != 1213 {
            return err
        }
        time.Sleep(time.Duration(20*(i+1)+rand.Intn(20)) * time.Millisecond)
    }
    return err
}
```

**前提是 `fn()` 内部不能产生事务外副作用**（如发送消息或调用第三方写接口），否则回滚重试会导致副作用重复执行。

## 4　隔离级别选型边界

**不要为了减少死锁盲目将全局隔离级别切到 `READ COMMITTED`。** 切换确实会关闭大部分间隙锁，但必须配套 `ROW` 格式 binlog，且依赖可重复读快照语义的查询行为会改变。建议先排查执行计划（是否走索引）、加锁顺序和事务内外部 IO；这三项收敛后，绝大多数业务库在默认 `REPEATABLE READ` 下即可稳定运行。

## 5　总结

1. **先读现场再改配置。** 依据 `INNODB STATUS` 区分间隙锁碰撞和主键交叉等待，避免盲目加索引。
2. **用短事务、固定顺序和 `SKIP LOCKED` 消掉主因。** 把远端调用移出事务往往比调优锁参数更立竿见影。
3. **重试只兜底纯数据库事务。** 对 `1213` 做有限次抖动退避重试前，确认事务内无外部副作用。
