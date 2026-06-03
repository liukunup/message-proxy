'use client';

import { useEffect, useState } from 'react';
import { messages, type Message } from '@/lib/api';

const typeLabels: Record<string, string> = {
  agent_task: 'Agent 任务',
  device_notification: '设备通知',
  admin_broadcast: '广播',
  task_result: '任务结果',
};

const statusLabels: Record<string, string> = {
  pending: '待处理',
  delivered: '已投递',
  consumed: '已消费',
};

export default function MessagesPage() {
  const [messageList, setMessageList] = useState<Message[]>([]);
  const [loading, setLoading] = useState(true);
  const [typeFilter, setTypeFilter] = useState('');
  const [statusFilter, setStatusFilter] = useState('');

  useEffect(() => {
    const token = localStorage.getItem('token');
    if (!token) {
      window.location.href = '/login';
      return;
    }

    messages.list(token, {
      type: typeFilter || undefined,
      status: statusFilter || undefined,
      limit: 100,
    })
      .then(({ messages }) => setMessageList(messages))
      .catch(console.error)
      .finally(() => setLoading(false));
  }, [typeFilter, statusFilter]);

  const formatTime = (timestamp: number) => {
    return new Date(timestamp * 1000).toLocaleString('zh-CN');
  };

  return (
    <div>
      <div className="flex items-center justify-between mb-6">
        <h1 className="text-2xl font-bold">消息日志</h1>
        <div className="flex gap-4">
          <select
            value={typeFilter}
            onChange={(e) => setTypeFilter(e.target.value)}
            className="px-4 py-2 rounded-lg bg-white/5 border border-white/10"
          >
            <option value="">全部类型</option>
            {Object.entries(typeLabels).map(([value, label]) => (
              <option key={value} value={value}>{label}</option>
            ))}
          </select>
          <select
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
            className="px-4 py-2 rounded-lg bg-white/5 border border-white/10"
          >
            <option value="">全部状态</option>
            {Object.entries(statusLabels).map(([value, label]) => (
              <option key={value} value={value}>{label}</option>
            ))}
          </select>
        </div>
      </div>

      {loading ? (
        <div className="animate-pulse">加载中...</div>
      ) : messageList.length === 0 ? (
        <div className="glass rounded-xl p-8 text-center text-gray-400">
          暂无消息
        </div>
      ) : (
        <div className="glass rounded-xl overflow-hidden">
          <table className="w-full">
            <thead>
              <tr className="border-b border-white/10">
                <th className="px-4 py-3 text-left text-sm text-gray-400">时间</th>
                <th className="px-4 py-3 text-left text-sm text-gray-400">类型</th>
                <th className="px-4 py-3 text-left text-sm text-gray-400">发送方</th>
                <th className="px-4 py-3 text-left text-sm text-gray-400">接收方</th>
                <th className="px-4 py-3 text-left text-sm text-gray-400">状态</th>
                <th className="px-4 py-3 text-left text-sm text-gray-400">内容</th>
              </tr>
            </thead>
            <tbody>
              {messageList.map((msg) => (
                <tr key={msg.id} className="border-b border-white/5 hover:bg-white/5">
                  <td className="px-4 py-3 text-sm">{formatTime(msg.created_at)}</td>
                  <td className="px-4 py-3 text-sm">{typeLabels[msg.type] || msg.type}</td>
                  <td className="px-4 py-3 text-sm">{msg.sender_type}: {msg.sender_id.slice(0, 8)}...</td>
                  <td className="px-4 py-3 text-sm">{msg.target_type}: {msg.target_id.slice(0, 8)}...</td>
                  <td className="px-4 py-3 text-sm">{statusLabels[msg.status] || msg.status}</td>
                  <td className="px-4 py-3 text-sm">
                    <code className="text-xs bg-white/5 px-2 py-1 rounded">
                      {JSON.stringify(msg.payload).slice(0, 50)}...
                    </code>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
