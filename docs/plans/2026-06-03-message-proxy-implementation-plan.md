# 通用公网消息代理系统实现计划

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**目标：** 实现完整的消息代理系统，包含后端 API、管理后台和内网 Agent

**架构：** 三层架构——Cloudflare Workers Python 后端提供 REST API + WebSocket，Next.js 静态导出作为管理后台，Go Agent 通过长轮询获取任务

**技术栈：** Cloudflare Workers (Python) + D1 + Durable Objects，Next.js (静态导出)，Go

---

## 项目初始化

### Task 1: 初始化 Git 工作流

**Files:**
- Modify: `.gitignore`
- Create: `docs/plans/.gitkeep`

**Step 1: 更新 .gitignore**

```gitignore
# Backend
backend/.venv/
backend/node_modules/
backend/.wrangler/
backend/dist/

# WebUI
webui/.next/
webui/out/

# Agent
agent/vendor/
agent/bin/

# IDE
.idea/
.vscode/
*.swp
```

**Step 2: 提交初始结构**

```bash
git add .gitignore docs/plans/.gitkeep
git commit -m "chore: add project gitignore and docs structure"
```

---

## 后端实现

### Task 2: 初始化 Cloudflare Workers 项目

**Files:**
- Modify: `backend/pyproject.toml`
- Modify: `backend/wrangler.jsonc`
- Create: `backend/src/db/schema.sql`

**Step 1: 更新 pyproject.toml 依赖**

```toml
[project]
name = "message-proxy-backend"
version = "0.1.0"
description = "Cloudflare Workers message proxy backend"
requires-python = ">=3.12"
dependencies = [
    "workers-python>=0.1.0",
    "pyjwt>=2.8.0",
    "bcrypt>=4.1.0",
    "D1-python>=0.1.0",
]

[dependency-groups]
dev = [
    "workers-py",
    "workers-runtime-sdk",
]
```

**Step 2: 配置 wrangler.jsonc 添加 D1 和 Durable Objects 绑定**

```jsonc
{
    "$schema": "node_modules/wrangler/config-schema.json",
    "name": "message-proxy",
    "main": "src/entry.py",
    "compatibility_date": "2026-06-03",
    "compatibility_flags": ["python_workers"],
    "assets": { "directory": "./public" },
    "observability": { "enabled": true },
    "d1_databases": [
        {
            "binding": "DB",
            "database_name": "message-proxy-db",
            "database_id": "${D1_DATABASE_ID}"
        }
    ],
    "durable_objects": {
        "bindings": [
            {
                "name": "WS_MANAGER",
                "class_name": "WebSocketManager"
            }
        ]
    }
}
```

**Step 3: 创建数据库 schema**

```sql
-- Create tables for message proxy

CREATE TABLE IF NOT EXISTS users (
    id TEXT PRIMARY KEY,
    username TEXT UNIQUE NOT NULL,
    password_hash TEXT NOT NULL,
    role TEXT NOT NULL DEFAULT 'mobile',
    created_at INTEGER NOT NULL DEFAULT (unixepoch())
);

CREATE TABLE IF NOT EXISTS agents (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    key_hash TEXT NOT NULL,
    tags TEXT NOT NULL DEFAULT '[]',
    capabilities TEXT NOT NULL DEFAULT '[]',
    status TEXT NOT NULL DEFAULT 'pending',
    last_heartbeat INTEGER,
    created_at INTEGER NOT NULL DEFAULT (unixepoch())
);

CREATE TABLE IF NOT EXISTS messages (
    id TEXT PRIMARY KEY,
    type TEXT NOT NULL,
    sender_type TEXT NOT NULL,
    sender_id TEXT NOT NULL,
    target_type TEXT NOT NULL,
    target_id TEXT NOT NULL,
    payload TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'pending',
    created_at INTEGER NOT NULL DEFAULT (unixepoch()),
    consumed_at INTEGER
);

-- Indexes for efficient queries
CREATE INDEX IF NOT EXISTS idx_messages_target_status ON messages(target_id, status);
CREATE INDEX IF NOT EXISTS idx_messages_status_created ON messages(status, created_at);
CREATE INDEX IF NOT EXISTS idx_agents_status ON agents(status);
```

**Step 4: 提交**

```bash
git add backend/pyproject.toml backend/wrangler.jsonc backend/src/db/schema.sql
git commit -m "feat: init Cloudflare Workers project with D1 schema"
```

---

### Task 3: 实现数据模型

**Files:**
- Create: `backend/src/models/user.py`
- Create: `backend/src/models/agent.py`
- Create: `backend/src/models/message.py`

**Step 1: 创建 user.py**

```python
from dataclasses import dataclass
from typing import Optional
import time

@dataclass
class User:
    id: str
    username: str
    password_hash: str
    role: str  # 'admin' or 'mobile'
    created_at: int

    @staticmethod
    def new(username: str, password_hash: str, role: str = 'mobile') -> 'User':
        import uuid
        return User(
            id=str(uuid.uuid4()),
            username=username,
            password_hash=password_hash,
            role=role,
            created_at=int(time.time())
        )

    def to_dict(self) -> dict:
        return {
            'id': self.id,
            'username': self.username,
            'role': self.role,
            'created_at': self.created_at
        }

    @staticmethod
    def from_dict(d: dict) -> 'User':
        return User(
            id=d['id'],
            username=d['username'],
            password_hash=d['password_hash'],
            role=d['role'],
            created_at=d['created_at']
        )
```

**Step 2: 创建 agent.py**

```python
from dataclass import dataclass
from typing import List, Optional
import time

@dataclass
class Agent:
    id: str
    name: str
    key_hash: str
    tags: List[str]
    capabilities: List[str]
    status: str  # 'pending', 'active', 'offline'
    last_heartbeat: Optional[int]
    created_at: int

    @staticmethod
    def new(name: str, key_hash: str, tags: List[str], capabilities: List[str]) -> 'Agent':
        import uuid
        return Agent(
            id=str(uuid.uuid4()),
            name=name,
            key_hash=key_hash,
            tags=tags,
            capabilities=capabilities,
            status='pending',
            last_heartbeat=None,
            created_at=int(time.time())
        )

    def to_dict(self) -> dict:
        return {
            'id': self.id,
            'name': self.name,
            'tags': self.tags,
            'capabilities': self.capabilities,
            'status': self.status,
            'last_heartbeat': self.last_heartbeat,
            'created_at': self.created_at
        }

    @staticmethod
    def from_dict(d: dict) -> 'Agent':
        import json
        return Agent(
            id=d['id'],
            name=d['name'],
            key_hash=d['key_hash'],
            tags=json.loads(d['tags']) if isinstance(d['tags'], str) else d['tags'],
            capabilities=json.loads(d['capabilities']) if isinstance(d['capabilities'], str) else d['capabilities'],
            status=d['status'],
            last_heartbeat=d.get('last_heartbeat'),
            created_at=d['created_at']
        )
```

**Step 3: 创建 message.py**

```python
from dataclass import dataclass
from typing import Optional
import json
import time

@dataclass
class Message:
    id: str
    type: str  # 'agent_task', 'device_notification', 'admin_broadcast', 'task_result'
    sender_type: str  # 'mobile', 'agent', 'admin'
    sender_id: str
    target_type: str  # 'agent', 'device'
    target_id: str
    payload: dict
    status: str  # 'pending', 'delivered', 'consumed'
    created_at: int
    consumed_at: Optional[int]

    @staticmethod
    def new(
        msg_type: str,
        sender_type: str,
        sender_id: str,
        target_type: str,
        target_id: str,
        payload: dict
    ) -> 'Message':
        import uuid
        return Message(
            id=str(uuid.uuid4()),
            type=msg_type,
            sender_type=sender_type,
            sender_id=sender_id,
            target_type=target_type,
            target_id=target_id,
            payload=payload,
            status='pending',
            created_at=int(time.time()),
            consumed_at=None
        )

    def to_dict(self) -> dict:
        return {
            'id': self.id,
            'type': self.type,
            'sender_type': self.sender_type,
            'sender_id': self.sender_id,
            'target_type': self.target_type,
            'target_id': self.target_id,
            'payload': self.payload,
            'status': self.status,
            'created_at': self.created_at,
            'consumed_at': self.consumed_at
        }

    def to_json(self) -> str:
        d = self.to_dict()
        d['payload'] = json.dumps(d['payload'])
        return d

    @staticmethod
    def from_dict(d: dict) -> 'Message':
        payload = d['payload']
        if isinstance(payload, str):
            payload = json.loads(payload)
        return Message(
            id=d['id'],
            type=d['type'],
            sender_type=d['sender_type'],
            sender_id=d['sender_id'],
            target_type=d['target_type'],
            target_id=d['target_id'],
            payload=payload,
            status=d['status'],
            created_at=d['created_at'],
            consumed_at=d.get('consumed_at')
        )
```

