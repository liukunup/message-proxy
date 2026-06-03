import jwt
import time
import hashlib
import hmac
import secrets
from typing import Optional

JWT_SECRET: Optional[str] = None
TOKEN_EXPIRY = 86400  # 24 hours


def set_jwt_secret(secret: str) -> None:
    global JWT_SECRET
    JWT_SECRET = secret


def get_jwt_secret() -> str:
    if JWT_SECRET is None:
        raise RuntimeError("JWT_SECRET not set")
    return JWT_SECRET


def create_token(user_id: str, role: str) -> str:
    payload = {
        'sub': user_id,
        'role': role,
        'iat': int(time.time()),
        'exp': int(time.time()) + TOKEN_EXPIRY,
    }
    return jwt.encode(payload, get_jwt_secret(), algorithm='HS256')


def verify_token(token: str) -> Optional[dict]:
    try:
        payload = jwt.decode(token, get_jwt_secret(), algorithms=['HS256'])
        return payload
    except (jwt.ExpiredSignatureError, jwt.InvalidTokenError):
        return None


def hash_key(key: str) -> str:
    return hashlib.sha256(key.encode()).hexdigest()


def verify_key(key: str, key_hash: str) -> bool:
    return hmac.compare_digest(hash_key(key), key_hash)


def generate_key() -> str:
    return secrets.token_urlsafe(32)


def create_agent_key_hash(key: str) -> str:
    return hash_key(key)
