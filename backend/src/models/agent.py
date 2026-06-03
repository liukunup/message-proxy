from dataclasses import dataclass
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