**Step 4: 提交**

```bash
git add backend/src/models/user.py backend/src/models/agent.py backend/src/models/message.py
git commit -m "feat: add data models for User, Agent, Message"
```

---

### Task 4: 实现数据库操作层

**Files:**
- Create: `backend/src/db/repository.py`

**Step 1: 实现 repository.py**

```python
import json
from typing import List, Optional, Tuple
from .user import User
from .agent import Agent
from .message import Message

class Repository:
    def __init__(self, db):
        self.db = db

    # === User operations ===
    async def create_user(self, user: User) -> None:
        await self.db.exec(
            "INSERT INTO users (id, username, password_hash, role, created_at) VALUES (?, ?, ?, ?, ?)",
            (user.id, user.username, user.password_hash, user.role, user.created_at)
        )

    async def get_user_by_username(self, username: str) -> Optional[User]:
        row = await self.db.exec(
            "SELECT * FROM users WHERE username = ?",
            (username,)
        )
        if row:
            return User.from_dict(row)
        return None

    async def get_user_by_id(self, id: str) -> Optional[User]:
        row = await self.db.exec(
            "SELECT * FROM users WHERE id = ?",
            (id,)
        )
        if row:
            return User.from_dict(row)
        return None

    async def list_users(self) -> List[User]:
        rows = await self.db.exec("SELECT * FROM users ORDER BY created_at DESC")
        return [User.from_dict(row) for row in rows]

    async def delete_user(self, id: str) -> None:
        await self.db.exec("DELETE FROM users WHERE id = ?", (id,))

    # === Agent operations ===
    async def create_agent(self, agent: Agent) -> None:
        await self.db.exec(
            "INSERT INTO agents (id, name, key_hash, tags, capabilities, status, last_heartbeat, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (agent.id, agent.name, agent.key_hash, json.dumps(agent.tags), json.dumps(agent.capabilities), agent.status, agent.last_heartbeat, agent.created_at)
        )

    async def get_agent_by_id(self, id: str) -> Optional[Agent]:
        row = await self.db.exec("SELECT * FROM agents WHERE id = ?", (id,))
        if row:
            return Agent.from_dict(row)
        return None

    async def get_agent_by_key(self, key_hash: str) -> Optional[Agent]:
        row = await self.db.exec("SELECT * FROM agents WHERE key_hash = ?", (key_hash,))
        if row:
            return Agent.from_dict(row)
        return None

    async def update_agent_status(self, id: str, status: str, heartbeat: Optional[int] = None) -> None:
        if heartbeat:
            await self.db.exec(
                "UPDATE agents SET status = ?, last_heartbeat = ? WHERE id = ?",
                (status, heartbeat, id)
            )
        else:
            await self.db.exec(
                "UPDATE agents SET status = ? WHERE id = ?",
                (status, id)
            )

    async def list_agents(self, status: Optional[str] = None) -> List[Agent]:
        if status:
            rows = await self.db.exec("SELECT * FROM agents WHERE status = ? ORDER BY created_at DESC", (status,))
        else:
            rows = await self.db.exec("SELECT * FROM agents ORDER BY created_at DESC")
        return [Agent.from_dict(row) for row in rows]

    async def delete_agent(self, id: str) -> None:
        await self.db.exec("DELETE FROM agents WHERE id = ?", (id,))

    # === Message operations ===
    async def create_message(self, msg: Message) -> None:
        d = msg.to_json()
        await self.db.exec(
            "INSERT INTO messages (id, type, sender_type, sender_id, target_type, target_id, payload, status, created_at, consumed_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (d['id'], d['type'], d['sender_type'], d['sender_id'], d['target_type'], d['target_id'], d['payload'], d['status'], d['created_at'], d['consumed_at'])
        )

    async def get_pending_messages_for_target(self, target_id: str) -> List[Message]:
        rows = await self.db.exec(
            "SELECT * FROM messages WHERE target_id = ? AND status = 'pending' ORDER BY created_at ASC",
            (target_id,)
        )
        return [Message.from_dict(row) for row in rows]

    async def update_message_status(self, id: str, status: str) -> None:
        consumed_at = int(time.time()) if status == 'consumed' else None
        await self.db.exec(
            "UPDATE messages SET status = ?, consumed_at = ? WHERE id = ?",
            (status, consumed_at, id)
        )

    async def list_messages(
        self,
        msg_type: Optional[str] = None,
        status: Optional[str] = None,
        sender_id: Optional[str] = None,
        target_id: Optional[str] = None,
        limit: int = 100,
        offset: int = 0
    ) -> List[Message]:
        query = "SELECT * FROM messages WHERE 1=1"
        params = []

        if msg_type:
            query += " AND type = ?"
            params.append(msg_type)
        if status:
            query += " AND status = ?"
            params.append(status)
        if sender_id:
            query += " AND sender_id = ?"
            params.append(sender_id)
        if target_id:
            query += " AND target_id = ?"
            params.append(target_id)

        query += " ORDER BY created_at DESC LIMIT ? OFFSET ?"
        params.extend([limit, offset])

        rows = await self.db.exec(query, tuple(params))
        return [Message.from_dict(row) for row in rows]

    async def count_messages(self, status: Optional[str] = None) -> int:
        if status:
            row = await self.db.exec("SELECT COUNT(*) as cnt FROM messages WHERE status = ?", (status,))
        else:
            row = await self.db.exec("SELECT COUNT(*) as cnt FROM messages")
        return row[0]['cnt'] if row else 0

    async def cleanup_old_messages(self, days: int = 14) -> int:
        cutoff = int(time.time()) - (days * 86400)
        result = await self.db.exec(
            "DELETE FROM messages WHERE status = 'consumed' AND consumed_at < ?",
            (cutoff,)
        )
        return self.db.changes

    async def enforce_queue_limit(self, max_size: int = 10000) -> int:
        count = await self.count_messages()
        if count <= max_size:
            return 0

        # Delete oldest consumed messages first
        deleted = 0
        while count > max_size:
            result = await self.db.exec(
                "DELETE FROM messages WHERE status = 'consumed' ORDER BY consumed_at ASC LIMIT 100"
            )
            deleted += self.db.changes
            count -= self.db.changes
            if self.db.changes == 0:
                # No more consumed messages, delete oldest pending
                result = await self.db.exec(
                    "DELETE FROM messages WHERE status = 'pending' ORDER BY created_at ASC LIMIT 100"
                )
                deleted += self.db.changes
                count -= self.db.changes
                if self.db.changes == 0:
                    break
        return deleted

    async def get_dashboard_stats(self) -> dict:
        total_agents = await self.db.exec("SELECT COUNT(*) as cnt FROM agents")
        active_agents = await self.db.exec("SELECT COUNT(*) as cnt FROM agents WHERE status = 'active'")
        pending_messages = await self.db.exec("SELECT COUNT(*) as cnt FROM messages WHERE status = 'pending'")
        recent_messages = await self.db.exec(
            "SELECT COUNT(*) as cnt FROM messages WHERE created_at > ?",
            (int(time.time()) - 3600,)
        )

        return {
            'total_agents': total_agents[0]['cnt'] if total_agents else 0,
            'active_agents': active_agents[0]['cnt'] if active_agents else 0,
            'pending_messages': pending_messages[0]['cnt'] if pending_messages else 0,
            'recent_messages': recent_messages[0]['cnt'] if recent_messages else 0
        }
```

