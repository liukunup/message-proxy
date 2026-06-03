from workers import Response
from ..auth.token import create_agent_key_hash


async def register_agent(request):
    """POST /api/agent/register - Register a new agent"""
    data = await request.json()
    name = data.get('name')
    key = data.get('key')
    tags = data.get('tags', [])
    capabilities = data.get('capabilities', [])

    if not name or not key:
        return Response.json({'error': 'Missing name or key'}, status=400)

    # Hash the provided key
    key_hash = create_agent_key_hash(key)

    from ..models import Agent
    agent = Agent.new(name, key_hash, tags, capabilities)
    await request.app.db.create_agent(agent)

    return Response.json({
        'agent_id': agent.id,
        'status': agent.status
    }, status=201)


async def list_agents(request):
    """GET /api/agents - List all agents"""
    status = request.query.get('status')
    agents = await request.app.db.list_agents(status)
    return Response.json({'agents': [a.to_dict() for a in agents]})


async def approve_agent(request, agent_id):
    """POST /api/agents/{id}/approve - Approve a pending agent"""
    agent = await request.app.db.get_agent_by_id(agent_id)
    if not agent:
        return Response.json({'error': 'Agent not found'}, status=404)

    await request.app.db.update_agent_status(agent_id, 'active')
    return Response.json({'status': 'active'})


async def delete_agent(request, agent_id):
    """DELETE /api/agents/{id} - Delete an agent"""
    await request.app.db.delete_agent(agent_id)
    return Response.json({'status': 'deleted'})
