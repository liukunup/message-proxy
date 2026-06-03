import json
import time
from typing import List, Optional
from ..models.user import User
from ..models.agent import Agent
from ..models.message import Message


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
        rows = await self.db.exec(
            "SELECT * FROM users WHERE username = ?",
            (username,)
        )
        if rows:
            return User.from_dict(rows[0])
        return None

    async def get_user_by_id(self, id: str) -> Optional[User]:
        rows = await self.db.exec(
            "SELECT * FROM users WHERE id = ?",
            (id,)
        )
        if rows:
            return User.from_dict(rows[0])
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
        rows = await self.db.exec("SELECT * FROM agents WHERE id = ?", (id,))
        if rows:
            return Agent.from_dict(rows[0])
        return None

    async def get_agent_by_key_hash(self, key_hash: str) -> Optional[Agent]:
        rows = await self.db.exec("SELECT * FROM agents WHERE key_hash = ?", (key_hash,))
        if rows:
            return Agent.from_dict(rows[0])
        return None

    async def update_agent_status(self, id: str, status: str, heartbeat: Optional[int] = None) -> None:
        if heartbeat is not None:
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

    async def get_message_by_id(self, id: str) -> Optional[Message]:
        rows = await self.db.exec("SELECT * FROM messages WHERE id = ?", (id,))
        if rows:
            return Message.from_dict(rows[0])
        return None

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
            rows = await self.db.exec("SELECT COUNT(*) as cnt FROM messages WHERE status = ?", (status,))
        else:
            rows = await self.db.exec("SELECT COUNT(*) as cnt FROM messages")
        return rows[0]['cnt'] if rows else 0

    async def cleanup_old_messages(self, days: int = 14) -> int:
        cutoff = int(time.time()) - (days * 86400)
        await self.db.exec(
            "DELETE FROM messages WHERE status = 'consumed' AND consumed_at < ?",
            (cutoff,)
        )
        return 0  # D1 doesn't return affected rows directly

    async def enforce_queue_limit(self, max_size: int = 10000) -> int:
        count = await self.count_messages()
        if count <= max_size:
            return 0

        deleted = 0
        while count > max_size:
            await self.db.exec(
                "DELETE FROM messages WHERE status = 'consumed' ORDER BY consumed_at ASC LIMIT 100"
            )
            count -= 100
            deleted += 100
            if count <= 0:
                break

            # If no consumed messages left, delete oldest pending
            rows = await self.db.exec("SELECT COUNT(*) as cnt FROM messages WHERE status = 'consumed'")
            if rows and rows[0]['cnt'] == 0:
                await self.db.exec(
                    "DELETE FROM messages WHERE status = 'pending' ORDER BY created_at ASC LIMIT 100"
                )
                count -= 100
                deleted += 100

        return deleted

    async def get_dashboard_stats(self) -> dict:
        total_rows = await self.db.exec("SELECT COUNT(*) as cnt FROM agents")
        active_rows = await self.db.exec("SELECT COUNT(*) as cnt FROM agents WHERE status = 'active'")
        pending_rows = await self.db.exec("SELECT COUNT(*) as cnt FROM messages WHERE status = 'pending'")
        recent_rows = await self.db.exec(
            "SELECT COUNT(*) as cnt FROM messages WHERE created_at > ?",
            (int(time.time()) - 3600,)
        )

        return {
            'total_agents': total_rows[0]['cnt'] if total_rows else 0,
            'active_agents': active_rows[0]['cnt'] if active_rows else 0,
            'pending_messages': pending_rows[0]['cnt'] if pending_rows else 0,
            'recent_messages': recent_rows[0]['cnt'] if recent_rows else 0
        }