**Step 2: 提交**

```bash
git add backend/src/db/repository.py
git commit -m "feat: implement repository layer for database operations"
```

---

### Task 5: 实现认证模块

**Files:**
- Create: `backend/src/auth/token.py`
- Create: `backend/src/auth/middleware.py`

**Step 1: 实现 token.py**

```python
import jwt
import time
import hashlib
import hmac
import secrets
from typing import Optional

JWT_SECRET = None  # Loaded from env
TOKEN_EXPIRY = 86400  # 24 hours

def set_jwt_secret(secret: str):
    global JWT_SECRET
    JWT_SECRET = secret

def create_token(user_id: str, role: str) -> str:
    payload = {
        'sub': user_id,
        'role': role,
        'iat': int(time.time()),
        'exp': int(time.time()) + TOKEN_EXPIRY
    }
    return jwt.encode(payload, JWT_SECRET, algorithm='HS256')

def verify_token(token: str) -> Optional[dict]:
    try:
        payload = jwt.decode(token, JWT_SECRET, algorithms=['HS256'])
        return payload
    except jwt.ExpiredSignatureError:
        return None
    except jwt.InvalidTokenError:
        return None

def hash_key(key: str) -> str:
    return hashlib.sha256(key.encode()).hexdigest()

def verify_key(key: str, key_hash: str) -> bool:
    return hmac.compare_digest(hash_key(key), key_hash)

def generate_key() -> str:
    return secrets.token_urlsafe(32)

def create_agent_key_hash(key: str) -> str:
    return hash_key(key)
```

**Step 2: 实现 middleware.py**

```python
from workers import Request, Response
from .token import verify_token

async def auth_middleware(request: Request, get_response):
    path = request.url.path

    # Public paths - no auth required
    public_paths = ['/api/auth/login', '/api/agent/register', '/api/mobile/login', '/ws']
    if any(path.startswith(p) for p in public_paths):
        return await get_response()

    # Extract token from Authorization header
    auth_header = request.headers.get('Authorization')
    if not auth_header or not auth_header.startswith('Bearer '):
        return Response.json({'error': 'Unauthorized'}, status=401)

    token = auth_header[7:]
    payload = verify_token(token)
    if not payload:
        return Response.json({'error': 'Invalid or expired token'}, status=401)

    # Attach user info to request
    request.user_id = payload['sub']
    request.user_role = payload['role']

    return await get_response()

def require_role(role: str):
    def decorator(handler):
        async def wrapper(request, *args, **kwargs):
            if getattr(request, 'user_role', None) != role:
                return Response.json({'error': 'Forbidden'}, status=403)
            return await handler(request, *args, **kwargs)
        return wrapper
    return decorator
```

**Step 3: 提交**

```bash
git add backend/src/auth/token.py backend/src/auth/middleware.py
git commit -m "feat: implement JWT auth and middleware"
```

---

### Task 6: 实现 API 路由

**Files:**
- Create: `backend/src/api/auth.py`
- Create: `backend/src/api/agents.py`
- Create: `backend/src/api/messages.py`
- Create: `backend/src/api/mobile.py`
- Create: `backend/src/api/dashboard.py`

**Step 1: 实现 auth.py**

```python
import bcrypt
from workers import Response
from ..auth.token import create_token

async def login(request):
    data = await request.json()
    username = data.get('username')
    password = data.get('password')

    if not username or not password:
        return Response.json({'error': 'Missing credentials'}, status=400)

    # Get user from DB
    user = await request.app.db.get_user_by_username(username)
    if not user:
        return Response.json({'error': 'Invalid credentials'}, status=401)

    # Verify password
    if not bcrypt.checkpw(password.encode(), user.password_hash.encode()):
        return Response.json({'error': 'Invalid credentials'}, status=401)

    token = create_token(user.id, user.role)
    return Response.json({
        'token': token,
        'user': user.to_dict()
    })

async def register_admin(request):
    data = await request.json()
    username = data.get('username')
    password = data.get('password')

    if not username or not password:
        return Response.json({'error': 'Missing fields'}, status=400)

    # Hash password
    password_hash = bcrypt.hashpw(password.encode(), bcrypt.gensalt(12)).decode()

    user = User.new(username, password_hash, 'admin')
    await request.app.db.create_user(user)

    return Response.json({'user': user.to_dict()}, status=201)
```

**Step 2: 实现 agents.py**

```python
from workers import Response
from ..auth.token import verify_key, create_agent_key_hash

async def register_agent(request):
    data = await request.json()
    name = data.get('name')
    key = data.get('key')
    tags = data.get('tags', [])
    capabilities = data.get('capabilities', [])

    # Verify the pre-shared key
    key_hash = create_agent_key_hash(key)
    # TODO: Verify against configured master key

    agent = Agent.new(name, key_hash, tags, capabilities)
    await request.app.db.create_agent(agent)

    return Response.json({
        'agent_id': agent.id,
        'status': agent.status
    }, status=201)

async def list_agents(request):
    status = request.query.get('status')
    agents = await request.app.db.list_agents(status)
    return Response.json({'agents': [a.to_dict() for a in agents]})

async def approve_agent(request, agent_id):
    agent = await request.app.db.get_agent_by_id(agent_id)
    if not agent:
        return Response.json({'error': 'Agent not found'}, status=404)

    await request.app.db.update_agent_status(agent_id, 'active')
    return Response.json({'status': 'active'})

async def delete_agent(request, agent_id):
    await request.app.db.delete_agent(agent_id)
    return Response.json({'status': 'deleted'})
```

**Step 3: 实现 messages.py**

```python
from workers import Response

async def list_messages(request):
    msg_type = request.query.get('type')
    status = request.query.get('status')
    sender_id = request.query.get('sender_id')
    target_id = request.query.get('target_id')
    limit = int(request.query.get('limit', 100))
    offset = int(request.query.get('offset', 0))

    messages = await request.app.db.list_messages(
        msg_type=msg_type,
        status=status,
        sender_id=sender_id,
        target_id=target_id,
        limit=limit,
        offset=offset
    )

    return Response.json({
        'messages': [m.to_dict() for m in messages]
    })

async def create_message(request):
    data = await request.json()
    msg = Message.new(
        msg_type=data['type'],
        sender_type=data['sender_type'],
        sender_id=data['sender_id'],
        target_type=data['target_type'],
        target_id=data['target_id'],
        payload=data['payload']
    )

    await request.app.db.create_message(msg)

    # Enforce queue limit
    await request.app.db.enforce_queue_limit()

    return Response.json({'message': msg.to_dict()}, status=201)
```

**Step 4: 实现 mobile.py**

```python
from workers import Response

async def send_message_to_agent(request):
    data = await request.json()
    agent_id = data.get('agent_id')
    payload = data.get('payload')

    # Create message for agent
    msg = Message.new(
        msg_type='agent_task',
        sender_type='mobile',
        sender_id=request.user_id,
        target_type='agent',
        target_id=agent_id,
        payload=payload
    )

    await request.app.db.create_message(msg)

    # If agent has active WS connection, push via DO
    await request.app.ws_manager.push_to_agent(agent_id, msg.to_dict())

    return Response.json({'message': msg.to_dict()}, status=201)

async def get_messages(request):
    messages = await request.app.db.list_messages(
        target_type='device',
        target_id=request.user_id,
        status='pending'
    )

    return Response.json({'messages': [m.to_dict() for m in messages]})
```

**Step 5: 实现 dashboard.py**

```python
from workers import Response

async def get_stats(request):
    stats = await request.app.db.get_dashboard_stats()
    return Response.json(stats)
```

**Step 6: 提交**

```bash
git add backend/src/api/auth.py backend/src/api/agents.py backend/src/api/messages.py backend/src/api/mobile.py backend/src/api/dashboard.py
git commit -m "feat: implement API routes for auth, agents, messages, mobile, dashboard"
```

---

### Task 7: 实现 Agent API（轮询接口）

**Files:**
- Create: `backend/src/api/agent_api.py`

