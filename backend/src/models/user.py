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
