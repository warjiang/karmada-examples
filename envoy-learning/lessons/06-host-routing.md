# 第 06 课：按 Host 选择路由空间

目标：区分域名匹配与路径匹配。对应实验 **03**。

## 学习

VirtualHost 的 `domains` 匹配 HTTP 请求的 Host/authority。
选中 VirtualHost 后，再在其中寻找路由。
两个请求可以有同样的 `/` 路径，但因为 Host 不同而进入不同服务。

手动设置 `Host` 不需要修改系统 hosts 文件，也没有创建新的 DNS 记录。
以下命令仍然连接 `127.0.0.1:18080`，只改变 HTTP 请求头。

## 练习

```bash
bash lab.sh start 03
curl -i -H 'Host: users.local' 'http://127.0.0.1:18080/'
curl -i -H 'Host: orders.local' 'http://127.0.0.1:18080/'
curl -i -H 'Host: unknown.local' 'http://127.0.0.1:18080/'
```

预期前两条分别到 users-1、orders-a；第三条返回 404。
不用 `-H` 的请求也可能 404，因为默认 Host 是 `127.0.0.1:18080`，
不是本实验的任何一个域名。

## 测试

```bash
bash lab.sh test 03
```

自测：

1. 设置 `Host: users.local` 是否改变 TCP 连接目标？
2. 为什么访问同一个 IP、同一个路径可以到不同服务？

完成标准：能画出 Host → VirtualHost → Route → Cluster。

下一课：[负载均衡](07-load-balancing.md)。