**Step 1: 实现 agent_api.py**

```python
from workers import Response, Workers
from ..models.agent import Agent
from ..models.message import Message
from ..auth.token import verify_key, create_agent_key_hash
import json

@Workers.router.post("/api/agent/heartbeat")
async def agent_heartbeat(request: Request):
    data = await request.json()
    agent_id = data.get('agent_id')
    key = data.get('key')

    agent = await request.app.db.get_agent_by_id(agent_id)
    if not agent:
        return Response.json({'error': 'Agent not found'}, status=404)

    if not verify_key(key, agent.key_hash):
        return Response.json({'error': 'Unauthorized'}, status=401)

    # Update heartbeat
    now = int(time.time())
    await request.app.db.update_agent_status(agent_id, 'active', now)

    # Get pending messages
    messages = await request.app.db.get_pending_messages_for_target(agent_id)

    return Response.json({
        'status': 'active',
        'messages': [m.to_dict() for m in messages]
    })

@Workers.router.post("/api/agent/poll")
async def agent_poll(request: Request):
    data = await request.json()
    agent_id = data.get('agent_id')
    key = data.get('key')
    timeout = int(data.get('timeout', 30))  # Default 30s

    agent = await request.app.db.get_agent_by_id(agent_id)
    if not agent:
        return Response.json({'error': 'Agent not found'}, status=404)

    if not verify_key(key, agent.key_hash):
        return Response.json({'error': 'Unauthorized'}, status=401)

    # Update heartbeat
    now = int(time.time())
    await request.app.db.update_agent_status(agent_id, 'active', now)

    # Poll for messages with simple long-polling simulation
    # In real implementation, this would use Durable Objects for efficient waiting
    messages = await request.app.db.get_pending_messages_for_target(agent_id)

    # If no messages, wait a bit and check again (simple polling fallback)
    if not messages:
        import asyncio
        await asyncio.sleep(min(timeout, 5))  # Max 5s to avoid CF timeout
        messages = await request.app.db.get_pending_messages_for_target(agent_id)

    return Response.json({
        'messages': [m.to_dict() for m in messages]
    })

@Workers.router.post("/api/agent/result")
async def agent_result(request: Request):
    data = await request.json()
    agent_id = data.get('agent_id')
    key = data.get('key')
    message_id = data.get('message_id')
    result = data.get('result')
    success = data.get('success', True)

    agent = await request.app.db.get_agent_by_id(agent_id)
    if not agent or not verify_key(key, agent.key_hash):
        return Response.json({'error': 'Unauthorized'}, status=401)

    # Update message status
    await request.app.db.update_message_status(message_id, 'consumed')

    # If there's a result to push to device, create a new message
    if result and data.get('push_to_device'):
        device_id = data.get('device_id')
        result_msg = Message.new(
            msg_type='task_result',
            sender_type='agent',
            sender_id=agent_id,
            target_type='device',
            target_id=device_id,
            payload={'result': result, 'success': success, 'original_message_id': message_id}
        )
        await request.app.db.create_message(result_msg)

        # Push via WebSocket if connected
        await request.app.ws_manager.push_to_device(device_id, result_msg.to_dict())

    return Response.json({'status': 'ok'})

@Workers.router.post("/api/agent/message")
async def agent_send_message(request: Request):
    data = await request.json()
    agent_id = data.get('agent_id')
    key = data.get('key')
    device_id = data.get('device_id')
    payload = data.get('payload')

    agent = await request.app.db.get_agent_by_id(agent_id)
    if not agent or not verify_key(key, agent.key_hash):
        return Response.json({'error': 'Unauthorized'}, status=401)

    msg = Message.new(
        msg_type='device_notification',
        sender_type='agent',
        sender_id=agent_id,
        target_type='device',
        target_id=device_id,
        payload=payload
    )

    await request.app.db.create_message(msg)

    # Push via WebSocket
    await request.app.ws_manager.push_to_device(device_id, msg.to_dict())

    return Response.json({'message': msg.to_dict()}, status=201)
```

**Step 2: 提交**

```bash
git add backend/src/api/agent_api.py
git commit -m "feat: implement agent polling and messaging API"
```

---

### Task 8: 实现 WebSocket (Durable Objects)

**Files:**
- Create: `backend/src/ws/websocket.py`

**Step 1: 实现 websocket.py**

```python
from workers import DurableObject

class WebSocketManager(DurableObject):
    def __init__(self, state):
        self.state = state
        self.connections = self.state.get('connections') or {}

    async def websocket(self, request):
        # Upgrade to WebSocket
        ws = request.wait_for_websocket()

        device_id = request.query.get('device_id')
        if not device_id:
            await ws.close(4000, 'Missing device_id')
            return

        # Register connection
        self.connections[device_id] = ws
        self.state.put('connections', self.connections)

        try:
            while True:
                msg = await ws.receive()
                if msg is None:
                    break

                # Handle incoming messages (e.g., ack)
                try:
                    data = json.loads(msg)
                    if data.get('type') == 'ack':
                        message_id = data.get('message_id')
                        # Update message status
                        await self.update_message_status(message_id, 'consumed')
                except json.JSONDecodeError:
                    pass
        finally:
            # Cleanup
            if device_id in self.connections:
                del self.connections[device_id]
            self.state.put('connections', self.connections)

    async def push_to_device(self, device_id: str, message: dict):
        if device_id in self.connections:
            ws = self.connections[device_id]
            await ws.send(json.dumps({
                'type': 'push',
                'data': message
            }))
            return True
        return False

    async def broadcast_to_all(self, message: dict):
        for ws in self.connections.values():
            await ws.send(json.dumps({
                'type': 'broadcast',
                'data': message
            }))
```

**Step 2: 提交**

```bash
git add backend/src/ws/websocket.py
git commit -m "feat: implement WebSocket via Durable Objects for real-time push"
```

---

### Task 9: 更新 Workers 入口

**Files:**
- Modify: `backend/src/entry.py`

**Step 1: 更新 entry.py**

```python
import json
from workers import Response, WorkerEntrypoint, Router
from .api.auth import login, register_admin
from .api.agents import register_agent, list_agents, approve_agent, delete_agent
from .api.messages import list_messages, create_message
from .api.mobile import send_message_to_agent, get_messages
from .api.dashboard import get_stats
from .api.agent_api import agent_heartbeat, agent_poll, agent_result, agent_send_message
from .ws.websocket import WebSocketManager
from .auth.middleware import auth_middleware
from .auth.token import set_jwt_secret

class Default(WorkerEntrypoint):
    def __init__(self, env):
        super().__init__(env)
        self.db = self.env.DB
        self.ws_manager = self.env.WS_MANAGER
        set_jwt_secret(self.env.JWT_SECRET)

    async def fetch(self, request):
        # Apply auth middleware
        return await auth_middleware(request, self.handle_request)

    async def handle_request(self, request):
        url = request.url
        path = url.path

        # Route matching
        if path == '/api/auth/login' and request.method == 'POST':
            return await login(request)
        if path == '/api/auth/register' and request.method == 'POST':
            return await register_admin(request)

        # Agent routes
        if path == '/api/agent/register' and request.method == 'POST':
            return await register_agent(request)
        if path == '/api/agent/heartbeat' and request.method == 'POST':
            return await agent_heartbeat(request)
        if path == '/api/agent/poll' and request.method == 'POST':
            return await agent_poll(request)
        if path == '/api/agent/result' and request.method == 'POST':
            return await agent_result(request)
        if path == '/api/agent/message' and request.method == 'POST':
            return await agent_send_message(request)

        # Admin routes
        if path == '/api/agents' and request.method == 'GET':
            return await list_agents(request)
        if path.startswith('/api/agents/') and path.endswith('/approve') and request.method == 'POST':
            agent_id = path.split('/')[3]
            return await approve_agent(request, agent_id)
        if path.startswith('/api/agents/') and request.method == 'DELETE':
            agent_id = path.split('/')[3]
            return await delete_agent(request, agent_id)

        # Message routes
        if path == '/api/messages' and request.method == 'GET':
            return await list_messages(request)
        if path == '/api/messages' and request.method == 'POST':
            return await create_message(request)

        # Mobile routes
        if path == '/api/mobile/message' and request.method == 'POST':
            return await send_message_to_agent(request)
        if path == '/api/mobile/messages' and request.method == 'GET':
            return await get_messages(request)

        # Dashboard
        if path == '/api/dashboard/stats' and request.method == 'GET':
            return await get_stats(request)

        # WebSocket
        if path == '/ws':
            return await self.ws_manager.websocket(request)

        # Serve static assets (admin UI)
        return await self.env.assets.fetch(request)
```

