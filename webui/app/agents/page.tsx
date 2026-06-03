'use client';

import { useEffect, useState } from 'react';
import { agents, type Agent } from '@/lib/api';

export default function AgentsPage() {
  const [agentList, setAgentList] = useState<Agent[]>([]);
  const [loading, setLoading] = useState(true);
  const [filter, setFilter] = useState<string>('');

  useEffect(() => {
    const token = localStorage.getItem('token');
    if (!token) {
      window.location.href = '/login';
      return;
    }

    agents.list(token, filter || undefined)
      .then(({ agents }) => setAgentList(agents))
      .catch(console.error)
      .finally(() => setLoading(false));
  }, [filter]);

  const handleApprove = async (agentId: string) => {
    const token = localStorage.getItem('token')!;
    await agents.approve(token, agentId);
    setAgentList(agentList.map(a =>
      a.id === agentId ? { ...a, status: 'active' as const } : a
    ));
  };

  const handleDelete = async (agentId: string) => {
    if (!confirm('确定删除这个 Agent？')) return;
    const token = localStorage.getItem('token')!;
    await agents.delete(token, agentId);
    setAgentList(agentList.filter(a => a.id !== agentId));
  };

  const statusColors = {
    pending: 'bg-yellow-500/20 text-yellow-400',
    active: 'bg-green-500/20 text-green-400',
    offline: 'bg-gray-500/20 text-gray-400',
  };

  const statusLabels = {
    pending: '待审批',
    active: '在线',
    offline: '离线',
  };

  return (
    <div>
      <div className="flex items-center justify-between mb-6">
        <h1 className="text-2xl font-bold">Agent 管理</h1>
        <select
          value={filter}
          onChange={(e) => setFilter(e.target.value)}
          className="px-4 py-2 rounded-lg bg-white/5 border border-white/10"
        >
          <option value="">全部状态</option>
          <option value="pending">待审批</option>
          <option value="active">在线</option>
          <option value="offline">离线</option>
        </select>
      </div>

      {loading ? (
        <div className="animate-pulse">加载中...</div>
      ) : agentList.length === 0 ? (
        <div className="glass rounded-xl p-8 text-center text-gray-400">
          暂无 Agent
        </div>
      ) : (
        <div className="grid gap-4">
          {agentList.map((agent) => (
            <div key={agent.id} className="glass rounded-xl p-4 flex items-center justify-between">
              <div>
                <div className="flex items-center gap-3">
                  <h3 className="font-semibold">{agent.name}</h3>
                  <span className={`px-2 py-0.5 rounded text-xs ${statusColors[agent.status]}`}>
                    {statusLabels[agent.status]}
                  </span>
                </div>
                <p className="text-sm text-gray-400 mt-1">ID: {agent.id.slice(0, 8)}...</p>
                <div className="flex gap-2 mt-2">
                  {agent.tags.map(tag => (
                    <span key={tag} className="px-2 py-0.5 rounded bg-white/5 text-xs">
                      {tag}
                    </span>
                  ))}
                </div>
              </div>
              <div className="flex gap-2">
                {agent.status === 'pending' && (
                  <button
                    onClick={() => handleApprove(agent.id)}
                    className="px-4 py-2 rounded-lg bg-green-500/20 text-green-400 hover:bg-green-500/30 transition"
                  >
                    审批
                  </button>
                )}
                <button
                  onClick={() => handleDelete(agent.id)}
                  className="px-4 py-2 rounded-lg bg-red-500/20 text-red-400 hover:bg-red-500/30 transition"
                >
                  删除
                </button>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
