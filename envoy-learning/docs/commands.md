# 操作与副作用说明

## 实验命令

以下命令在 `envoy-learning/` 目录执行；实验编号必须是 `01`～`12`。

| 命令 | 行为与副作用 |
|---|---|
| `bash lab.sh list` | 列出实验 |
| `bash lab.sh start 04` | 先校验配置，再重建本项目全部服务，重置内存状态 |
| `bash lab.sh test 04` | 重建后执行测试；覆盖 `results/04.json` |
| `bash lab.sh test-all` | 顺序运行全部实验，覆盖各实验结果与汇总，失败即停 |
| `bash lab.sh validate all` | 运行临时 Envoy 容器检查配置；不替换正在运行的实验 |
| `bash lab.sh logs` | 最近 100 行 Envoy 日志，不持续占用终端 |
| `bash lab.sh status` | 查看本项目容器 |
| `bash lab.sh stop` | 移除本项目容器和默认网络，不删除镜像、资料或报告 |
| `bash lab.sh evidence` | 将 Docker 版本、镜像 digest 写入 `results/environment.txt` |

首次运行 Docker 可能需要下载 `.env` 指定的镜像；之后可复用已下载镜像。
脚本不会修改 Docker Desktop 全局设置。

## 看响应、配置与统计

```bash
curl -i 'http://127.0.0.1:18080/orders'
curl -i -H 'Host: users.local' 'http://127.0.0.1:18080/'
curl -s 'http://127.0.0.1:19000/config_dump' | python3 -m json.tool
curl -s 'http://127.0.0.1:19000/stats?filter=cluster.orders'
curl -s 'http://127.0.0.1:19000/clusters'
curl -s 'http://127.0.0.1:19000/server_info' | python3 -m json.tool
```

路径中的 `?` 在 zsh 中可能被当作通配符，所以 URL 都加引号。
`curl -i` 会展示响应头；`curl -w` 可以展示状态码和耗时。

## 注入、恢复后端故障

```bash
bash lab.sh control orders-a unhealthy  # 仅 /health 返回失败，应用请求仍可成功
bash lab.sh control orders-a failure    # 应用请求返回 503，/health 保持正常
bash lab.sh control orders-a reset      # 恢复健康、清空模拟计数
```

这些控制请求直接从临时测试容器访问后端，不经过 Envoy。
控制 API 只是教学工具，未发布到宿主机端口。
恢复后端不意味着 Envoy 立即重新使用它：健康检查和剔除期需要收敛时间。

## 动态路由

```bash
bash lab.sh start 12
curl -s 'http://127.0.0.1:18080/'
bash lab.sh switch v2
curl -s 'http://127.0.0.1:18080/'
bash lab.sh switch v1
```

`switch` 启动一次性测试容器，在容器内写临时文件并用原子 rename
替换 `/runtime/routes.json`，对应宿主机的 `.runtime/routes.json`。
宿主机与容器共享整个目录，避免只绑定单个文件导致替换后不可见。
本机实测中，宿主机发起的 rename 虽然改变了文件内容，却没有触发 Envoy 更新；
因此发布动作放在容器内完成。它不会重启 Envoy。
更新是异步的；命令会轮询代理响应，确认目标版本生效后再成功退出。

## 修改配置

直接编辑 `labs/对应实验/envoy.yaml`，然后执行 `validate` 与 `start`。
`start` 不会覆盖你的文件。
如需做破坏性练习，先复制一份配置作为备份；恢复时只恢复你自己修改的字段。

`scripts/build_configs.py` 是资料作者生成初始 YAML 的工具，不是学习前置步骤。
它只创建缺失文件，不覆盖现有文件。日常实验不要运行它。

## 端口冲突

在 `.env` 修改 `PROXY_PORT` / `ADMIN_PORT` 后重新启动；
也可以仅对一次启动设置：

```bash
PROXY_PORT=18081 ADMIN_PORT=19001 bash lab.sh start 01
```

后续 curl 使用新端口。测试容器通过 Docker 内部地址访问，不依赖宿主机端口。
不要为了处理冲突而停止不属于本项目的容器。