**Step 2: 提交**

```bash
git add backend/src/entry.py
git commit -m "feat: wire up all routes in Workers entry point"
```

---

## 管理后台实现

### Task 10: 初始化管理后台 Next.js 项目

**Files:**
- Modify: `webui/next.config.ts`
- Create: `webui/tailwind.config.ts`

**Step 1: 配置 Next.js 静态导出**

```typescript
import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  output: 'export',
  images: {
    unoptimized: true,
  },
  basePath: process.env.NODE_ENV === 'production' ? '' : '',
};

export default nextConfig;
```

**Step 2: 配置 Tailwind**

```typescript
import type { Config } from "tailwindcss";

const config: Config = {
  content: [
    "./app/**/*.{js,ts,jsx,tsx,mdx}",
    "./components/**/*.{js,ts,jsx,tsx,mdx}",
  ],
  theme: {
    extend: {
      backdropBlur: {
        xs: '2px',
      },
    },
  },
  plugins: [],
};
export default config;
```

**Step 3: 添加全局样式（毛玻璃风格）**

```css
@tailwind base;
@tailwind components;
@tailwind utilities;

:root {
  --bg-primary: #0f0f0f;
  --bg-secondary: #1a1a1a;
  --bg-glass: rgba(255, 255, 255, 0.05);
  --border-glass: rgba(255, 255, 255, 0.1);
  --text-primary: #ffffff;
  --text-secondary: #a0a0a0;
}

body {
  background: var(--bg-primary);
  color: var(--text-primary);
}

.glass {
  background: var(--bg-glass);
  backdrop-filter: blur(12px);
  -webkit-backdrop-filter: blur(12px);
  border: 1px solid var(--border-glass);
}
```

**Step 4: 提交**

```bash
git add webui/next.config.ts webui/tailwind.config.ts webui/app/globals.css
git commit -m "feat: configure Next.js for static export and glassmorphism UI"
```

---

### Task 11: 实现 API 客户端

**Files:**
- Create: `webui/lib/api.ts`

**Step 1: 实现 api.ts**

```typescript
const API_BASE = '/api';

type RequestOptions = {
  method?: string;
  body?: unknown;
  token?: string;
};

async function request<T>(endpoint: string, options: RequestOptions = {}): Promise<T> {
  const { method = 'GET', body, token } = options;

  const headers: Record<string, string> = {
    'Content-Type': 'application/json',
  };

  if (token) {
    headers['Authorization'] = `Bearer ${token}`;
  }

  const response = await fetch(`${API_BASE}${endpoint}`, {
    method,
    headers,
    body: body ? JSON.stringify(body) : undefined,
  });

  if (!response.ok) {
    const error = await response.json().catch(() => ({ error: 'Request failed' }));
    throw new Error(error.error || 'Request failed');
  }

  return response.json();
}

// Auth
export const auth = {
  login: (username: string, password: string) =>
    request<{ token: string; user: User }>('/auth/login', {
      method: 'POST',
      body: { username, password },
    }),
};

// Agents
export const agents = {
  list: (token: string, status?: string) =>
    request<{ agents: Agent[] }>(`/agents${status ? `?status=${status}` : ''}`, { token }),

  approve: (token: string, agentId: string) =>
    request<{ status: string }>(`/agents/${agentId}/approve`, {
      method: 'POST',
      token,
    }),

  delete: (token: string, agentId: string) =>
    request<{ status: string }>(`/agents/${agentId}`, {
      method: 'DELETE',
      token,
    }),
};

// Messages
export const messages = {
  list: (token: string, params?: MessageFilter) => {
    const searchParams = new URLSearchParams();
    if (params?.type) searchParams.set('type', params.type);
    if (params?.status) searchParams.set('status', params.status);
    if (params?.limit) searchParams.set('limit', String(params.limit));
    const query = searchParams.toString();
    return request<{ messages: Message[] }>(`/messages${query ? `?${query}` : ''}`, { token });
  },
};

// Dashboard
export const dashboard = {
  stats: (token: string) =>
    request<DashboardStats>('/dashboard/stats', { token }),
};

// Types
export interface User {
  id: string;
  username: string;
  role: string;
  created_at: number;
}

export interface Agent {
  id: string;
  name: string;
  tags: string[];
  capabilities: string[];
  status: 'pending' | 'active' | 'offline';
  last_heartbeat: number | null;
  created_at: number;
}

export interface Message {
  id: string;
  type: 'agent_task' | 'device_notification' | 'admin_broadcast' | 'task_result';
  sender_type: string;
  sender_id: string;
  target_type: string;
  target_id: string;
  payload: unknown;
  status: 'pending' | 'delivered' | 'consumed';
  created_at: number;
  consumed_at: number | null;
}

export interface MessageFilter {
  type?: string;
  status?: string;
  limit?: number;
}

export interface DashboardStats {
  total_agents: number;
  active_agents: number;
  pending_messages: number;
  recent_messages: number;
}
```

**Step 2: 提交**

```bash
git add webui/lib/api.ts
git commit -m "feat: add API client for backend communication"
```

---

### Task 12: 实现登录页面

**Files:**
- Create: `webui/app/login/page.tsx`

**Step 1: 实现登录页面**

```tsx
'use client';

import { useState } from 'react';
import { useRouter } from 'next/navigation';
import { auth } from '@/lib/api';

export default function LoginPage() {
  const [username, setUsername] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(false);
  const router = useRouter();

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');
    setLoading(true);

    try {
      const { token, user } = await auth.login(username, password);
      localStorage.setItem('token', token);
      localStorage.setItem('user', JSON.stringify(user));
      router.push('/');
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Login failed');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen flex items-center justify-center p-4">
      <div className="glass rounded-2xl p-8 w-full max-w-md">
        <h1 className="text-2xl font-bold mb-6 text-center">消息代理管理后台</h1>

        <form onSubmit={handleSubmit} className="space-y-4">
          <div>
            <label className="block text-sm text-gray-400 mb-1">用户名</label>
            <input
              type="text"
              value={username}
              onChange={(e) => setUsername(e.target.value)}
              className="w-full px-4 py-2 rounded-lg bg-white/5 border border-white/10 focus:border-white/30 focus:outline-none"
              required
            />
          </div>

          <div>
            <label className="block text-sm text-gray-400 mb-1">密码</label>
            <input
              type="password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              className="w-full px-4 py-2 rounded-lg bg-white/5 border border-white/10 focus:border-white/30 focus:outline-none"
              required
            />
          </div>

          {error && (
            <p className="text-red-400 text-sm">{error}</p>
          )}

          <button
            type="submit"
            disabled={loading}
            className="w-full py-2 px-4 rounded-lg bg-white/10 hover:bg-white/20 transition disabled:opacity-50"
          >
            {loading ? '登录中...' : '登录'}
          </button>
        </form>
      </div>
    </div>
  );
}
```

**Step 2: 提交**

```bash
git add webui/app/login/page.tsx
git commit -m "feat: add login page"
```

---

### Task 13: 实现布局和导航

**Files:**
- Modify: `webui/app/layout.tsx`
- Create: `webui/components/Sidebar.tsx`

**Step 1: 实现布局**

```tsx
import type { Metadata } from "next";
import "./globals.css";
import Sidebar from "@/components/Sidebar";

export const metadata: Metadata = {
  title: "消息代理管理后台",
  description: "通用公网消息代理系统管理后台",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="zh">
      <body>
        <div className="flex min-h-screen">
          <Sidebar />
          <main className="flex-1 p-6">
            {children}
          </main>
        </div>
      </body>
    </html>
  );
}
```

