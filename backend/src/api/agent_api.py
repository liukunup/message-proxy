import time
from workers import Response
from ..auth.token import verify_key
from ..models import Message


async def agent_heartbeat(request):
    """POST /api/agent/heartbeat - Agent sends heartbeat and receives pending messages"""
    data = await request.json()
    agent_id = data.get('agent_id')
    key = data.get('key')

    if not agent_id or not key:
        return Response.json({'error': 'Missing agent_id or key'}, status=400)

    agent = await request.app.db.get_agent_by_id(agent_id)
    if not agent:
        return Response.json({'error': 'Agent not found'}, status=404)

    if not verify_key(key, agent.key_hash):
        return Response.json({'error': 'Unauthorized'}, status=401)

    # Update heartbeat
    now = int(time.time())
    await request.app.db.update_agent_status(agent_id, 'active', now)

    # Get pending messages
    messages = await request.app.db.get_pending_messages_for_target(agent_id)

    return Response.json({
        'status': 'active',
        'messages': [m.to_dict() for m in messages]
    })


async def agent_poll(request):
    """POST /api/agent/poll - Long-poll for messages (30s timeout)"""
    data = await request.json()
    agent_id = data.get('agent_id')
    key = data.get('key')
    timeout = int(data.get('timeout', 30))

    if not agent_id or not key:
        return Response.json({'error': 'Missing agent_id or key'}, status=400)

    agent = await request.app.db.get_agent_by_id(agent_id)
    if not agent:
        return Response.json({'error': 'Agent not found'}, status=404)

    if not verify_key(key, agent.key_hash):
        return Response.json({'error': 'Unauthorized'}, status=401)

    # Update heartbeat
    now = int(time.time())
    await request.app.db.update_agent_status(agent_id, 'active', now)

    # Poll for messages
    messages = await request.app.db.get_pending_messages_for_target(agent_id)

    # If no messages, wait a bit and check again (simple polling fallback)
    if not messages:
        import asyncio
        await asyncio.sleep(min(timeout, 5))  # Max 5s to avoid CF timeout
        messages = await request.app.db.get_pending_messages_for_target(agent_id)

    return Response.json({
        'messages': [m.to_dict() for m in messages]
    })


async def agent_result(request):
    """POST /api/agent/result - Report task execution result"""
    data = await request.json()
    agent_id = data.get('agent_id')
    key = data.get('key')
    message_id = data.get('message_id')
    result = data.get('result')
    success = data.get('success', True)
    push_to_device = data.get('push_to_device', False)
    device_id = data.get('device_id')

    if not agent_id or not key or not message_id:
        return Response.json({'error': 'Missing required fields'}, status=400)

    agent = await request.app.db.get_agent_by_id(agent_id)
    if not agent or not verify_key(key, agent.key_hash):
        return Response.json({'error': 'Unauthorized'}, status=401)

    # Update message status to consumed
    await request.app.db.update_message_status(message_id, 'consumed')

    # If there's a result to push to device, create a new message
    if result and push_to_device and device_id:
        result_msg = Message.new(
            msg_type='task_result',
            sender_type='agent',
            sender_id=agent_id,
            target_type='device',
            target_id=device_id,
            payload={'result': result, 'success': success, 'original_message_id': message_id}
        )
        await request.app.db.create_message(result_msg)

        # Push via WebSocket if connected
        try:
            await request.app.ws_manager.push_to_device(device_id, result_msg.to_dict())
        except Exception:
            pass  # WS push is best-effort

    return Response.json({'status': 'ok'})


async def agent_send_message(request):
    """POST /api/agent/message - Agent sends a message to a device"""
    data = await request.json()
    agent_id = data.get('agent_id')
    key = data.get('key')
    device_id = data.get('device_id')
    payload = data.get('payload')

    if not agent_id or not key or not device_id or not payload:
        return Response.json({'error': 'Missing required fields'}, status=400)

    agent = await request.app.db.get_agent_by_id(agent_id)
    if not agent or not verify_key(key, agent.key_hash):
        return Response.json({'error': 'Unauthorized'}, status=401)

    msg = Message.new(
        msg_type='device_notification',
        sender_type='agent',
        sender_id=agent_id,
        target_type='device',
        target_id=device_id,
        payload=payload
    )

    await request.app.db.create_message(msg)

    # Push via WebSocket
    try:
        await request.app.ws_manager.push_to_device(device_id, msg.to_dict())
    except Exception:
        pass  # WS push is best-effort

    return Response.json({'message': msg.to_dict()}, status=201)
