import type {
  Conversation,
  DocumentItem,
  Meta,
  Overview,
  Tenant,
} from './types'

const TENANT_KEY = 'wenlan.tenant'

let activeTenant = localStorage.getItem(TENANT_KEY) || 'beichen'

export function getActiveTenant() {
  return activeTenant
}

export function setActiveTenant(tenantId: string) {
  activeTenant = tenantId
  localStorage.setItem(TENANT_KEY, tenantId)
}

async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  const response = await fetch(path, {
    ...init,
    headers: {
      'Content-Type': 'application/json',
      'X-Tenant-Id': activeTenant,
      ...(init.headers || {}),
    },
  })
  if (!response.ok) {
    let message = `请求失败（${response.status}）`
    try {
      const payload = await response.json()
      message = payload.detail || payload.message || message
    } catch {
      // ignore malformed error payload
    }
    throw new Error(typeof message === 'string' ? message : JSON.stringify(message))
  }
  return (await response.json()) as T
}

export const api = {
  meta: () => request<Meta>('/api/meta'),
  tenants: () => request<{ tenants: Tenant[] }>('/api/tenants'),
  overview: () => request<Overview>('/api/overview'),
  conversations: () => request<{ conversations: Conversation[] }>('/api/conversations'),
  conversation: (id: string) =>
    request<{ conversation: Conversation }>(`/api/conversations/${id}`),
  deleteConversation: (id: string) =>
    request<{ ok: boolean }>(`/api/conversations/${id}`, { method: 'DELETE' }),
  documents: (q = '') =>
    request<{ documents: DocumentItem[]; stats: Tenant['stats'] }>(
      `/api/documents${q ? `?q=${encodeURIComponent(q)}` : ''}`,
    ),
  createDocument: (payload: {
    title: string
    content: string
    genre: string
    tags: string[]
  }) =>
    request<{ document: DocumentItem }>('/api/documents', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  deleteDocument: (id: string) =>
    request<{ ok: boolean }>(`/api/documents/${id}`, { method: 'DELETE' }),
}

export type StreamPayload = {
  conversation_id?: string | null
  content: string
  genre: string
  tone: string
  length: number
  use_materials: boolean
}

export type StreamEvent = {
  type: string
  [key: string]: unknown
}

export async function streamChat(
  payload: StreamPayload,
  onEvent: (event: StreamEvent) => void,
  signal?: AbortSignal,
): Promise<void> {
  const response = await fetch('/api/chat/stream', {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      'X-Tenant-Id': activeTenant,
      Accept: 'text/event-stream',
    },
    body: JSON.stringify(payload),
    signal,
  })
  if (!response.ok || !response.body) {
    let message = `写作请求失败（${response.status}）`
    try {
      const data = await response.json()
      message = data.detail || message
    } catch {
      // ignore
    }
    throw new Error(message)
  }

  const reader = response.body.getReader()
  const decoder = new TextDecoder()
  let buffer = ''
  while (true) {
    const { value, done } = await reader.read()
    if (done) break
    buffer += decoder.decode(value, { stream: true })
    let boundary = buffer.indexOf('\n\n')
    while (boundary >= 0) {
      const block = buffer.slice(0, boundary)
      buffer = buffer.slice(boundary + 2)
      if (!block.startsWith(':')) {
        const dataLines = block
          .split('\n')
          .filter((line) => line.startsWith('data:'))
          .map((line) => line.slice(5).trim())
        if (dataLines.length) {
          try {
            onEvent(JSON.parse(dataLines.join('\n')) as StreamEvent)
          } catch {
            // ignore malformed frame
          }
        }
      }
      boundary = buffer.indexOf('\n\n')
    }
  }
}

export async function downloadRun(runId: string, format: 'md' | 'txt', title: string) {
  const response = await fetch(`/api/runs/${runId}/export?format=${format}`, {
    headers: { 'X-Tenant-Id': activeTenant },
  })
  if (!response.ok) throw new Error('导出失败，请稍后重试')
  const blob = await response.blob()
  const url = URL.createObjectURL(blob)
  const anchor = document.createElement('a')
  anchor.href = url
  anchor.download = `${title || '文澜文稿'}.${format}`
  document.body.appendChild(anchor)
  anchor.click()
  anchor.remove()
  URL.revokeObjectURL(url)
}