**Step 2: 实现侧边栏**

```tsx
'use client';

import Link from 'next/link';
import { usePathname } from 'next/navigation';

const navItems = [
  { href: '/', label: '仪表盘', icon: '📊' },
  { href: '/agents', label: 'Agent 管理', icon: '🤖' },
  { href: '/messages', label: '消息日志', icon: '💬' },
  { href: '/users', label: '用户管理', icon: '👤' },
];

export default function Sidebar() {
  const pathname = usePathname();

  return (
    <aside className="w-64 min-h-screen glass border-r border-white/10 p-4">
      <div className="mb-8">
        <h1 className="text-xl font-bold">消息代理</h1>
        <p className="text-sm text-gray-500">管理后台</p>
      </div>

      <nav className="space-y-1">
        {navItems.map((item) => (
          <Link
            key={item.href}
            href={item.href}
            className={`flex items-center gap-3 px-4 py-2 rounded-lg transition ${
              pathname === item.href
                ? 'bg-white/10 text-white'
                : 'text-gray-400 hover:bg-white/5 hover:text-white'
            }`}
          >
            <span>{item.icon}</span>
            <span>{item.label}</span>
          </Link>
        ))}
      </nav>
    </aside>
  );
}
```

**Step 3: 提交**

```bash
git add webui/app/layout.tsx webui/components/Sidebar.tsx
git commit -m "feat: add layout with glassmorphism sidebar"
```

---

### Task 14: 实现仪表盘页面

**Files:**
- Create: `webui/app/page.tsx`

**Step 1: 实现仪表盘**

```tsx
'use client';

import { useEffect, useState } from 'react';
import { dashboard } from '@/lib/api';

export default function DashboardPage() {
  const [stats, setStats] = useState<{
    total_agents: number;
    active_agents: number;
    pending_messages: number;
    recent_messages: number;
  } | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    const token = localStorage.getItem('token');
    if (!token) {
      window.location.href = '/login';
      return;
    }

    dashboard.stats(token)
      .then(setStats)
      .catch(console.error)
      .finally(() => setLoading(false));
  }, []);

  if (loading) {
    return <div className="animate-pulse">加载中...</div>;
  }

  const statCards = [
    { label: 'Agent 总数', value: stats?.total_agents ?? 0, icon: '🤖' },
    { label: '在线 Agent', value: stats?.active_agents ?? 0, icon: '🟢' },
    { label: '待处理消息', value: stats?.pending_messages ?? 0, icon: '📨' },
    { label: '最近 1 小时消息', value: stats?.recent_messages ?? 0, icon: '📊' },
  ];

  return (
    <div>
      <h1 className="text-2xl font-bold mb-6">仪表盘</h1>

      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
        {statCards.map((card) => (
          <div key={card.label} className="glass rounded-xl p-6">
            <div className="flex items-center justify-between mb-4">
              <span className="text-3xl">{card.icon}</span>
            </div>
            <p className="text-gray-400 text-sm">{card.label}</p>
            <p className="text-3xl font-bold mt-1">{card.value}</p>
          </div>
        ))}
      </div>
    </div>
  );
}
```

**Step 2: 提交**

```bash
git add webui/app/page.tsx
git commit -m "feat: add dashboard page with stats cards"
```

---

### Task 15: 实现 Agent 管理页面

**Files:**
- Create: `webui/app/agents/page.tsx`
- Create: `webui/components/AgentCard.tsx`

**Step 1: 实现 Agent 列表页面**

```tsx
'use client';

import { useEffect, useState } from 'react';
import { agents, type Agent } from '@/lib/api';

export default function AgentsPage() {
  const [agentList, setAgentList] = useState<Agent[]>([]);
  const [loading, setLoading] = useState(true);
  const [filter, setFilter] = useState<string>('');

  useEffect(() => {
    const token = localStorage.getItem('token');
    if (!token) {
      window.location.href = '/login';
      return;
    }

    agents.list(token, filter || undefined)
      .then(({ agents }) => setAgentList(agents))
      .catch(console.error)
      .finally(() => setLoading(false));
  }, [filter]);

  const handleApprove = async (agentId: string) => {
    const token = localStorage.getItem('token')!;
    await agents.approve(token, agentId);
    setAgentList(agentList.map(a =>
      a.id === agentId ? { ...a, status: 'active' as const } : a
    ));
  };

  const handleDelete = async (agentId: string) => {
    if (!confirm('确定删除这个 Agent？')) return;
    const token = localStorage.getItem('token')!;
    await agents.delete(token, agentId);
    setAgentList(agentList.filter(a => a.id !== agentId));
  };

  const statusColors = {
    pending: 'bg-yellow-500/20 text-yellow-400',
    active: 'bg-green-500/20 text-green-400',
    offline: 'bg-gray-500/20 text-gray-400',
  };

  return (
    <div>
      <div className="flex items-center justify-between mb-6">
        <h1 className="text-2xl font-bold">Agent 管理</h1>
        <select
          value={filter}
          onChange={(e) => setFilter(e.target.value)}
          className="px-4 py-2 rounded-lg bg-white/5 border border-white/10"
        >
          <option value="">全部状态</option>
          <option value="pending">待审批</option>
          <option value="active">在线</option>
          <option value="offline">离线</option>
        </select>
      </div>

      {loading ? (
        <div className="animate-pulse">加载中...</div>
      ) : agentList.length === 0 ? (
        <div className="glass rounded-xl p-8 text-center text-gray-400">
          暂无 Agent
        </div>
      ) : (
        <div className="grid gap-4">
          {agentList.map((agent) => (
            <div key={agent.id} className="glass rounded-xl p-4 flex items-center justify-between">
              <div>
                <div className="flex items-center gap-3">
                  <h3 className="font-semibold">{agent.name}</h3>
                  <span className={`px-2 py-0.5 rounded text-xs ${statusColors[agent.status]}`}>
                    {agent.status === 'pending' ? '待审批' : agent.status === 'active' ? '在线' : '离线'}
                  </span>
                </div>
                <p className="text-sm text-gray-400 mt-1">ID: {agent.id}</p>
                <div className="flex gap-2 mt-2">
                  {agent.tags.map(tag => (
                    <span key={tag} className="px-2 py-0.5 rounded bg-white/5 text-xs">
                      {tag}
                    </span>
                  ))}
                </div>
              </div>
              <div className="flex gap-2">
                {agent.status === 'pending' && (
                  <button
                    onClick={() => handleApprove(agent.id)}
                    className="px-4 py-2 rounded-lg bg-green-500/20 text-green-400 hover:bg-green-500/30 transition"
                  >
                    审批
                  </button>
                )}
                <button
                  onClick={() => handleDelete(agent.id)}
                  className="px-4 py-2 rounded-lg bg-red-500/20 text-red-400 hover:bg-red-500/30 transition"
                >
                  删除
                </button>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
```

**Step 2: 提交**

```bash
git add webui/app/agents/page.tsx
git commit -m "feat: add agents management page"
```

---

### Task 16: 实现消息日志页面

**Files:**
- Create: `webui/app/messages/page.tsx`

**Step 1: 实现消息日志页面**

