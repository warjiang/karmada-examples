# 第 02 课：运行最小代理

目标：建立请求行为与 YAML 的对应关系。对应实验 **01**。

## 学习

打开 [最小配置](../labs/01-basics/envoy.yaml)。
先只找两个大块：`listeners` 和 `clusters`。
路由中的 `cluster: orders` 必须与后端 Cluster 的 `name: orders` 对应。
Cluster 中的 `orders-a` 是 Docker 网络内服务名，不是 Envoy 配置里的 Cluster 名。

本项目一次启动四个教学后端，但这份配置只把流量发给 orders-a。
容器存在并不等于会接收到 Envoy 流量。

## 练习

```bash
bash lab.sh start 01
bash lab.sh status
curl -s 'http://127.0.0.1:18080/' | python3 -m json.tool
curl -s 'http://127.0.0.1:19000/clusters'
```

在配置里分别找到：

1. Envoy 的监听端口。
2. 路由选中的 Cluster 名。
3. Cluster 中后端服务的地址和端口。

把结果写入 [实验记录](../notes/template.md) 的副本。

## 测试

```bash
bash lab.sh validate 01
bash lab.sh test 01
```

配置校验成功和真实请求成功是两种验证，不能互相替代。

自测：

1. 把 Endpoint 地址写成容器中的 `127.0.0.1:8080`，会连接到哪里？
2. 有效 YAML 是否一定能访问到正确后端？

完成标准：能独立启动、访问和停止实验：

```bash
bash lab.sh stop
```

下一课：[配置层级](03-config-structure.md)。
