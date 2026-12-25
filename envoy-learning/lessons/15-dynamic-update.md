# 第 15 课：证明更新生效且没有重启

目标：建立动态配置的完整验证链。对应实验 **12**。

## 学习

“发布工具运行成功”“配置被接收”“业务行为变化”是不同层次。
本实验分别观察文件、`config_dump`、业务返回的实例和 Envoy 运行时间。
只看文件修改成功，不足以证明流量已切换。

这里更新的是 Route 指向已存在的 Cluster，并没有新增 Cluster 或 Endpoint。
这有助于把 RDS 与 CDS、EDS 的职责区分开。

## 练习

```bash
bash lab.sh start 12
curl -s 'http://127.0.0.1:19000/server_info' | python3 -m json.tool
curl -s 'http://127.0.0.1:18080/'
bash lab.sh switch v2
curl -s 'http://127.0.0.1:18080/'
curl -s 'http://127.0.0.1:19000/config_dump' | python3 -m json.tool
curl -s 'http://127.0.0.1:19000/server_info' | python3 -m json.tool
bash lab.sh switch v1
```

记录 v1→v2→v1 的响应与动态版本，确认更新期间没有执行 start。
查看容器状态、启动时间或运行时间，避免把重启误判成热更新。

## 测试

```bash
bash lab.sh test 12
```

测试检查初始 v1、更新后 v2、config_dump 的 v2、运行时间未回退以及恢复 v1。
自动测试结束后会将动态路由恢复到 v1。

自测：

1. 动态更新后立刻发出的第一条请求仍返回 v1，一定说明更新失败吗？
2. 如果路由指向未定义的 Cluster，文件格式正确是否能保证业务正常？

完成标准：交付一份包含配置证据、业务证据和无重启证据的记录。

下一课：[综合验收](16-capstone.md)。
