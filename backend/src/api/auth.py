import bcrypt
from workers import Response
from ..auth.token import create_token
from ..models import User


async def login(request):
    """POST /api/auth/login - Login with username/password"""
    data = await request.json()
    username = data.get('username')
    password = data.get('password')

    if not username or not password:
        return Response.json({'error': 'Missing credentials'}, status=400)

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
    """POST /api/auth/register - Register a new admin user"""
    data = await request.json()
    username = data.get('username')
    password = data.get('password')

    if not username or not password:
        return Response.json({'error': 'Missing fields'}, status=400)

    # Hash password with bcrypt cost factor 12
    password_hash = bcrypt.hashpw(password.encode(), bcrypt.gensalt(12)).decode()

    user = User.new(username, password_hash, 'admin')
    await request.app.db.create_user(user)

    return Response.json({'user': user.to_dict()}, status=201)
