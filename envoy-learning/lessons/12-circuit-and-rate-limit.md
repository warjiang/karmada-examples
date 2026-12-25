# 第 12 课：资源上限与请求配额

目标：区分“后端资源占满”和“请求令牌用完”。对应实验 **10、11**。

## 学习

Envoy circuit_breakers 对上游连接、待处理请求、并发请求和重试等设置上限。
这里不是“连续失败后剔除某实例”的功能，那属于上一课的 Outlier Detection。

实验 10 把连接、排队、请求上限设得很低，配合慢请求制造溢出。
实验 11 在 Router 之前加入本地限流过滤器：初始 5 个令牌，每 60 秒补 5 个。
这是本地突发容量与补充频率，不是全局限流，也不是每秒 5 个请求。

## 练习 A：并发占用资源

```bash
bash lab.sh start 10
for i in {1..8}; do curl -s -o /dev/null -w '%{http_code}\n' 'http://127.0.0.1:18080/slow?ms=1000' & done
wait
curl -s 'http://127.0.0.1:19000/stats?filter=overflow'
bash lab.sh logs
```

预期同时出现成功与 503，overflow 指标增加。顺序发慢请求可能触发不了并发上限。

## 练习 B：消耗令牌

```bash
bash lab.sh start 11
for i in {1..8}; do curl -s -o /dev/null -w '%{http_code}\n' 'http://127.0.0.1:18080/'; done
curl -i 'http://127.0.0.1:18080/'
```

从干净状态快速请求：前 5 次 200，随后 429；
被限流的响应包含 `x-local-rate-limit: true`。
测试前手动访问会消耗令牌，因此自动测试会重建实验。

## 测试

```bash
bash lab.sh test 10
bash lab.sh test 11
```

自测：

1. 为什么低并发的顺序请求不一定触发熔断，却可以耗尽限流令牌？
2. 将 Envoy 实例数翻倍，本地限流是否自动保持相同的全局额度？

完成标准：结合日志/指标解释 503 与 429，而不是只背状态码。

下一课：[xDS 模型](13-xds-model.md)。
