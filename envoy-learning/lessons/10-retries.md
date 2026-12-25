# 第 10 课：重试不是免费成功率

目标：看见一次请求背后的多次上游尝试。对应实验 **07**。

## 学习

本实验配置 `retry_on: 5xx`、`num_retries: 2`、
`per_try_timeout: 0.5s`、路由总超时 2 秒。
两次重试加上首次尝试，最多三次上游尝试；超时等条件也可能提前结束。

`include_request_attempt_count` 位于 VirtualHost 上，不是 RouteAction。
后端会返回收到的 `x-envoy-attempt-count`，便于观察实际尝试数。
这也是“字段名称正确但层级错误会校验失败”的例子。

`/flaky` 按 `X-Test-Id` 记次数；相同 ID 的前 N 次失败。
为了重现首次失败，每轮实验要换一个 ID。

## 练习

```bash
bash lab.sh start 07
curl -s -H "X-Test-Id: $(uuidgen)" 'http://127.0.0.1:18080/flaky?fail_first=1'
curl -i -H "X-Test-Id: $(uuidgen)" 'http://127.0.0.1:18080/flaky?fail_first=99'
curl -s 'http://127.0.0.1:19000/stats?filter=upstream_rq_retry'
```

第一条在第 2 次尝试返回 200；第二条在第 3 次尝试后仍为 503。
示例使用只读请求；不要把“重试所有 5xx”直接复制到生产写接口。

## 测试

```bash
bash lab.sh test 07
```

自测：

1. `num_retries: 2` 是否意味着总共只调用后端两次？
2. 如果后端过载，增加重试为什么可能让问题更严重？

完成标准：能解释成功率、请求量、延迟与业务重复执行之间的取舍。

下一课：[健康检查与剔除](11-health-and-outliers.md)。
