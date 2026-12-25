# 历史验证摘要

本页是迁移前真实运行结果的人工摘要，不是本次迁移重新执行容器测试的证明。
原始日志、环境快照和容器标识不随公开仓库发布。
新运行产生的 JSON/TXT 报告默认被 Git 忽略；不要直接上传。

## 已验证范围

2026-12-02（Asia/Shanghai）的最终 Docker 验证：

- 12 个实验全部通过，共 58 条集成断言；每份配置先通过 Envoy 配置校验。
- 宿主机额外 7 条检查通过：端口仅绑定回环地址、动态路由 v1 → v2 → v1、
  路由切换前后容器 ID / 启动时间 / 重启次数不变。
- 环境基线：ARM64、Docker Engine 28.3.3、Compose v2.39.2-desktop.1、
  Envoy v1.36.4；公开镜像 digest 见 `../.env.example`。
- 实验容器和专用网络已在当时清理。

后续源码导航校验覆盖固定 commit、36 个文件、64 个定位字符串；
未编译 Envoy，也未执行其 C++ 单元测试。

| 实验 | 自动验证 |
|---|---|
| 01 | 代理转发、路径/查询、请求 ID、运行配置 |
| 02～03 | 路径/Host 路由、未匹配 404 |
| 04～05 | 多实例、权重分流的统计范围 |
| 06～07 | 慢请求超时、重试成功/耗尽与指标 |
| 08～09 | 主动健康检查、被动剔除与恢复 |
| 10～11 | 并发溢出、释放后恢复、本地限流 |
| 12 | 文件 RDS 更新、版本收敛、无重启证据 |

不覆盖 TLS/mTLS、生产性能、真实 gRPC 控制平面、ADS、EDS 或 Kubernetes。
历史测试通过不代表你的机器、修改后的配置或未来版本已经通过。

## 本地复现

按 [入口说明](../README.md) 准备 `.env`，在本资料目录执行：

```bash
python3 scripts/check_materials.py
bash lab.sh test-all
bash lab.sh start 12
python3 scripts/host_smoke.py
bash lab.sh stop
```

`test-all` 生成 `summary.json` 和 `01.json`～`12.json`；
宿主机检查生成 `host-smoke.json`。单场景测试不会更新完整汇总。
测试会重建本项目容器但不覆盖教材 YAML，报告会覆盖同名本地文件。
源码检查方式见 [维护说明](../../LEARNING.md)。
