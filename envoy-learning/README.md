# Envoy 学习实验室

按照「学习 → 练习 → 测试 → 复盘」学习 Envoy。这里不是只有路线图：
包含 16 节中文课程、12 份独立配置、可控故障后端、Docker 环境和自动化测试。

后续衔接：[Istio 学习实验室](../istio-learning/README.md)，
延续相同学习闭环，理解控制面如何为一组 Envoy 生成配置，并练习服务间安全与治理。

## 从这里开始

1. 阅读 [学习路线与进度表](ROADMAP.md)。
2. 打开 [第 01 课：请求路径](lessons/01-request-path.md)。
3. 用下面的命令运行最小实验。
4. 手动观察后再运行测试；先回答课程中的问题，再看 [自测答案](docs/answers.md)。

准备深入实现时，阅读 [Envoy 源码 Overview](docs/source-overview.md)：
沿请求路径认识模块、关键函数与测试，并把 12 个实验映射回源码。
源码链接使用固定 commit 的公开地址；本地克隆是可选项，见 [维护说明](../LEARNING.md)。

```bash
# 从 karmada-examples 仓库根目录开始
cd envoy-learning
cp .env.example .env  # 首次运行；已有 .env 时不要覆盖
bash lab.sh start 01
curl -i 'http://127.0.0.1:18080/hello'
bash lab.sh test 01
```

约定：后续所有命令都在这个目录执行。宿主机需要 Docker Desktop、
Docker Compose、Python 3.10+ 和 curl；不需要本地安装 Envoy 或 Python 第三方库。

## 目录

```text
envoy-learning/
├── README.md                 # 入口与安全说明
├── ROADMAP.md                # 16 课路线、实验映射、进度勾选
├── lessons/                  # 每课：学习、练习、测试、完成标准
├── docs/
│   ├── concepts.md           # 核心概念与配置层级
│   ├── commands.md           # 常用操作、命令的副作用
│   ├── troubleshooting.md    # 排障步骤
│   ├── answers.md            # 每课自测参考答案
│   ├── source-overview.md    # 固定版本源码概览、调用路径和阅读顺序
│   ├── source-reading-map.json # 源码文件、符号与测试定位清单
│   └── sources.md            # 官方阅读资料
├── labs/                     # 12 份可直接修改的 envoy.yaml
├── backend/server.py         # 可延迟、失败、恢复的实验后端
├── tests/test_lab.py          # 对真实 Envoy 发请求的自动测试
├── scripts/                  # 实验管理和配置生成工具
├── notes/                    # 实验记录模板、综合验收题
├── results/                  # 历史验证摘要；新报告仅保留本地
├── compose.yaml
└── .env.example              # 公开镜像 digest 和本地教学端口
```

## 操作速查

```bash
bash lab.sh list             # 列出 12 个实验
bash lab.sh start 02         # 切换到实验 02，重建本项目容器
bash lab.sh validate 02      # 只用 Envoy 校验该配置
bash lab.sh validate all     # 校验全部配置
bash lab.sh test 02          # 重建实验 02，再执行自动断言
bash lab.sh test-all         # 依次重建、测试全部 12 个实验
bash lab.sh status
bash lab.sh logs
bash lab.sh stop             # 移除本实验容器和网络，保留资料、报告和镜像
```

`start` / `test` / `test-all` 会重置后端内存状态、统计和限流令牌，但不会覆盖你编辑的
`labs/*/envoy.yaml`。一次只运行一个实验；不要同时执行多条 start/test/switch 命令。
`test` 是基准测试：修改配置后断言失败可能正是你预期的新行为，应先恢复基线再回归。

## 地址与隔离

| 用途 | 宿主机地址 | 容器内地址 |
|---|---|---|
| 代理入口 | `http://127.0.0.1:18080` | `envoy:10000` |
| 管理接口 | `http://127.0.0.1:19000` | `envoy:9901` |
| 用户服务 | 不发布端口 | `users:8080` |
| 订单 v1 实例 A/B | 不发布端口 | `orders-a:8080` / `orders-b:8080` |
| 订单 v2 | 不发布端口 | `orders-v2:8080` |

Compose 服务名在 Docker 网络内解析，不能直接拿到宿主机 curl。
容器中的 `127.0.0.1` 指容器自己，不是你的 Mac。

项目名固定为 `envoy-learning-lab`，不操作其他项目，不挂载 Docker socket，
不使用特权模式，不执行全局 prune。代理端口与管理端口只绑定 `127.0.0.1`。
没有持久化 Docker 数据卷；停止实验不会删除资料与报告。

这些配置仅供本地教学：使用明文 HTTP、可注入故障的后端、很低的治理阈值和单 worker；
不要直接部署到公网或生产环境。管理接口与后端控制接口不能向不可信用户开放。

## 版本与验证

Envoy 固定为 `v1.36.4`，与 Python 镜像一起锁定到 `.env.example` 中的 digest，
目的是重现实验，不代表当前最新或适合生产的版本。正式部署前需另行检查支持状态和安全更新。

历史验证摘要见 [results/README.md](results/README.md)。为避免暴露运行环境，
原始报告不随仓库发布；运行测试会在本地生成 `results/summary.json`、
`results/01.json` 至 `results/12.json`，并被 Git 忽略。课程自测答案不能替代实际运行结果。
自动测试不包含生产性能、安全审计、TLS/mTLS 或真实 gRPC 控制平面验证。

最后执行 `bash lab.sh stop`，释放本项目占用的资源。
