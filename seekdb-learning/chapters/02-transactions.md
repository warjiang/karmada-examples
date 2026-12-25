# 02：关系数据与事务

## 学习：一组修改应当共同生效

这个实验只有两行合成数据，不涉及真实账户或资金。
初始值为 A=100、B=50。目标是 A 减 30、B 加 30。

如果只完成第一步而第二步失败，就不应留下 A=70、B=50 的部分状态。
我们先主动 `rollback()`，再执行完整的两步并 `commit()`。

不要混淆：

- 自动提交：本课程连接默认每条普通 DML 单独提交。
- 显式事务：调用 `begin()` 后，把需要共同成功的 DML 放在一起。
- DDL：建表等语句的事务行为不应当想当然地等同 DML；本实验先建表，再开始事务。

## 预测并实验

先写下四个时刻的值，再执行：

```bash
.venv/bin/python -m seekdb_course.lab02_transactions
```

| 时刻 | A | B |
|---|---:|---:|
| 初始 | 100 | 50 |
| 事务内只完成第一步，同一连接观察 | 70 | 50 |
| 回滚后 | 100 | 50 |
| 完整事务提交后 | 70 | 80 |

这里验证的是事务内观察、提交和回滚，不是在证明另一连接的隔离级别。
“总和不变”只是业务不变式之一，不足以证明所有转账逻辑都正确。

## 测试

```bash
.venv/bin/python -m unittest \
  tests.test_basics.SeekdbBasicsTests.test_rollback_discards_update \
  tests.test_basics.SeekdbBasicsTests.test_committed_data_visible_to_new_connection \
  tests.test_basics.SeekdbBasicsTests.test_duplicate_primary_key_is_rejected \
  -v
```

再想两个反例：

1. 如果两条 UPDATE 都处于自动提交模式，第一条成功后还能靠后面的回滚撤销吗？
2. 如果忘了在异常分支回滚，连接又被连接池复用，可能留下什么会话状态？

## 延伸：正常重启后的持久化

完整测试还会关闭本地运行时、重新打开同一目录，并读回之前已提交的文本。
这只是正常关闭/重启验证。未测试 `kill -9`、系统断电、磁盘损坏或跨版本恢复。

到本章结束，你应该能给自己的业务操作写出成功路径和失败路径，而不只是调用 `commit()`。
