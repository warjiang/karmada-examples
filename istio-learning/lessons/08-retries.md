# 08 重试：最后成功不等于只执行一次

目标：观察真实上游次数与预算耗尽。预计 60 分钟。

## 学习

实验 05 设置 `attempts: 2`，表示最多两次重试，加首次共最多三次。
`perTryTimeout: 1s` 限制一次尝试，`timeout: 5s` 限制整条路由请求预算；
不是给每次尝试独立的总预算。

后端按请求 query 的 id 计数，前 N 次返回 503，之后 200。
本实验强制走 v1 单副本，避免多 Pod 的内存计数不共享。
真实业务重试要考虑幂等、放大流量和退避，不能照搬教学参数。

## 练习

```bash
bash lab.sh select 05
bash lab.sh request --path '/flaky?fail=2&id=my-first-retry'
bash lab.sh request --path '/flaky?fail=5&id=my-first-exhaustion'
bash lab.sh test 05
```

手动再做一次时换全新 id，否则旧计数会影响实验。
第一条预计 200 / attempt=3，第二条 503 / attempt=3。
自动测试使用随机 id，不依赖前一轮后端状态。

## 测试

1. attempts=2 为什么可能执行三次？
2. 最后返回 200 能证明应用只接收了一次请求吗？
3. 如果增加 v1 副本数，为什么当前后端计数实验可能失真？

完成标准：用响应中的 attempt 解释两个结果，写出非幂等请求的风险。
[答案](../docs/answers.md) · [下一课](09-mtls.md)
