from typing import Callable
from workers import Request, Response

# Public paths that don't require authentication
PUBLIC_PATHS = [
    '/api/auth/login',
    '/api/agent/register',
    '/api/mobile/login',
]


async def auth_middleware(request: Request, get_response: Callable) -> Response:
    """Auth middleware - allows public paths, validates Bearer token for others."""
    path = request.url.path

    if any(path.startswith(p) for p in PUBLIC_PATHS):
        return await get_response()

    auth_header = request.headers.get('Authorization', '')
    if not auth_header.startswith('Bearer '):
        return Response.json({'error': 'Unauthorized'}, status=401)

    token = auth_header[7:]

    # Import here to avoid circular dependency
    from .token import verify_token

    payload = verify_token(token)
    if not payload:
        return Response.json({'error': 'Invalid or expired token'}, status=401)

    request.user_id = payload['sub']
    request.user_role = payload['role']

    return await get_response()


def require_role(role: str):
    """Decorator to require a specific role for a handler."""

    def decorator(handler):
        async def wrapper(request, *args, **kwargs):
            if getattr(request, 'user_role', None) != role:
                return Response.json({'error': 'Forbidden'}, status=403)
            return await handler(request, *args, **kwargs)

        return wrapper

    return decorator
