const API_BASE = '/api';

type RequestOptions = {
  method?: string;
  body?: unknown;
  token?: string;
};

async function request<T>(endpoint: string, options: RequestOptions = {}): Promise<T> {
  const { method = 'GET', body, token } = options;

  const headers: Record<string, string> = {
    'Content-Type': 'application/json',
  };

  if (token) {
    headers['Authorization'] = `Bearer ${token}`;
  }

  const response = await fetch(`${API_BASE}${endpoint}`, {
    method,
    headers,
    body: body ? JSON.stringify(body) : undefined,
  });

  if (!response.ok) {
    const error = await response.json().catch(() => ({ error: 'Request failed' }));
    throw new Error(error.error || 'Request failed');
  }

  return response.json();
}

export const auth = {
  login: (username: string, password: string) =>
    request<{ token: string; user: User }>('/auth/login', {
      method: 'POST',
      body: { username, password },
    }),
};

export const agents = {
  list: (token: string, status?: string) =>
    request<{ agents: Agent[] }>(`/agents${status ? `?status=${status}` : ''}`, { token }),

  approve: (token: string, agentId: string) =>
    request<{ status: string }>(`/agents/${agentId}/approve`, {
      method: 'POST',
      token,
    }),

  delete: (token: string, agentId: string) =>
    request<{ status: string }>(`/agents/${agentId}`, {
      method: 'DELETE',
      token,
  }),
};

export const messages = {
  list: (token: string, params?: MessageFilter) => {
    const searchParams = new URLSearchParams();
    if (params?.type) searchParams.set('type', params.type);
    if (params?.status) searchParams.set('status', params.status);
    if (params?.limit) searchParams.set('limit', String(params.limit));
    const query = searchParams.toString();
    return request<{ messages: Message[] }>(`/messages${query ? `?${query}` : ''}`, { token });
  },
};

export const dashboard = {
  stats: (token: string) =>
    request<DashboardStats>('/dashboard/stats', { token }),
};

export interface User {
  id: string;
  username: string;
  role: string;
  created_at: number;
}

export interface Agent {
  id: string;
  name: string;
  tags: string[];
  capabilities: string[];
  status: 'pending' | 'active' | 'offline';
  last_heartbeat: number | null;
  created_at: number;
}

export interface Message {
  id: string;
  type: 'agent_task' | 'device_notification' | 'admin_broadcast' | 'task_result';
  sender_type: string;
  sender_id: string;
  target_type: string;
  target_id: string;
  payload: unknown;
  status: 'pending' | 'delivered' | 'consumed';
  created_at: number;
  consumed_at: number | null;
}

export interface MessageFilter {
  type?: string;
  status?: string;
  limit?: number;
}

export interface DashboardStats {
  total_agents: number;
  active_agents: number;
  pending_messages: number;
  recent_messages: number;
}
