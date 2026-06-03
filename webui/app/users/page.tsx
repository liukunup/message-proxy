'use client';

import { useEffect, useState } from 'react';
import type { User } from '@/lib/api';

export default function UsersPage() {
  const [users, setUsers] = useState<User[]>([]);
  const [loading, setLoading] = useState(true);
  const [showAdd, setShowAdd] = useState(false);
  const [newUsername, setNewUsername] = useState('');
  const [newPassword, setNewPassword] = useState('');

  useEffect(() => {
    const token = localStorage.getItem('token');
    if (!token) {
      window.location.href = '/login';
      return;
    }
    // TODO: Add list users API endpoint
    setLoading(false);
  }, []);

  const handleAddUser = async () => {
    if (!newUsername || !newPassword) return;
    // TODO: Implement add user API call
    console.log('Add user:', newUsername, newPassword);
    setShowAdd(false);
    setNewUsername('');
    setNewPassword('');
  };

  return (
    <div>
      <div className="flex items-center justify-between mb-6">
        <h1 className="text-2xl font-bold">用户管理</h1>
        <button
          onClick={() => setShowAdd(true)}
          className="px-4 py-2 rounded-lg bg-white/10 hover:bg-white/20 transition"
        >
          添加用户
        </button>
      </div>

      {loading ? (
        <div className="animate-pulse">加载中...</div>
      ) : users.length === 0 ? (
        <div className="glass rounded-xl p-8 text-center text-gray-400">
          暂无用户
        </div>
      ) : (
        <div className="glass rounded-xl overflow-hidden">
          <table className="w-full">
            <thead>
              <tr className="border-b border-white/10">
                <th className="px-4 py-3 text-left text-sm text-gray-400">用户名</th>
                <th className="px-4 py-3 text-left text-sm text-gray-400">角色</th>
                <th className="px-4 py-3 text-left text-sm text-gray-400">创建时间</th>
                <th className="px-4 py-3 text-left text-sm text-gray-400">操作</th>
              </tr>
            </thead>
            <tbody>
              {users.map((user) => (
                <tr key={user.id} className="border-b border-white/5 hover:bg-white/5">
                  <td className="px-4 py-3 text-sm">{user.username}</td>
                  <td className="px-4 py-3 text-sm">{user.role === 'admin' ? '管理员' : '移动端'}</td>
                  <td className="px-4 py-3 text-sm">
                    {new Date(user.created_at * 1000).toLocaleString('zh-CN')}
                  </td>
                  <td className="px-4 py-3 text-sm">
                    <button className="text-red-400 hover:text-red-300">删除</button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {showAdd && (
        <div className="fixed inset-0 bg-black/50 flex items-center justify-center p-4">
          <div className="glass rounded-xl p-6 w-full max-w-md">
            <h2 className="text-xl font-bold mb-4">添加用户</h2>
            <div className="space-y-4">
              <input
                type="text"
                placeholder="用户名"
                value={newUsername}
                onChange={(e) => setNewUsername(e.target.value)}
                className="w-full px-4 py-2 rounded-lg bg-white/5 border border-white/10"
              />
              <input
                type="password"
                placeholder="密码"
                value={newPassword}
                onChange={(e) => setNewPassword(e.target.value)}
                className="w-full px-4 py-2 rounded-lg bg-white/5 border border-white/10"
              />
              <div className="flex gap-2 justify-end">
                <button
                  onClick={() => setShowAdd(false)}
                  className="px-4 py-2 rounded-lg bg-white/10 hover:bg-white/20"
                >
                  取消
                </button>
                <button
                  onClick={handleAddUser}
                  className="px-4 py-2 rounded-lg bg-white/10 hover:bg-white/20"
                >
                  添加
                </button>
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
