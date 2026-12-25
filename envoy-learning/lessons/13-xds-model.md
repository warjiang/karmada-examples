# 第 13 课：配置从哪里来？

目标：从静态对象过渡到动态资源。对应实验 **12**。

## 学习

前面所有实验都由启动文件提供主要配置。
动态配置并没有替换 Listener、Route、Cluster 这些概念，
而是改变资源的提供与更新方式。

记住映射：LDS→Listener、RDS→RouteConfiguration、CDS→Cluster、
EDS→ClusterLoadAssignment、SDS→Secret。
可以一部分静态、一部分动态，不必一次把全部资源交给控制平面。

数据平面实际转发业务请求；控制平面提供配置。
本资料只实做“文件系统订阅 RDS”，不搭建 gRPC 管理服务器。

## 练习

比较：

- [最小静态配置](../labs/01-basics/envoy.yaml) 的 `route_config`。
- [动态路由配置](../labs/12-dynamic-routing/envoy.yaml) 的 `rds`。

```bash
bash lab.sh start 12
curl -s 'http://127.0.0.1:18080/'
curl -s 'http://127.0.0.1:19000/config_dump' | python3 -m json.tool
```

找到动态路由配置，再找到仍然静态定义的 Listener 和两个 Cluster。

## 测试

```bash
bash lab.sh test 12
```

自测：

1. 改变已有服务组的路由指向，一定需要更新 CDS 吗？
2. 使用了文件 RDS，是否意味着已经拥有完整控制平面？

完成标准：写出当前实验哪些资源动态、哪些静态。

下一课：[文件系统 RDS](14-filesystem-rds.md)。
