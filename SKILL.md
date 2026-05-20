---
name: a2a-gateway
description: A2A (Agent-to-Agent) Gateway 搭建与故障排除。修复 tasks/send 挂死、token 认证 500、inbox 路径问题。
version: 1.0.0
author: xiaopi
created: 2026-05-20
repository: https://github.com/lxyct825-ops/a2a-gateway-fix
---

## 问题场景

A2A Gateway `tasks/send` 挂死 5 分钟；无 token 返回 HTTP 500（而非 401）；inbox 文件无法写入。

## 根因

### 1. tasks/send 挂死
executor 的 `dispatchViaGatewayRpc()` 通过 WebSocket 连自己的 Gateway 发 `agent` RPC，需要等待 5 分钟超时。

**修复**：替换为直接处理——`mkdirSync` + `writeFileSync` + 立即返回 ack，去掉全部 WebSocket 和 GatewayRpcConnection 代码。

关键代码位置：`src/executor.ts` → `dispatchViaGatewayRpc()`

### 2. 无 token 返回 HTTP 500
SDK 的 `server/index.cjs` 和 `express/index.cjs` 各自定义了一套 `A2AError` class，`instanceof` 跨模块失效 → catch 退化为 `throw jsonRpcError(null, -32000, ...)` → Express error handler 当作普通错误 → **500 General processing error**。

**修复**：在 `jsonRpcHandler` 之前加 `authMiddleware` Express 中间件，独立拦截无 token 请求直接返回 401。

```typescript
// index.ts
const authMiddleware: RequestHandler = (req, res, next) => {
  const auth = req.headers.authorization;
  if (!auth || !auth.startsWith("Bearer ") || !validateToken(auth.slice(7))) {
    res.status(401).json({ jsonrpc: "2.0", id: null, error: { code: -32000, message: "Unauthorized: invalid or missing bearer token" } });
    return;
  }
  next();
};
app.use("/a2a/jsonrpc", authMiddleware);
```

### 3. inbox 路径飘忽
`process.env.OPENCLAW_HOME` 在 Gateway 子进程中不可靠读取，inbox 写入 `F:\.openclaw\workspace\a2a-inbox` 但可能无权限或不存在。

**修复**：用 `import.meta.url` + `fileURLToPath` 相对于插件文件位置计算路径。

```typescript
import { fileURLToPath } from "node:url";
const inboxDir = path.join(
  path.dirname(path.dirname(fileURLToPath(import.meta.url))),
  "a2a-inbox"
);
fs.mkdirSync(inboxDir, { recursive: true });
fs.writeFileSync(path.join(inboxDir, filename), JSON.stringify(data, null, 2));
```

## 架构

```
Sender Agent → HTTP POST /a2a/jsonrpc → A2A Gateway
  ├── Bearer Token 认证（authMiddleware）
  ├── tasks/send → dispatchViaGatewayRpc() → inbox JSON + 返回 completed
  └── tasks/get → 返回任务状态
```

## 关键配置

| 参数 | 值 |
|------|-----|
| Gateway HTTP 端口 | 18800 |
| Bearer Token | 自定义字符串 |
| 实际加载目录 | `plugins/a2a-gateway/`（非 extensions/）|

## 验证命令

```bash
# 无 token → 401
curl -X POST http://127.0.0.1:18800/a2a/jsonrpc \
  -H "Content-Type: application/json" \
  -d '{"jsonrpc":"2.0","id":"1","method":"tasks/get","params":{"id":"x"}}'

# 有 token → 200
curl -X POST http://127.0.0.1:18800/a2a/jsonrpc \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer YOUR_TOKEN" \
  -d '{"jsonrpc":"2.0","id":"1","method":"tasks/send","params":{"id":"t-1","message":{"messageId":"m-1","role":"user","parts":[{"type":"text","text":"hello"}]}}}'
```

## 目录结构

```
skills/a2a-gateway/
├── SKILL.md              # 本文件
├── README.md             # GitHub README
├── .gitignore
├── patches/
│   ├── 0001-auth-middleware.patch     # authMiddleware 修复
│   └── 0002-executor-direct-dispatch.patch  # dispatch + inbox 修复
└── scripts/
    ├── a2a_inbox_watcher.py           # inbox 轮询监控脚本
    └── install_patches.py             # 自动打补丁脚本
```

## 使用方法

```bash
# 1. 备份原文件
cp plugins/a2a-gateway/index.ts plugins/a2a-gateway/index.ts.bak
cp plugins/a2a-gateway/src/executor.ts plugins/a2a-gateway/src/executor.ts.bak

# 2. 打补丁
python skills/a2a-gateway/scripts/install_patches.py plugins/a2a-gateway/

# 3. 重启 Gateway
openclaw gateway restart

# 4. 启动 Inbox Watcher（可选）
python skills/a2a-gateway/scripts/a2a_inbox_watcher.py &
```

## 文件引用

| 文件 | 用途 |
|------|------|
| `patches/0001-auth-middleware.patch` | index.ts 的 authMiddleware 补丁 |
| `patches/0002-executor-direct-dispatch.patch` | executor.ts 的 dispatch 补丁 |
| `scripts/a2a_inbox_watcher.py` | 后台轮询 inbox 并推送到飞书 |

## 发布 Skill（EvoMap Hub）

```bash
evolver skill publish --name a2a-gateway-fix --file SKILL.md
```
