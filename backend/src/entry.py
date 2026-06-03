from urllib.parse import urlparse
from workers import Response, WorkerEntrypoint
from .api import (
    login, register_admin,
    register_agent, list_agents, approve_agent, delete_agent,
    list_messages, create_message,
    send_message_to_agent, get_messages,
    get_stats,
)
from .api.agent_api import agent_heartbeat, agent_poll, agent_result, agent_send_message
from .ws import WebSocketManager
from .auth import set_jwt_secret, auth_middleware
from .db import Repository


class Default(WorkerEntrypoint):
    def __init__(self, env):
        super().__init__(env)
        self.db = Repository(self.env.DB)
        self.ws_manager: WebSocketManager = self.env.WS_MANAGER
        set_jwt_secret(self.env.JWT_SECRET)
        self._db = self.db
        self._ws_manager = self.ws_manager

    async def fetch(self, request):
        # Attach self so handlers can access db and ws_manager via request.app
        request.app = self

        return await auth_middleware(request, self.handle_request)

    async def handle_request(self, request):
        url = urlparse(request.url)
        path = url.path

        # === Auth routes ===
        if path == '/api/auth/login' and request.method == 'POST':
            return await login(request)
        if path == '/api/auth/register' and request.method == 'POST':
            return await register_admin(request)

        # === Agent routes ===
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

        # === Admin routes ===
        if path == '/api/agents' and request.method == 'GET':
            return await list_agents(request)
        if path == '/api/agents' and request.method == 'POST':
            return await register_agent(request)
        if path.startswith('/api/agents/') and path.endswith('/approve') and request.method == 'POST':
            agent_id = path.split('/')[3]
            return await approve_agent(request, agent_id)
        if path.startswith('/api/agents/') and request.method == 'DELETE':
            agent_id = path.split('/')[3]
            return await delete_agent(request, agent_id)

        # === Message routes ===
        if path == '/api/messages' and request.method == 'GET':
            return await list_messages(request)
        if path == '/api/messages' and request.method == 'POST':
            return await create_message(request)

        # === Mobile routes ===
        if path == '/api/mobile/message' and request.method == 'POST':
            return await send_message_to_agent(request)
        if path == '/api/mobile/messages' and request.method == 'GET':
            return await get_messages(request)

        # === Dashboard ===
        if path == '/api/dashboard/stats' and request.method == 'GET':
            return await get_stats(request)

        # === WebSocket ===
        if path == '/ws':
            return await self.ws_manager.websocket(request)

        # === Serve static assets (admin UI) ===
        return await self.env.assets.fetch(request)
