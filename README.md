# clash-sub-tidy

整理 Clash 订阅的小工具：找出重复线路、统计节点分布、导出可以安全分享的脱敏配置。

## 为什么做这个

- 机场订阅经常把同一条线路重复下发好几份，客户端里列表又长又乱，切节点也慢
- 想拿自己的配置去群里或 issue 里求助，又怕把服务器地址和密码一起发出去

## 用法

```bash
pip install pyyaml
python3 clash_sub_tidy.py stats    sub.yaml
python3 clash_sub_tidy.py dedupe   sub.yaml -o clean.yaml
python3 clash_sub_tidy.py sanitize sub.yaml -o safe.yaml
```

## 输出长这样

```
节点总数   4
重复节点   1
去重后     3
策略组     2
规则数     1
按类型     vmess×2, trojan×1, ss×1
按地区     HK×2, JP×1, US×1
```

## 说明

- 只依赖 PyYAML，Python 3.9+
- 判断「重复」看的是类型 + 服务器 + 端口 + 密钥，跟节点名无关，所以改过名、加过前缀的重复节点也能认出来
- sanitize 把 server / port / uuid / password / psk / sni 换成占位值，节点名和分组结构保持不变
- examples/sample.yaml 是假数据样例，可以直接拿来试跑

## 这个仓库是怎么来的

我用 AI 辅助写的：描述需求、跑测试、按实际碰到的订阅问题改了几轮。代码在这里，直接用。
