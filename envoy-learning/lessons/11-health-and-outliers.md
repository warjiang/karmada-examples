# 第 11 课：主动探测与被动剔除

目标：用两个独立实验区分实例健康机制。对应实验 **08、09**。

## 学习

Active Health Check 周期性访问 `/health`，不依赖真实业务请求。
Outlier Detection 根据业务请求的失败表现判断异常实例。
健康探测成功不保证每个业务接口都正常；探测失败也不意味着所有业务请求立即失败。

实验 08 使用 0.5 秒探测间隔；实验 09 连续两次 5xx 后触发剔除，
基础剔除时间 15 秒。两者都关闭 panic 回退，便于观察“只选健康实例”。
这些是教学阈值，不是生产推荐值。

实验 08 还显式设置 `no_traffic_interval: 0.5s`：
启动时尚无业务流量，默认无流量探测间隔会使首次故障观察等待更久。
不要只看 `interval` 就假设每种状态下都按相同频率探测。

## 练习 A：主动检查

```bash
bash lab.sh start 08
bash lab.sh control orders-a unhealthy
curl -s 'http://127.0.0.1:19000/stats?filter=membership_healthy'
for i in {1..10}; do curl -s 'http://127.0.0.1:18080/'; echo; done
bash lab.sh control orders-a reset
```

等下一次探测收敛后，业务流量应只到 orders-b。恢复后等待成功探测再观察。

## 练习 B：被动剔除

```bash
bash lab.sh start 09
bash lab.sh control orders-a failure
for i in {1..12}; do curl -s -w ' code=%{http_code}\n' 'http://127.0.0.1:18080/'; done
curl -s 'http://127.0.0.1:19000/stats?filter=outlier_detection'
bash lab.sh control orders-a reset
```

开始会出现部分 503，随后异常实例被剔除。
恢复后端后也要等待剔除期结束，不保证立即重新接收流量。

## 测试

```bash
bash lab.sh test 08
bash lab.sh test 09
```

自测：

1. 完全没有业务流量时，被动剔除能否仅靠请求结果发现故障？
2. 为什么 `/health` 成功不能证明下单接口一定成功？

完成标准：写出两种机制的信号来源、触发条件和恢复条件。

下一课：[熔断与限流](12-circuit-and-rate-limit.md)。
