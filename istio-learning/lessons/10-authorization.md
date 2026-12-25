# 10 授权：给身份设访问边界

目标：在 mTLS 之上执行服务账号白名单。预计 60 分钟。

## 学习

实验 07 在 echo 上设置 ALLOW：只有 client 服务账号的 GET 可通过。
有适用的 ALLOW 策略时，请求必须匹配允许规则；还要考虑其他 DENY/CUSTOM 等策略。
本实验没有其他策略，所以可以单独观察这条白名单。
selector 的作用域很重要：这里选的是服务端 echo，不是“选择来源 client”。

服务端 mTLS 提供可信 peer identity，再由授权逻辑判断 principal。
伪造 `x-user: client` 不能改变 TLS 工作负载身份。
HTTP method 限制依赖 L7 解析，本课不泛化到所有 TCP 协议。

## 练习

```bash
bash lab.sh select 07
bash lab.sh request
bash lab.sh request --client intruder
bash lab.sh request --client plain
bash lab.sh test 07
```

在 [策略](../labs/07-authorization.yaml) 中分别圈出目标 selector、
来源 principal 和 method。
测试额外验证 intruder 伪造 Header 仍然 403。

## 测试

1. `selector: app=echo` 选择的是谁？
2. 403 与 STRICT 明文失败为什么是两种层次？
3. 删除本实验唯一的 ALLOW 策略，是否等于“默认拒绝所有”？

完成标准：正例、错误身份、伪造 Header、明文四项都有证据。
[答案](../docs/answers.md) · [下一课](11-observability.md)
