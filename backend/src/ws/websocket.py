import json
from workers import DurableObject


class WebSocketManager(DurableObject):
    """Durable Object managing WebSocket connections for real-time device push."""

    def __init__(self, state):
        self.state = state
        self.connections = self.state.get('connections') or {}

    async def websocket(self, request):
        """Handle WebSocket upgrade and connection lifecycle."""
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
                        if message_id and request.app and request.app.db:
                            await request.app.db.update_message_status(message_id, 'consumed')
                except (json.JSONDecodeError, AttributeError):
                    pass
        finally:
            # Cleanup on disconnect
            if device_id in self.connections:
                del self.connections[device_id]
            self.state.put('connections', self.connections)

    async def push_to_device(self, device_id: str, message: dict) -> bool:
        """Push a message to a specific device's WebSocket connection."""
        if device_id in self.connections:
            ws = self.connections[device_id]
            await ws.send(json.dumps({
                'type': 'push',
                'data': message
            }, ensure_ascii=False))
            return True
        return False

    async def push_to_agent(self, agent_id: str, message: dict) -> bool:
        """Push a message to a specific agent. Agents use device_id = agent_id for WS connections."""
        return await self.push_to_device(agent_id, message)

    async def broadcast_to_all(self, message: dict) -> None:
        """Broadcast a message to all connected devices."""
        payload = json.dumps({
            'type': 'broadcast',
            'data': message
        }, ensure_ascii=False)
        for ws in self.connections.values():
            await ws.send(payload)
