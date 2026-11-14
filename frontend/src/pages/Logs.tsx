import { Fragment, useEffect, useRef, useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import { api } from '../api'
import LevelBadge from '../components/LevelBadge'
import RangePicker from '../components/RangePicker'
import { formatDateTime, formatNumber } from '../format'
import { usePolling } from '../hooks/usePolling'
import { LEVELS, type Level, type LogFilters } from '../types'

const PAGE_SIZE = 50

const RANGES = [
  { label: '15m', value: 0.25 },
  { label: '1h', value: 1 },
  { label: '24h', value: 24 },
  { label: '7d', value: 168 },
  { label: 'All', value: null },
]

// Filters live in the URL so a filtered view can be bookmarked or shared.
function readFilters(params: URLSearchParams): LogFilters {
  const levels = (params.get('level') ?? '')
    .split(',')
    .filter((level): level is Level => (LEVELS as readonly string[]).includes(level))
  const hours = params.get('hours')
  return {
    levels,
    source: params.get('source') ?? '',
    q: params.get('q') ?? '',
    hours: hours ? Number(hours) : null,
  }
}

export default function Logs() {
  const [params, setParams] = useSearchParams()
  const filters = readFilters(params)
  const [search, setSearch] = useState(filters.q)
  const [page, setPage] = useState(0)
  const [live, setLive] = useState(false)
  const [expanded, setExpanded] = useState<number | null>(null)
  const lastSeenId = useRef(0)

  const filterKey = params.toString()
  const logs = usePolling(
    async () => {
      const result = await api.logs(filters, PAGE_SIZE, page * PAGE_SIZE)
      // remember the newest id we've shown so live tail can highlight rows that just arrived
      const newSince = lastSeenId.current
      lastSeenId.current = Math.max(newSince, result.items[0]?.id ?? 0)
      return { ...result, newSince }
    },
    live ? 2000 : null,
    `${filterKey}|${page}`,
  )
  const sources = usePolling(api.sources, null)

  function updateParam(key: string, value: string) {
    const next = new URLSearchParams(params)
    if (value) next.set(key, value)
    else next.delete(key)
    setParams(next, { replace: true })
    setPage(0)
  }

  // wait until the user stops typing before searching
  useEffect(() => {
    if (search === filters.q) return
    const id = setTimeout(() => updateParam('q', search), 300)
    return () => clearTimeout(id)
  })

  function toggleLevel(level: Level) {
    const next = filters.levels.includes(level)
      ? filters.levels.filter((l) => l !== level)
      : [...filters.levels, level]
    updateParam('level', next.join(','))
  }

  function toggleLive() {
    setLive(!live)
    setPage(0)
  }

  function clearFilters() {
    setSearch('')
    setParams(new URLSearchParams(), { replace: true })
    setPage(0)
  }

  const data = logs.data

  const hasFilters = filters.levels.length > 0 || filters.source || filters.q || filters.hours
  const firstRow = data && data.total > 0 ? page * PAGE_SIZE + 1 : 0
  const lastRow = data ? Math.min((page + 1) * PAGE_SIZE, data.total) : 0

  return (
    <div className="page">
      <header className="page-header">
        <h1>Logs</h1>
        <div className="header-actions">
          <button type="button" className={`live-toggle ${live ? 'on' : ''}`} aria-pressed={live} onClick={toggleLive}>
            <span className="dot" />
            {live ? 'Live tail on' : 'Live tail'}
          </button>
          <a className="button secondary" href={api.exportUrl(filters)} download>
            Export CSV
          </a>
        </div>
      </header>

      <div className="filters">
        <input
          type="search"
          className="search"
          placeholder="Search messages"
          aria-label="Search messages"
          value={search}
          onChange={(event) => setSearch(event.target.value)}
        />
        <select
          aria-label="Source"
          value={filters.source}
          onChange={(event) => updateParam('source', event.target.value)}
        >
          <option value="">All sources</option>
          {sources.data?.map((item) => (
            <option key={item.source} value={item.source}>
              {item.source}
            </option>
          ))}
        </select>
        <RangePicker
          label="Time range"
          options={RANGES}
          value={filters.hours}
          onChange={(value) => updateParam('hours', value ? String(value) : '')}
        />
        <div className="level-toggles" role="group" aria-label="Levels">
          {LEVELS.map((level) => (
            <button
              key={level}
              type="button"
              className={`level-toggle level-${level.toLowerCase()}`}
              aria-pressed={filters.levels.includes(level)}
              onClick={() => toggleLevel(level)}
            >
              {level.toLowerCase()}
            </button>
          ))}
        </div>
        {hasFilters && (
          <button type="button" className="link-button" onClick={clearFilters}>
            Clear filters
          </button>
        )}
      </div>

      {logs.error && <p className="error-banner">Couldn't load logs: {logs.error}</p>}

      <div className="table-wrap">
        <table className="log-table">
          <thead>
            <tr>
              <th className="col-time">Time</th>
              <th className="col-level">Level</th>
              <th className="col-source">Source</th>
              <th>Message</th>
            </tr>
          </thead>
          <tbody>
            {data?.items.map((log) => (
              <Fragment key={log.id}>
                <tr
                  className={`log-row ${data.newSince && log.id > data.newSince ? 'new' : ''} ${
                    expanded === log.id ? 'open' : ''
                  }`}
                  onClick={() => setExpanded(expanded === log.id ? null : log.id)}
                  tabIndex={0}
                  onKeyDown={(event) => {
                    if (event.key === 'Enter') setExpanded(expanded === log.id ? null : log.id)
                  }}
                  aria-expanded={expanded === log.id}
                >
                  <td className="col-time">{formatDateTime(log.timestamp)}</td>
                  <td className="col-level">
                    <LevelBadge level={log.level} />
                  </td>
                  <td className="col-source">{log.source}</td>
                  <td className="message">{log.message}</td>
                </tr>
                {expanded === log.id && (
                  <tr className="log-details">
                    <td colSpan={4}>
                      <dl>
                        <dt>ID</dt>
                        <dd>{log.id}</dd>
                        <dt>Timestamp</dt>
                        <dd>{log.timestamp}</dd>
                        <dt>Source</dt>
                        <dd>{log.source}</dd>
                        <dt>Message</dt>
                        <dd className="wrap">{log.message}</dd>
                        <dt>Context</dt>
                        <dd>
                          {log.context ? <pre>{JSON.stringify(log.context, null, 2)}</pre> : <span>None</span>}
                        </dd>
                      </dl>
                    </td>
                  </tr>
                )}
              </Fragment>
            ))}
          </tbody>
        </table>
        {data && data.items.length === 0 && (
          <div className="empty">
            {hasFilters ? 'No logs match these filters.' : 'No logs yet. Send one with POST /logs to get started.'}
          </div>
        )}
      </div>

      <footer className="pager">
        <span>
          {data ? `${formatNumber(firstRow)}–${formatNumber(lastRow)} of ${formatNumber(data.total)}` : 'Loading…'}
        </span>
        <div>
          <button type="button" className="secondary" disabled={page === 0} onClick={() => setPage(page - 1)}>
            Newer
          </button>
          <button
            type="button"
            className="secondary"
            disabled={!data || lastRow >= data.total}
            onClick={() => {
              setLive(false)
              setPage(page + 1)
            }}
          >
            Older
          </button>
        </div>
      </footer>
    </div>
  )
}
