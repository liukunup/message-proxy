from workers import Response
from ..models import Message


async def list_messages(request):
    """GET /api/messages - List messages with optional filters"""
    msg_type = request.query.get('type')
    status = request.query.get('status')
    sender_id = request.query.get('sender_id')
    target_id = request.query.get('target_id')
    limit = int(request.query.get('limit', 100))
    offset = int(request.query.get('offset', 0))

    messages = await request.app.db.list_messages(
        msg_type=msg_type,
        status=status,
        sender_id=sender_id,
        target_id=target_id,
        limit=limit,
        offset=offset
    )

    return Response.json({
        'messages': [m.to_dict() for m in messages]
    })


async def create_message(request):
    """POST /api/messages - Create a new message"""
    data = await request.json()

    msg = Message.new(
        msg_type=data['type'],
        sender_type=data['sender_type'],
        sender_id=data['sender_id'],
        target_type=data['target_type'],
        target_id=data['target_id'],
        payload=data['payload']
    )

    await request.app.db.create_message(msg)

    # Enforce queue limit (FIFO eviction)
    await request.app.db.enforce_queue_limit()

    return Response.json({'message': msg.to_dict()}, status=201)
