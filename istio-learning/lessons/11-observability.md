# 11 观察三份事实：声明、代理、流量

目标：建立可复用的排障顺序。预计 60～90 分钟。

## 学习

声明配置回答“我想要什么”；proxy-config 回答“某个代理拿到了什么”；
实际请求回答“此刻发生了什么”。三者不能相互替代。
`istioctl analyze` 能查一类配置问题，不是全能正确性证明。
`proxy-status` 能观察同步状态，SYNCED 不代表应用健康或授权符合业务要求。
1.32.1 的默认摘要只展示订阅类型；加 `--verbosity 1` 才展示逐类状态，
自动测试则读取 JSON 并检查四个代理的 CDS/EDS/LDS/RDS 都已同步。

## 练习

```bash
bash lab.sh test 08
bash lab.sh select 02
bash lab.sh inspect
bash lab.sh request --canary
```

打开 `results/proxy-inspect.json`，寻找：
HTTP listener、Header route、v1/v2 cluster、endpoint 地址。
与 `labs/02-headers.yaml` 对照，说明转换前后哪个字段表达同一意图。

练习排错：不修改环境，分别写出“错 namespace”“没有 endpoint”
“STRICT 明文失败”“ALLOW 不匹配”各自的首个检查命令。
参考 [排障手册](../docs/troubleshooting.md)。

## 测试

1. apply 成功后为什么仍需要查运行配置？
2. SYNCED 能排除后端应用错误吗？
3. 为什么从 plain 测灰度路由会得出错误结论？

完成标准：保存一份 xDS 快照与对应实际请求；说出本套未装监控平台。
[答案](../docs/answers.md) · [下一课](12-gateways.md)
