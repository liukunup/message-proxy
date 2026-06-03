# 通用公网消息代理系统设计文档

**创建日期：** 2026-06-03
**状态：** 已批准

---

## 1. 系统概述

### 1.1 项目目标

开发部署在 Cloudflare Workers 上的通用公网消息代理服务端，作为移动端 App 和内网 Agent 之间的桥梁，提供消息推送、任务分发、设备管理等核心功能。

### 1.2 核心需求

- **消息推送**：移动端和内网 Agent 之间的实时消息传递
- **任务分发**：通过消息队列分发 HTTP 请求、Shell 命令等任务给 Agent 执行
- **设备管理**：管理内网 Agent 的注册、审批、状态监控
- **移动端推送**：通过 WebSocket 实时推送消息到移动端 App

---

## 2. 架构设计

### 2.1 整体架构

```
┌─────────────┐     ┌─────────────────────────────────────────────┐     ┌─────────────┐
│   移动端     │◄───►│          Cloudflare Workers (Python)        │◄───►│   内网      │
│   App       │     │  ┌─────────┐  ┌─────────┐  ┌─────────────┐ │     │   Agent     │
│  (Flutter)  │     │  │  D1 DB  │  │ Durable  │  │   管理后台   │ │     │   (Go)      │
└─────────────┘     │  │         │  │ Objects  │  │  (Next.js)  │ │     └─────────────┘
                    │  └─────────┘  └──────────┘  └─────────────┘ │
                    └─────────────────────────────────────────────┘
```

### 2.2 数据流向

| 方向 | 协议 | 说明 |
|------|------|------|
| 移动端 → 后端 | REST API | 登录、发送消息 |
| 后端 → 移动端 | WebSocket (Durable Objects) | 实时推送 |
| Agent → 后端 | REST API | 注册、心跳、轮询、结果上报 |
| 后端 → Agent | 轮询响应 | 返回待处理消息/任务 |

### 2.3 技术栈

| 组件 | 技术 | 说明 |
|------|------|------|
| 后端 API | Cloudflare Workers (Python) + D1 | 数据存储 |
| WebSocket | Durable Objects | 移动端实时推送 |
| 管理后台 | Next.js (静态导出) | 毛玻璃风格 SPA |
| 内网 Agent | Go | 长轮询 + 任务执行 |
| 密钥管理 | Cloudflare Workers secrets | 敏感数据存储 |

---

## 3. 数据模型

### 3.1 D1 数据库表

#### users（用户表）

| 字段 | 类型 | 说明 |
|------|------|------|
| id | TEXT PRIMARY KEY | 用户 ID (UUID) |
| username | TEXT UNIQUE | 用户名 |
| password_hash | TEXT | bcrypt 哈希密码 |
| role | TEXT | 角色：admin/mobile |
| created_at | INTEGER | 创建时间戳 |

#### agents（Agent 表）

| 字段 | 类型 | 说明 |
|------|------|------|
| id | TEXT PRIMARY KEY | Agent ID (UUID) |
| name | TEXT | Agent 名称 |
| key_hash | TEXT | 预共享密钥哈希 |
| tags | TEXT | JSON 数组，标签 |
| capabilities | TEXT | JSON 数组，支持的能力 |
| status | TEXT | pending/active/offline |
| last_heartbeat | INTEGER | 最后心跳时间戳 |
| created_at | INTEGER | 创建时间戳 |

#### messages（消息表）

| 字段 | 类型 | 说明 |
|------|------|------|
| id | TEXT PRIMARY KEY | 消息 ID (UUID) |
| type | TEXT | 消息类型 |
| sender_type | TEXT | 发送者类型 |
| sender_id | TEXT | 发送者 ID |
| target_type | TEXT | 接收者类型 |
| target_id | TEXT | 接收者 ID |
| payload | TEXT | 消息内容 (JSON) |
| status | TEXT | pending/delivered/consumed |
| created_at | INTEGER | 创建时间戳 |
| consumed_at | INTEGER | 消费时间戳 |

**消息类型：**
- `agent_task`：发往 Agent 的任务
- `device_notification`：发往移动设备的消息
- `admin_broadcast`：管理员广播
- `task_result`：任务执行结果

**索引策略：**
- `idx_messages_target_status(target_id, status)` — 轮询查询
- `idx_messages_status_created(status, created_at)` — 清理任务

---

## 4. API 接口设计

### 4.1 管理后台 API

| 方法 | 路径 | 认证 | 说明 |
|------|------|------|------|
| POST | `/api/auth/login` | — | 用户名密码登录 |
| GET | `/api/agents` | Bearer | 获取 Agent 列表 |
| POST | `/api/agents/:id/approve` | Bearer | 审批 Agent |
| DELETE | `/api/agents/:id` | Bearer | 删除 Agent |
| GET | `/api/messages` | Bearer | 获取消息列表 |
| GET | `/api/dashboard/stats` | Bearer | 仪表盘统计 |

### 4.2 Agent API

| 方法 | 路径 | 认证 | 说明 |
|------|------|------|------|
| POST | `/api/agent/register` | 预共享密钥 | Agent 注册 |
| POST | `/api/agent/heartbeat` | Agent ID + 密钥 | 心跳 + 获取待处理消息 |
| POST | `/api/agent/poll` | Agent ID + 密钥 | 长轮询（30 秒） |
| POST | `/api/agent/result` | Agent ID + 密钥 | 上报任务结果 |
| POST | `/api/agent/message` | Agent ID + 密钥 | Agent 发送消息给设备 |

### 4.3 移动端 API

