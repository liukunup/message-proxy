'use client';

import { useEffect, useState } from 'react';
import { dashboard } from '@/lib/api';

export default function DashboardPage() {
  const [stats, setStats] = useState<{
    total_agents: number;
    active_agents: number;
    pending_messages: number;
    recent_messages: number;
  } | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    const token = localStorage.getItem('token');
    if (!token) {
      window.location.href = '/login';
      return;
    }

    dashboard.stats(token)
      .then(setStats)
      .catch(console.error)
      .finally(() => setLoading(false));
  }, []);

  if (loading) {
    return <div className="animate-pulse">加载中...</div>;
  }

  const statCards = [
    { label: 'Agent 总数', value: stats?.total_agents ?? 0, icon: '🤖' },
    { label: '在线 Agent', value: stats?.active_agents ?? 0, icon: '🟢' },
    { label: '待处理消息', value: stats?.pending_messages ?? 0, icon: '📨' },
    { label: '最近 1 小时消息', value: stats?.recent_messages ?? 0, icon: '📊' },
  ];

  return (
    <div>
      <h1 className="text-2xl font-bold mb-6">仪表盘</h1>

      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
        {statCards.map((card) => (
          <div key={card.label} className="glass rounded-xl p-6">
            <div className="flex items-center justify-between mb-4">
              <span className="text-3xl">{card.icon}</span>
            </div>
            <p className="text-gray-400 text-sm">{card.label}</p>
            <p className="text-3xl font-bold mt-1">{card.value}</p>
          </div>
        ))}
      </div>
    </div>
  );
}
