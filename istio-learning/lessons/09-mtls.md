# 09 mTLS 与工作负载身份

目标：区分“加密并证明身份”和“准许该身份访问”。预计 60 分钟。

## 学习

PeerAuthentication 决定接收端要求何种传输认证。
实验只对 `app: echo` 开启 STRICT，而非把整个集群都改掉。
客户端的自动 mTLS 根据目标能力生成传输配置，本实验没有手写 TLS 文件。
身份主要来自 namespace / ServiceAccount，而不是 Pod IP 或 HTTP Header。

STRICT 是服务间认证/传输要求，不是身份允许名单。
因此 intruder 虽然名字叫“入侵者”，仍是受信任网格里的有效工作负载，
没有授权限制时也能访问。

## 练习

```bash
bash lab.sh select 01
bash lab.sh request --client plain
bash lab.sh select 06
bash lab.sh request --client plain
bash lab.sh request
bash lab.sh request --client intruder
bash lab.sh test 06
```

记录 plain 从可用到失败的变化，注意 `status=0` 是测试客户端标记的传输失败。
不要期待 TLS 失败一定返回 HTTP 403：HTTP 可能根本没有建立。

## 测试

1. STRICT 是否自动拒绝其他 ServiceAccount？
2. 为什么测试要包含原本能成功的 plain 基线？
3. 工作负载证书身份等于最终登录用户身份吗？

完成标准：对照三种客户端解释测试结果，准确描述尚未验证的证书轮换等范围。
[答案](../docs/answers.md) · [下一课](10-authorization.md)
