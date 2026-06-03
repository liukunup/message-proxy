# Go Agent

消息代理系统的内网 Agent，通过长轮询与公网服务通信。

## 构建

```bash
go build -o bin/agent ./cmd/agent
```

## 运行

```bash
./bin/agent -config config.yaml
```

## 配置

参考 `config.yaml`。
