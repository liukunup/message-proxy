'use client';

import Link from 'next/link';
import { usePathname } from 'next/navigation';

const navItems = [
  { href: '/', label: '仪表盘', icon: '📊' },
  { href: '/agents', label: 'Agent 管理', icon: '🤖' },
  { href: '/messages', label: '消息日志', icon: '💬' },
  { href: '/users', label: '用户管理', icon: '👤' },
];

export default function Sidebar() {
  const pathname = usePathname();

  return (
    <aside className="w-64 min-h-screen glass border-r border-white/10 p-4">
      <div className="mb-8">
        <h1 className="text-xl font-bold">消息代理</h1>
        <p className="text-sm text-gray-500">管理后台</p>
      </div>

      <nav className="space-y-1">
        {navItems.map((item) => (
          <Link
            key={item.href}
            href={item.href}
            className={`flex items-center gap-3 px-4 py-2 rounded-lg transition ${
              pathname === item.href
                ? 'bg-white/10 text-white'
                : 'text-gray-400 hover:bg-white/5 hover:text-white'
            }`}
          >
            <span>{item.icon}</span>
            <span>{item.label}</span>
          </Link>
        ))}
      </nav>
    </aside>
  );
}
