export const LEVELS = ['DEBUG', 'INFO', 'WARNING', 'ERROR', 'CRITICAL'] as const
export type Level = (typeof LEVELS)[number]

export const LEVEL_COLORS: Record<Level, string> = {
  DEBUG: '#8A96A6',
  INFO: '#2F6FDE',
  WARNING: '#C99400',
  ERROR: '#E8590C',
  CRITICAL: '#B3123B',
}

export interface LogEntry {
  id: number
  timestamp: string
  level: Level
  message: string
  source: string
  context: Record<string, unknown> | null
}

export interface LogPage {
  items: LogEntry[]
  total: number
  limit: number
  offset: number
}

export interface SourceCount {
  source: string
  count: number
}

export interface Stats {
  hours: number
  total: number
  error_rate: number
  by_level: Record<Level, number>
  source_count: number
  top_sources: SourceCount[]
  timeline: { time: string; counts: Record<Level, number> }[]
  bucket_minutes: number
  active_alerts: number
}

export interface AlertRule {
  id: number
  name: string
  level: Level | null
  source: string | null
  threshold: number
  window_minutes: number
  cooldown_minutes: number
  webhook_url: string | null
  enabled: boolean
  created_at: string
  last_triggered_at: string | null
  current_count: number
  firing: boolean
}

export type AlertRuleInput = Pick<
  AlertRule,
  'name' | 'level' | 'source' | 'threshold' | 'window_minutes' | 'cooldown_minutes' | 'webhook_url' | 'enabled'
>

export interface AlertEvent {
  id: number
  rule_id: number
  rule_name: string
  triggered_at: string
  count: number
  message: string
  webhook_status: string | null
}

export interface LogFilters {
  levels: Level[]
  source: string
  q: string
  hours: number | null
}