```tsx
'use client';

import { useEffect, useState } from 'react';
import { messages, type Message } from '@/lib/api';

const typeLabels: Record<string, string> = {
  agent_task: 'Agent 任务',
  device_notification: '设备通知',
  admin_broadcast: '广播',
  task_result: '任务结果',
};

const statusLabels: Record<string, string> = {
  pending: '待处理',
  delivered: '已投递',
  consumed: '已消费',
};

export default function MessagesPage() {
  const [messageList, setMessageList] = useState<Message[]>([]);
  const [loading, setLoading] = useState(true);
  const [typeFilter, setTypeFilter] = useState('');
  const [statusFilter, setStatusFilter] = useState('');

  useEffect(() => {
    const token = localStorage.getItem('token');
    if (!token) {
      window.location.href = '/login';
      return;
    }

    messages.list(token, {
      type: typeFilter || undefined,
      status: statusFilter || undefined,
      limit: 100,
    })
      .then(({ messages }) => setMessageList(messages))
      .catch(console.error)
      .finally(() => setLoading(false));
  }, [typeFilter, statusFilter]);

  const formatTime = (timestamp: number) => {
    return new Date(timestamp * 1000).toLocaleString('zh-CN');
  };

  return (
    <div>
      <div className="flex items-center justify-between mb-6">
        <h1 className="text-2xl font-bold">消息日志</h1>
        <div className="flex gap-4">
          <select
            value={typeFilter}
            onChange={(e) => setTypeFilter(e.target.value)}
            className="px-4 py-2 rounded-lg bg-white/5 border border-white/10"
          >
            <option value="">全部类型</option>
            {Object.entries(typeLabels).map(([value, label]) => (
              <option key={value} value={value}>{label}</option>
            ))}
          </select>
          <select
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
            className="px-4 py-2 rounded-lg bg-white/5 border border-white/10"
          >
            <option value="">全部状态</option>
            {Object.entries(statusLabels).map(([value, label]) => (
              <option key={value} value={value}>{label}</option>
            ))}
          </select>
        </div>
      </div>

      {loading ? (
        <div className="animate-pulse">加载中...</div>
      ) : messageList.length === 0 ? (
        <div className="glass rounded-xl p-8 text-center text-gray-400">
          暂无消息
        </div>
      ) : (
        <div className="glass rounded-xl overflow-hidden">
          <table className="w-full">
            <thead>
              <tr className="border-b border-white/10">
                <th className="px-4 py-3 text-left text-sm text-gray-400">时间</th>
                <th className="px-4 py-3 text-left text-sm text-gray-400">类型</th>
                <th className="px-4 py-3 text-left text-sm text-gray-400">发送方</th>
                <th className="px-4 py-3 text-left text-sm text-gray-400">接收方</th>
                <th className="px-4 py-3 text-left text-sm text-gray-400">状态</th>
                <th className="px-4 py-3 text-left text-sm text-gray-400">内容</th>
              </tr>
            </thead>
            <tbody>
              {messageList.map((msg) => (
                <tr key={msg.id} className="border-b border-white/5 hover:bg-white/5">
                  <td className="px-4 py-3 text-sm">{formatTime(msg.created_at)}</td>
                  <td className="px-4 py-3 text-sm">{typeLabels[msg.type] || msg.type}</td>
                  <td className="px-4 py-3 text-sm">{msg.sender_type}: {msg.sender_id.slice(0, 8)}...</td>
                  <td className="px-4 py-3 text-sm">{msg.target_type}: {msg.target_id.slice(0, 8)}...</td>
                  <td className="px-4 py-3 text-sm">{statusLabels[msg.status] || msg.status}</td>
                  <td className="px-4 py-3 text-sm">
                    <code className="text-xs bg-white/5 px-2 py-1 rounded">
                      {JSON.stringify(msg.payload).slice(0, 50)}...
                    </code>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
```

**Step 2: 提交**

```bash
git add webui/app/messages/page.tsx
git commit -m "feat: add messages log page with filters"
```

---

### Task 17: 实现用户管理页面

**Files:**
- Create: `webui/app/users/page.tsx`

**Step 1: 实现用户管理页面**

```tsx
'use client';

import { useEffect, useState } from 'react';
import { auth as authApi, type User } from '@/lib/api';

export default function UsersPage() {
  const [users, setUsers] = useState<User[]>([]);
  const [loading, setLoading] = useState(true);
  const [showAdd, setShowAdd] = useState(false);
  const [newUsername, setNewUsername] = useState('');
  const [newPassword, setNewPassword] = useState('');

  useEffect(() => {
    const token = localStorage.getItem('token');
    if (!token) {
      window.location.href = '/login';
      return;
    }
    // TODO: Add list users API
    setLoading(false);
  }, []);

  const handleAddUser = async () => {
    // TODO: Implement add user API
    console.log('Add user:', newUsername, newPassword);
    setShowAdd(false);
    setNewUsername('');
    setNewPassword('');
  };

  return (
    <div>
      <div className="flex items-center justify-between mb-6">
        <h1 className="text-2xl font-bold">用户管理</h1>
        <button
          onClick={() => setShowAdd(true)}
          className="px-4 py-2 rounded-lg bg-white/10 hover:bg-white/20 transition"
        >
          添加用户
        </button>
      </div>

      {loading ? (
        <div className="animate-pulse">加载中...</div>
      ) : (
        <div className="glass rounded-xl p-6">
          <p className="text-gray-400">用户管理功能开发中...</p>
        </div>
      )}

      {showAdd && (
        <div className="fixed inset-0 bg-black/50 flex items-center justify-center p-4">
          <div className="glass rounded-xl p-6 w-full max-w-md">
            <h2 className="text-xl font-bold mb-4">添加用户</h2>
            <div className="space-y-4">
              <input
                type="text"
                placeholder="用户名"
                value={newUsername}
                onChange={(e) => setNewUsername(e.target.value)}
                className="w-full px-4 py-2 rounded-lg bg-white/5 border border-white/10"
              />
              <input
                type="password"
                placeholder="密码"
                value={newPassword}
                onChange={(e) => setNewPassword(e.target.value)}
                className="w-full px-4 py-2 rounded-lg bg-white/5 border border-white/10"
              />
              <div className="flex gap-2 justify-end">
                <button
                  onClick={() => setShowAdd(false)}
                  className="px-4 py-2 rounded-lg bg-white/10 hover:bg-white/20"
                >
                  取消
                </button>
                <button
                  onClick={handleAddUser}
                  className="px-4 py-2 rounded-lg bg-white/10 hover:bg-white/20"
                >
                  添加
                </button>
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
```

**Step 2: 提交**

```bash
git add webui/app/users/page.tsx
git commit -m "feat: add users management page"
```

---

## Go Agent 实现

### Task 18: 初始化 Go Agent 项目

**Files:**
- Create: `agent/go.mod`
- Create: `agent/cmd/agent/main.go`

**Step 1: 初始化 go.mod**

```go
module github.com/message-proxy/agent

go 1.21

require (
    gopkg.in/yaml.v3 v3.0.1
    github.com/google/uuid v1.5.0
)
```

**Step 2: 实现 main.go**

