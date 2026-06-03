from workers import Response


async def get_stats(request):
    """GET /api/dashboard/stats - Get dashboard statistics"""
    stats = await request.app.db.get_dashboard_stats()
    return Response.json(stats)
