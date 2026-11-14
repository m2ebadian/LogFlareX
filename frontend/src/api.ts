import type {
  AlertEvent,
  AlertRule,
  AlertRuleInput,
  LogFilters,
  LogPage,
  SourceCount,
  Stats,
} from './types'

const BASE = '/api'

export function ruleToInput(rule: AlertRule): AlertRuleInput {
  const { name, level, source, threshold, window_minutes, cooldown_minutes, webhook_url, enabled } = rule
  return { name, level, source, threshold, window_minutes, cooldown_minutes, webhook_url, enabled }
}

export class ApiError extends Error {
  status: number

  constructor(status: number, message: string) {
    super(message)
    this.status = status
  }
}

// FastAPI validation errors come back as {detail: [{msg, loc}, ...]}, other errors as {detail: "..."}
function errorMessage(body: unknown, fallback: string): string {
  if (body && typeof body === 'object' && 'detail' in body) {
    const detail = (body as { detail: unknown }).detail
    if (typeof detail === 'string') return detail
    if (Array.isArray(detail) && detail.length > 0) {
      const first = detail[0] as { msg?: string; loc?: string[] }
      const field = first.loc?.[first.loc.length - 1]
      return field ? `${field}: ${first.msg}` : (first.msg ?? fallback)
    }
  }
  return fallback
}

async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  const response = await fetch(BASE + path, {
    headers: { 'Content-Type': 'application/json' },
    ...options,
  })
  if (!response.ok) {
    const body = await response.json().catch(() => null)
    throw new ApiError(response.status, errorMessage(body, `Request failed (${response.status})`))
  }
  if (response.status === 204) return undefined as T
  return response.json()
}

export function filtersToParams(filters: LogFilters): URLSearchParams {
  const params = new URLSearchParams()
  if (filters.levels.length) params.set('level', filters.levels.join(','))
  if (filters.source) params.set('source', filters.source)
  if (filters.q.trim()) params.set('q', filters.q.trim())
  if (filters.hours) {
    const start = new Date(Date.now() - filters.hours * 3600 * 1000)
    params.set('start', start.toISOString())
  }
  return params
}

export const api = {
  health: () => request<{ status: string }>('/health'),

  stats: (hours: number) => request<Stats>(`/stats?hours=${hours}`),

  logs: (filters: LogFilters, limit: number, offset: number) => {
    const params = filtersToParams(filters)
    params.set('limit', String(limit))
    params.set('offset', String(offset))
    return request<LogPage>(`/logs?${params}`)
  },

  exportUrl: (filters: LogFilters) => `${BASE}/logs/export?${filtersToParams(filters)}`,

  sources: () => request<SourceCount[]>('/sources'),

  rules: () => request<AlertRule[]>('/alerts/rules'),

  createRule: (rule: AlertRuleInput) =>
    request<AlertRule>('/alerts/rules', { method: 'POST', body: JSON.stringify(rule) }),

  updateRule: (id: number, rule: AlertRuleInput) =>
    request<AlertRule>(`/alerts/rules/${id}`, { method: 'PUT', body: JSON.stringify(rule) }),

  deleteRule: (id: number) => request<void>(`/alerts/rules/${id}`, { method: 'DELETE' }),

  runCheck: () => request<AlertEvent[]>('/alerts/check', { method: 'POST' }),

  events: (limit = 50) => request<AlertEvent[]>(`/alerts/events?limit=${limit}`),
}
