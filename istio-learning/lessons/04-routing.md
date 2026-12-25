# 04 VirtualService 与 DestinationRule

目标：区分“匹配与去向”和“目标分组/策略”。预计 60 分钟。

## 学习

VirtualService 定义请求匹配、转发目标、timeout、retry 等。
DestinationRule 定义服务目标的 subset 和相关连接/负载均衡等流量策略。
本套 DR 用 version 标签定义 v1/v2，VS 默认把请求送到 v1。

配置使用 FQDN，避免短名称按配置所在 namespace 解释时产生歧义。
DR 里定义 v2 不代表已经使用它；必须有路由选择 v2。
代理会拥有不同 subset cluster，而 Service 本身仍然是一个。

## 练习

阅读 [01 配置](../labs/01-baseline.yaml)，逐项标出：
host、subset 名、标签、默认目的地、禁用重试的设置。

```bash
bash lab.sh select 01
bash lab.sh request
bash lab.sh inspect
```

打开 `results/proxy-inspect.json`，
搜索 `outbound|8080|v1|echo.mesh-lab.svc.cluster.local`。
把它拆为方向、端口、subset、服务名；这个命名是理解本版本的线索，不是应用协议。

## 测试

1. 定义 subset 和选择 subset 分别由谁负责？
2. 为什么 host 用 FQDN？
3. YAML 能保存但 cluster 没可用 endpoint 时，业务是否一定正常？

完成标准：从 VS 跟到 DR、Pod 标签和代理 cluster。
[答案](../docs/answers.md) · [下一课](05-headers.md)