```go
package main

import (
    "encoding/json"
    "fmt"
    "io"
    "net/http"
    "os"
    "time"
)

type Config struct {
    Server   ServerConfig   `yaml:"server"`
    Agent    AgentConfig   `yaml:"agent"`
    Executor ExecutorConfig `yaml:"executor"`
}

type ServerConfig struct {
    URL              string `yaml:"url"`
    PollTimeout      int    `yaml:"poll_timeout"`
    HeartbeatInterval int   `yaml:"heartbeat_interval"`
}

type AgentConfig struct {
    ID           string   `yaml:"id"`
    Name         string   `yaml:"name"`
    Tags         []string `yaml:"tags"`
    Capabilities []string `yaml:"capabilities"`
    Key          string   `yaml:"key"`
}

type ExecutorConfig struct {
    HTTP   HTTPExecutorConfig   `yaml:"http"`
    Shell  ShellExecutorConfig  `yaml:"shell"`
}

type HTTPExecutorConfig struct {
    Timeout         int `yaml:"timeout"`
    MaxResponseSize int `yaml:"max_response_size"`
}

type ShellExecutorConfig struct {
    Timeout          int      `yaml:"timeout"`
    AllowedCommands  []string `yaml:"allowed_commands"`
    BlockedCommands []string `yaml:"blocked_commands"`
}

type Message struct {
    ID         string          `json:"id"`
    Type       string          `json:"type"`
    SenderType string          `json:"sender_type"`
    SenderID   string          `json:"sender_id"`
    TargetType string          `json:"target_type"`
    TargetID   string          `json:"target_id"`
    Payload    json.RawMessage `json:"payload"`
    Status     string          `json:"status"`
}

func main() {
    // Load config
    configPath := "config.yaml"
    if envPath := os.Getenv("CONFIG_PATH"); envPath != "" {
        configPath = envPath
    }

    data, err := os.ReadFile(configPath)
    if err != nil {
        fmt.Printf("Failed to read config: %v\n", err)
        os.Exit(1)
    }

    var cfg Config
    if err := yaml.Unmarshal(data, &cfg); err != nil {
        fmt.Printf("Failed to parse config: %v\n", err)
        os.Exit(1)
    }

    // Generate or use provided agent ID
    agentID := cfg.Agent.ID
    if agentID == "" {
        agentID = uuid.New().String()
        fmt.Printf("Generated agent ID: %s\n", agentID)
    }

    // Register with server
    if err := register(&cfg, agentID); err != nil {
        fmt.Printf("Failed to register: %v\n", err)
        os.Exit(1)
    }

    // Start heartbeat
    go heartbeatLoop(&cfg, agentID)

    // Start polling
    pollLoop(&cfg, agentID)
}

func register(cfg *Config, agentID string) error {
    body, _ := json.Marshal(map[string]interface{}{
        "name":         cfg.Agent.Name,
        "key":          cfg.Agent.Key,
        "tags":         cfg.Agent.Tags,
        "capabilities": cfg.Agent.Capabilities,
    })

    resp, err := http.Post(cfg.Server.URL+"/api/agent/register", "application/json", bytes.NewReader(body))
    if err != nil {
        return err
    }
    defer resp.Body.Close()

    if resp.StatusCode != http.StatusCreated {
        return fmt.Errorf("registration failed: %d", resp.StatusCode)
    }

    var result struct {
        AgentID string `json:"agent_id"`
        Status  string `json:"status"`
    }
    json.NewDecoder(resp.Body).Decode(&result)
    fmt.Printf("Registered with status: %s\n", result.Status)

    return nil
}

func heartbeatLoop(cfg *Config, agentID string) {
    ticker := time.NewTicker(time.Duration(cfg.Server.HeartbeatInterval) * time.Second)
    for range ticker.C {
        heartbeat(cfg, agentID)
    }
}

func heartbeat(cfg *Config, agentID string) {
    body, _ := json.Marshal(map[string]interface{}{
        "agent_id": agentID,
        "key":      cfg.Agent.Key,
    })

    resp, err := http.Post(cfg.Server.URL+"/api/agent/heartbeat", "application/json", bytes.NewReader(body))
    if err != nil {
        fmt.Printf("Heartbeat failed: %v\n", err)
        return
    }
    defer resp.Body.Close()

    if resp.StatusCode == http.StatusOK {
        var result struct {
            Status   string    `json:"status"`
            Messages []Message `json:"messages"`
        }
        json.NewDecoder(resp.Body).Decode(&result)

        for _, msg := range result.Messages {
            go handleMessage(cfg, msg)
        }
    }
}

func pollLoop(cfg *Config, agentID string) {
    for {
        poll(cfg, agentID)
        time.Sleep(time.Duration(cfg.Server.PollTimeout) * time.Second)
    }
}

func poll(cfg *Config, agentID string) {
    body, _ := json.Marshal(map[string]interface{}{
        "agent_id": agentID,
        "key":      cfg.Agent.Key,
        "timeout":  cfg.Server.PollTimeout,
    })

    resp, err := http.Post(cfg.Server.URL+"/api/agent/poll", "application/json", bytes.NewReader(body))
    if err != nil {
        fmt.Printf("Poll failed: %v\n", err)
        return
    }
    defer resp.Body.Close()

    if resp.StatusCode == http.StatusOK {
        var result struct {
            Messages []Message `json:"messages"`
        }
        json.NewDecoder(resp.Body).Decode(&result)

        for _, msg := range result.Messages {
            go handleMessage(cfg, msg)
        }
    }
}

func handleMessage(cfg *Config, msg Message) {
    fmt.Printf("Received message: %s (type: %s)\n", msg.ID, msg.Type)

    var payload map[string]interface{}
    json.Unmarshal(msg.Payload, &payload)

    switch msg.Type {
    case "agent_task":
        executeTask(cfg, msg, payload)
    case "device_notification":
        // Forward to device
        fmt.Printf("Device notification: %v\n", payload)
    }
}

func executeTask(cfg *Config, msg Message, payload map[string]interface{}) {
    taskType, _ := payload["type"].(string)

    var result map[string]interface{}
    switch taskType {
    case "http":
        result = executeHTTP(cfg, payload)
    case "shell":
        result = executeShell(cfg, payload)
    default:
        result = map[string]interface{}{"error": "unknown task type"}
    }

    // Report result
    reportResult(cfg, msg.ID, result, true)
}

func executeHTTP(cfg *Config, payload map[string]interface{}) map[string]interface{} {
    // TODO: Implement HTTP request executor
    return map[string]interface{}{"status": "not implemented"}
}

func executeShell(cfg *Config, payload map[string]interface{}) map[string]interface{} {
    // TODO: Implement shell command executor
    return map[string]interface{}{"status": "not implemented"}
}

func reportResult(cfg *Config, messageID string, result map[string]interface{}, success bool) {
    body, _ := json.Marshal(map[string]interface{}{
        "agent_id": cfg.Agent.ID,
        "key":      cfg.Agent.Key,
        "message_id": messageID,
        "result":   result,
        "success":  success,
    })

    http.Post(cfg.Server.URL+"/api/agent/result", "application/json", bytes.NewReader(body))
}
```

**Step 3: 提交**

```bash
git add agent/go.mod agent/cmd/agent/main.go
git commit -m "feat: init Go agent with polling and heartbeat"
```

---

## 部署配置

### Task 19: 配置 GitHub Actions CI/CD

**Files:**
- Create: `.github/workflows/deploy.yml`

**Step 1: 创建 GitHub Actions 工作流**

```yaml
name: Deploy

on:
  push:
    branches: [main]
  pull_request:
    branches: [main]

jobs:
  deploy-staging:
    if: github.event_name == 'pull_request'
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4

      - name: Setup Node
        uses: actions/setup-node@v4
        with:
          node-version: '20'
          cache: 'npm'
          cache-dependency-path: webui/package-lock.json

      - name: Build webui
        run: |
          cd webui
          npm ci
          npm run build

      - name: Deploy to Cloudflare Staging
        uses: cloudflare/wrangler-action@v3
        with:
          apiToken: ${{ secrets.CLOUDFLARE_API_TOKEN }}
          accountId: ${{ secrets.CLOUDFLARE_ACCOUNT_ID }}
          command: deploy --env staging

  deploy-production:
    if: github.event_name == 'push' && github.ref == 'refs/heads/main'
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4

      - name: Setup Node
        uses: actions/setup-node@v4
        with:
          node-version: '20'
          cache: 'npm'
          cache-dependency-path: webui/package-lock.json

      - name: Build webui
        run: |
          cd webui
          npm ci
          npm run build

      - name: Deploy to Cloudflare Production
        uses: cloudflare/wrangler-action@v3
        with:
          apiToken: ${{ secrets.CLOUDFLARE_API_TOKEN }}
          accountId: ${{ secrets.CLOUDFLARE_ACCOUNT_ID }}
          command: deploy --env production
```

**Step 2: 提交**

```bash
git add .github/workflows/deploy.yml
git commit -m "ci: add GitHub Actions deployment workflow"
```

---

## 验收

### Task 20: 验证部署

**Step 1: 本地测试**

```bash
# 1. 启动后端
cd backend
wrangler dev

# 2. 启动管理后台
cd webui
npm run dev
```

**Step 2: 验证清单**

- [ ] 管理后台可访问 `/`
- [ ] 管理员可登录
- [ ] 可查看 Agent 列表
- [ ] 可审批待定的 Agent
- [ ] 可查看消息日志
- [ ] Agent 可注册并被审批
- [ ] Agent 轮询可获取消息
- [ ] 消息队列 FIFO 淘汰正常

---

**计划完成。**

两个执行选项：

1. **Subagent-Driven（本会话）** — 我为每个任务派遣新的 subagent，任务间进行代码审查，快速迭代

2. **Parallel Session（分离会话）** — 在新会话中使用 executing-plans，批量执行带检查点

选择哪个方式？
