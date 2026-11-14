import { useState } from 'react'
import { Link } from 'react-router-dom'
import { Bar, BarChart, CartesianGrid, Legend, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { api } from '../api'
import LevelBadge from '../components/LevelBadge'
import RangePicker from '../components/RangePicker'
import { formatDateTime, formatNumber, formatPercent } from '../format'
import { usePolling } from '../hooks/usePolling'
import { LEVEL_COLORS, LEVELS } from '../types'

const RANGES = [
  { label: '1h', value: 1 },
  { label: '6h', value: 6 },
  { label: '24h', value: 24 },
  { label: '7d', value: 168 },
]

function tickLabel(iso: string, hours: number) {
  const date = new Date(iso)
  if (hours > 24) return date.toLocaleDateString('en-US', { weekday: 'short', hour: '2-digit', hour12: false })
  return date.toLocaleTimeString('en-US', { hour: '2-digit', minute: '2-digit', hour12: false })
}

export default function Dashboard() {
  const [hours, setHours] = useState(24)
  const stats = usePolling(() => api.stats(hours), 15000, String(hours))
  const errors = usePolling(
    () => api.logs({ levels: ['ERROR', 'CRITICAL'], source: '', q: '', hours }, 8, 0),
    15000,
    String(hours),
  )

  const data = stats.data
  const chartData = data?.timeline.map((point) => ({ time: point.time, ...point.counts })) ?? []
  const maxLevel = data ? Math.max(...Object.values(data.by_level), 1) : 1
  const maxSource = data?.top_sources[0]?.count ?? 1

  return (
    <div className="page">
      <header className="page-header">
        <h1>Dashboard</h1>
        <RangePicker
          label="Time range"
          options={RANGES}
          value={hours}
          onChange={(value) => setHours(value ?? 24)}
        />
      </header>

      {stats.error && <p className="error-banner">Couldn't load stats: {stats.error}</p>}

      {data && (
        <>
          {data.active_alerts > 0 ? (
            <Link to="/alerts" className="status-strip firing">
              <strong>
                {data.active_alerts} {data.active_alerts === 1 ? 'alert is' : 'alerts are'} firing
              </strong>
              <span>Open alerts to see which rules crossed their threshold.</span>
            </Link>
          ) : (
            <div className="status-strip quiet">
              <strong>All quiet</strong>
              <span>No alert rules are over their threshold right now.</span>
            </div>
          )}

          <dl className="figures">
            <div>
              <dt>Logs in range</dt>
              <dd>{formatNumber(data.total)}</dd>
            </div>
            <div>
              <dt>Error rate</dt>
              <dd className={data.error_rate > 0.05 ? 'bad' : undefined}>{formatPercent(data.error_rate)}</dd>
            </div>
            <div>
              <dt>Errors</dt>
              <dd>{formatNumber(data.by_level.ERROR + data.by_level.CRITICAL)}</dd>
            </div>
            <div>
              <dt>Active sources</dt>
              <dd>{data.source_count}</dd>
            </div>
          </dl>

          <section className="panel">
            <h2>Log volume</h2>
            <p className="panel-note">
              Logs per {data.bucket_minutes >= 60 ? `${data.bucket_minutes / 60} h` : `${data.bucket_minutes} min`},
              stacked by level
            </p>
            <div className="chart">
              <ResponsiveContainer width="100%" height={260}>
                <BarChart data={chartData} margin={{ top: 8, right: 8, left: -12, bottom: 0 }}>
                  <CartesianGrid vertical={false} stroke="#E3E8EF" />
                  <XAxis
                    dataKey="time"
                    tickFormatter={(value) => tickLabel(value, hours)}
                    minTickGap={40}
                    tick={{ fontSize: 12, fill: '#5B6B7F' }}
                    axisLine={{ stroke: '#C9D2DD' }}
                    tickLine={false}
                  />
                  <YAxis tick={{ fontSize: 12, fill: '#5B6B7F' }} axisLine={false} tickLine={false} />
                  <Tooltip
                    labelFormatter={(value) => formatDateTime(String(value))}
                    cursor={{ fill: 'rgba(27, 36, 48, 0.05)' }}
                  />
                  <Legend iconType="square" iconSize={10} itemSorter={null} wrapperStyle={{ fontSize: 12 }} />
                  {LEVELS.map((level) => (
                    <Bar key={level} dataKey={level} stackId="levels" fill={LEVEL_COLORS[level]} />
                  ))}
                </BarChart>
              </ResponsiveContainer>
            </div>
          </section>

          <div className="two-col">
            <section className="panel">
              <h2>By level</h2>
              <ul className="bars">
                {LEVELS.map((level) => (
                  <li key={level}>
                    <span className="bar-label">
                      <LevelBadge level={level} />
                    </span>
                    <span className="bar-track">
                      <span
                        className="bar-fill"
                        style={{
                          width: `${(data.by_level[level] / maxLevel) * 100}%`,
                          background: LEVEL_COLORS[level],
                        }}
                      />
                    </span>
                    <span className="bar-value">{formatNumber(data.by_level[level])}</span>
                  </li>
                ))}
              </ul>
            </section>

            <section className="panel">
              <h2>Busiest sources</h2>
              {data.top_sources.length === 0 ? (
                <p className="empty">No logs in this range yet.</p>
              ) : (
                <ul className="bars">
                  {data.top_sources.map((item) => (
                    <li key={item.source}>
                      <Link className="bar-label source-link" to={`/logs?source=${encodeURIComponent(item.source)}`}>
                        {item.source}
                      </Link>
                      <span className="bar-track">
                        <span className="bar-fill" style={{ width: `${(item.count / maxSource) * 100}%` }} />
                      </span>
                      <span className="bar-value">{formatNumber(item.count)}</span>
                    </li>
                  ))}
                </ul>
              )}
            </section>
          </div>
        </>
      )}

      <section className="panel">
        <div className="panel-title-row">
          <h2>Recent errors</h2>
          <Link to="/logs?level=ERROR,CRITICAL">View all errors</Link>
        </div>
        {errors.data && errors.data.items.length === 0 && <p className="empty">No errors in this range.</p>}
        <ul className="recent-errors">
          {errors.data?.items.map((log) => (
            <li key={log.id}>
              <time>{formatDateTime(log.timestamp)}</time>
              <LevelBadge level={log.level} />
              <span className="source">{log.source}</span>
              <span className="message">{log.message}</span>
            </li>
          ))}
        </ul>
      </section>
    </div>
  )
}
