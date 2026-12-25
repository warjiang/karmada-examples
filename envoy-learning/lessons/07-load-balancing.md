# 第 07 课：从服务组中选择实例

目标：理解 Cluster 和 Endpoint 的关系。对应实验 **04**。

## 学习

本实验只有一个 orders Cluster，但包含 orders-a 和 orders-b 两个实例，
并使用 ROUND_ROBIN。Route 只选择 orders，随后才决定具体 Endpoint。

返回的 `instance` 是后端主动报告的标识，可作为观察分配情况的证据。
生产中的连接复用、线程、健康状态等会影响观察结果；
本项目使用单 worker 和顺序请求，让基础实验容易理解。

## 练习

```bash
bash lab.sh start 04
for i in {1..10}; do curl -s 'http://127.0.0.1:18080/'; echo; done
curl -s 'http://127.0.0.1:19000/clusters'
```

数一数两种 instance 出现次数；查看配置中的两条 `lb_endpoints`。
如果增加第三个实例，应该修改哪个对象？先在笔记中回答，不必立即实现。

## 测试

```bash
bash lab.sh test 04
```

测试发出 40 次请求，确认两个实例都有流量且总体分配合理，
不要求每个请求必须按某个固定先后顺序返回。

自测：

1. 增加一个实例是否一定要增加一个 Cluster？
2. Route 与负载均衡分别做了什么选择？

完成标准：解释“一条 Route、一个 Cluster、两个 Endpoint”。

下一课：[版本分流](08-weighted-routing.md)。
