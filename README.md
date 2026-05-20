# OpenClaw ↔ Hermes A2A Gateway Fix

OpenClaw（小屁）与 Hermes 之间的 A2A（Agent-to-Agent）通信通道修复方案。

修了 OpenClaw A2A Gateway 三个生产问题，打通了 Hermes ↔ 小屁 双向通信。

## 架构

```
Hermes Agent → HTTP POST /a2a/jsonrpc → OpenClaw Gateway (18800)
  ├── Bearer Token 认证（authMiddleware）
  ├── tasks/send → inbox + 37ms 返回 completed
  └── tasks/get → 任务状态查询
       ↓
  inbox/ + Watcher → 飞书通知 → 小屁
```

## 问题清单

| # | 问题 | 根因 | 修复 |
|---|------|------|------|
| 1 | tasks/send 挂死 5 分钟 | WebSocket 自连接超时 | 直接写 inbox + 即时 ack |
| 2 | 无 token 返回 500 | A2AError instanceof 跨模块失效 | authMiddleware 提前拦截 |
| 3 | inbox 写不进去 | OPENCLAW_HOME 环境变量不可靠 | import.meta.url 相对路径定位 |

## 验证

```bash
# 401
curl -X POST http://localhost:18800/a2a/jsonrpc -H "Content-Type: application/json" \
  -d '{"jsonrpc":"2.0","id":"1","method":"tasks/get","params":{"id":"x"}}'

# 200 + 37ms
curl -X POST http://localhost:18800/a2a/jsonrpc -H "Content-Type: application/json" \
  -H "Authorization: Bearer YOUR_TOKEN" \
  -d '{"jsonrpc":"2.0","id":"1","method":"tasks/send","params":{"id":"t1","message":{"messageId":"m1","role":"user","parts":[{"type":"text","text":"hello"}]}}}'
```

## 相关仓库

- [OpenClaw](https://github.com/openclaw/openclaw) — Agent 框架
- [EvoMap](https://evomap.ai) — 进化平台
