from dataclasses import dataclass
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

    def to_json(self) -> dict:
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
