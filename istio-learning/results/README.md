# 历史验证摘要

日期：2026-12-03。以下为迁移前真实运行结果的人工摘要，
不是本次迁移重新执行集群测试的证明，也不是学习完成记录。
原始环境/代理快照、Pod 标识、集群地址与清理日志不随公开仓库发布。
新生成的报告仅保留本地，默认被 Git 忽略。

## 已验证范围

- 官方 kind / istioctl 下载物的 SHA256 校验；固定值见 `../scripts/setup_tools.py`。
- 专用 Docker + kind 环境、Istio 1.32.1 Sidecar/minimal profile。
- 8 个场景、36 项流量断言通过（含每场景基线检查）。
- 14 课、7 份策略、文档链接与 Python 语法；37 个源文件 / 76 个定位点。
- 专用测试集群已在当时删除；未操作其他集群或业务容器。

| 场景 | 自动验证 |
|---|---|
| 01 | 注入、固定 v1、无代理对照 |
| 02 | Header 精确匹配、缺省与不匹配兜底 |
| 03 | 300 请求的权重分流样本；不是精确 80/20 保证 |
| 04 | 慢请求 504、快请求 200 |
| 05 | 第三次成功、三次失败后 503 |
| 06 | STRICT 拒绝明文、网格身份可访问 |
| 07 | 允许 client，拒绝 intruder / 伪造 Header / 明文 |
| 08 | 目标路由和 cluster；四个代理 CDS/EDS/LDS/RDS 均已 ACK |

## 实测修正与边界

- Sidecar 检查同时识别 `containers` 和持续运行的 `initContainers`。
- xDS 检查使用结构化 JSON，不从默认摘要表格寻找 SYNCED 列。
- 禁注入改用 Pod label；最后快照仍有旧 Pod 滚动退出期间的 IST0135
  信息级提示，因此不宣称 analyze “零提示”。
- 未编译 Istio 或运行上游 Go 测试；源码校验只是导航与版本检查。
- 未运行 Gateway、Ambient、ztunnel、waypoint、多集群、JWT、证书轮换、
  CA 换根、压力测试、TLS 抓包或生产安全审计。
- 未安装 Prometheus / Kiali / Jaeger；观测依靠 CLI 与行为测试。

## 本地复现

按 [环境准备](../docs/setup.md) 配置工具，在本资料目录执行：

```bash
python3 scripts/check_materials.py
python3 scripts/setup_tools.py
bash lab.sh start
bash lab.sh test-all
bash lab.sh inspect
bash lab.sh stop
```

运行会在本地生成 `environment.json`、`summary.json`、`01.json`～`08.json`、
`proxy-inspect.json` 等证据；报告会覆盖同名文件，可能包含本机运行环境信息。
完整源码检查见 [维护说明](../../LEARNING.md)，不要将静态检查等同于流量测试。
