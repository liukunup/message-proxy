from workers import Response
from ..models import Message


async def send_message_to_agent(request):
    """POST /api/mobile/message - Send a message to an agent from mobile"""
    data = await request.json()
    agent_id = data.get('agent_id')
    payload = data.get('payload')

    if not agent_id or not payload:
        return Response.json({'error': 'Missing agent_id or payload'}, status=400)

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
    try:
        await request.app.ws_manager.push_to_agent(agent_id, msg.to_dict())
    except Exception:
        pass  # WS push is best-effort

    return Response.json({'message': msg.to_dict()}, status=201)


async def get_messages(request):
    """GET /api/mobile/messages - Get pending messages for mobile"""
    messages = await request.app.db.list_messages(
        target_type='device',
        target_id=request.user_id,
        status='pending'
    )

    return Response.json({'messages': [m.to_dict() for m in messages]})