| 方法 | 路径 | 认证 | 说明 |
|------|------|------|------|
| POST | `/api/mobile/login` | — | 用户名密码登录 |
| POST | `/api/mobile/message` | Bearer | 发送消息给 Agent |
| GET | `/api/mobile/messages` | Bearer | 首次登录拉取消息 |

### 4.4 WebSocket

**路径：** `/ws`

**事件：**

| 事件 | 方向 | 说明 |
|------|------|------|
| push | 服务端 → 客户端 | 推送新消息到设备 |
| ack | 客户端 → 服务端 | 消息接收确认 |

---

## 5. Agent 生命周期

### 5.1 状态流转

```
[启动] → 自动生成 UUID → [pending] → 管理员审批 → [active]
                                                        ↓
                                          每 60 秒 heartbeat
                                          每 30 秒 poll
                                          5 分钟无心跳 → [offline]
```

### 5.2 注册流程

1. Agent 使用配置中的预共享密钥启动
2. POST `/api/agent/register` 携带密钥 + 元数据
3. 服务端创建 Agent 记录，状态 = `pending`
4. 管理员在后台审批
5. Agent 状态变为 `active`，可接收消息

---

## 6. 消息队列策略

| 策略 | 值 |
|------|------|
| 最大容量 | 10,000 条 |
| 淘汰规则 | FIFO：满时删除最早的 consumed 消息，再删 pending |
| TTL | consumed 消息 14 天后自动过期 |
| pending 消息 | 无过期时间，持续保留直到投递成功 |

---

## 7. 管理后台设计

### 7.1 页面

| 页面 | 路由 | 功能 |
|------|------|------|
| 仪表盘 | `/` | 在线 Agent 数、队列大小、最近消息 |
| Agent 管理 | `/agents` | 列表、审批、阻止、删除 |
| 消息日志 | `/messages` | 按类型/发送方/接收方/日期筛选 |
| 用户管理 | `/users` | 添加/删除管理员 |

### 7.2 UI 风格

- **毛玻璃效果**：backdrop-blur、半透明背景、细微边框
- **主题**：深色主色调，浅色内容区
- **现代 CSS**：可使用 container queries、:has() 等新特性
- **不兼容旧浏览器**

---

## 8. 项目结构

```
message-proxy/
├── backend/                    # Cloudflare Workers (Python)
│   ├── src/
│   │   ├── entry.py           # Workers 入口
│   │   ├── api/                # API 路由处理
│   │   │   ├── auth.py
│   │   │   ├── agents.py
│   │   │   ├── messages.py
│   │   │   └── mobile.py
│   │   ├── db/                 # D1 操作层
│   │   │   ├── schema.py       # 建表 SQL
│   │   │   └── repository.py   # 数据访问
│   │   ├── models/             # 数据模型
│   │   │   ├── user.py
│   │   │   ├── agent.py
│   │   │   └── message.py
│   │   ├── auth/               # 认证逻辑
│   │   │   ├── token.py
│   │   │   └── middleware.py
│   │   └── ws/                 # WebSocket / Durable Objects
│   ├── public/                 # 管理后台构建产物（静态导出）
│   ├── wrangler.jsonc
│   └── pyproject.toml
├── agent/                      # Go Agent
│   ├── cmd/
│   │   └── agent/
│   │       └── main.go
│   ├── internal/
│   │   ├── config/
│   │   ├── executor/
│   │   ├── api/
│   │   └── poll/
│   ├── go.mod
│   └── ...
├── webui/                      # 管理后台源码（Next.js）
│   ├── app/
│   │   ├── page.tsx            # 仪表盘
│   │   ├── agents/
│   │   ├── messages/
│   │   └── users/
│   ├── components/
│   │   └── ui/                 # 组件库（毛玻璃风格）
│   ├── lib/
│   └── ...
└── docs/
    └── plans/
        └── 2026-06-03-message-proxy-design.md
```

---

## 9. 安全设计

| 措施 | 说明 |
|------|------|
| 密码存储 | bcrypt (cost factor 12) |
| Agent 密钥 | HMAC 哈希后存储 |
| Bearer Token | 24 小时有效期，有活动自动刷新 |
| Agent 隔离 | Agent 只能读取 target_id 为自己 ID 的消息 |
| 移动端隔离 | 只能发送/接收属于自己用户的消息 |

---

## 10. 部署

### 10.1 部署流程

```bash
# 1. 构建管理后台
cd webui && npm run build

# 2. 复制构建产物到 backend/public/
cp -r webui/out/* backend/public/

# 3. 部署到 Cloudflare Workers
cd backend && wrangler deploy
```

### 10.2 CI/CD (GitHub Actions)

- **PR → 预发环境**：自动部署到 staging
- **Merge to main → 生产环境**：自动部署到 production

### 10.3 密钥管理

使用 `wrangler secret put` 管理敏感数据：
- `ADMIN_PASSWORD_SALT`
- `AGENT_SHARED_KEY`
- `JWT_SECRET`

---

## 11. 待定项

| 项 | 状态 | 说明 |
|----|------|------|
| FCM/APNs 集成 | 待定 | 移动端推送可能需要原生推送服务 |
| 消息加密 | 待定 | 端到端加密需求未确定 |
| 消息重试机制 | 待定 | 投递失败后的重试策略 |

---

## 12. 验收标准

1. ✅ Agent 可成功注册并被管理员审批
2. ✅ 移动端登录后可收到实时推送
3. ✅ 管理后台可查看所有 Agent 状态
4. ✅ 消息队列达到 10,000 条时自动淘汰旧消息
5. ✅ 已消费消息 14 天后自动清理
6. ✅ 管理后台部署后可通过 Workers 访问
