import { useEffect, useRef, useState } from 'react'
import { api, ruleToInput } from '../api'
import RuleForm from '../components/RuleForm'
import { formatDateTime, timeAgo } from '../format'
import { usePolling } from '../hooks/usePolling'
import type { AlertRule, AlertRuleInput } from '../types'

function describeRule(rule: AlertRule) {
  const what = rule.level ? `${rule.level} logs` : 'logs of any level'
  const where = rule.source ? `from ${rule.source}` : 'from any source'
  return `${rule.threshold}+ ${what} ${where} within ${rule.window_minutes} min`
}

function ruleStatus(rule: AlertRule) {
  if (!rule.enabled) return 'paused'
  return rule.firing ? 'firing' : 'ok'
}

export default function Alerts() {
  const rules = usePolling(api.rules, 10000)
  const events = usePolling(() => api.events(30), 10000)
  const sources = usePolling(api.sources, null)
  // undefined = form closed, null = creating a new rule, otherwise editing that rule
  const [editing, setEditing] = useState<AlertRule | null | undefined>(undefined)
  const [notice, setNotice] = useState<string | null>(null)
  const dialogRef = useRef<HTMLDialogElement>(null)

  useEffect(() => {
    const dialog = dialogRef.current
    if (!dialog) return
    if (editing !== undefined && !dialog.open) dialog.showModal()
    if (editing === undefined && dialog.open) dialog.close()
  }, [editing])

  function refreshAll() {
    rules.refresh()
    events.refresh()
  }

  async function saveRule(input: AlertRuleInput) {
    if (editing) {
      await api.updateRule(editing.id, input)
      setNotice(`Saved "${input.name}"`)
    } else {
      await api.createRule(input)
      setNotice(`Created "${input.name}"`)
    }
    setEditing(undefined)
    refreshAll()
  }

  async function toggleRule(rule: AlertRule) {
    await api.updateRule(rule.id, { ...ruleToInput(rule), enabled: !rule.enabled })
    rules.refresh()
  }

  async function deleteRule(rule: AlertRule) {
    if (!window.confirm(`Delete "${rule.name}"? Its alert history will be deleted too.`)) return
    await api.deleteRule(rule.id)
    setNotice(`Deleted "${rule.name}"`)
    refreshAll()
  }

  async function runCheck() {
    const fired = await api.runCheck()
    setNotice(fired.length ? `${fired.length} rule${fired.length > 1 ? 's' : ''} fired` : 'Checked all rules, nothing new fired')
    refreshAll()
  }

  return (
    <div className="page">
      <header className="page-header">
        <h1>Alerts</h1>
        <div className="header-actions">
          <button type="button" className="secondary" onClick={runCheck}>
            Check now
          </button>
          <button type="button" onClick={() => setEditing(null)}>
            New rule
          </button>
        </div>
      </header>

      {notice && (
        <p className="notice" role="status">
          {notice}
          <button type="button" className="link-button" onClick={() => setNotice(null)} aria-label="Dismiss">
            Dismiss
          </button>
        </p>
      )}
      {rules.error && <p className="error-banner">Couldn't load rules: {rules.error}</p>}

      <section className="panel flush">
        <table className="rules-table">
          <thead>
            <tr>
              <th>Status</th>
              <th>Rule</th>
              <th>Right now</th>
              <th>Last fired</th>
              <th>Webhook</th>
              <th aria-label="Actions" />
            </tr>
          </thead>
          <tbody>
            {rules.data?.map((rule) => {
              const status = ruleStatus(rule)
              const fill = Math.min(rule.current_count / rule.threshold, 1)
              return (
                <tr key={rule.id} className={`rule-${status}`}>
                  <td>
                    <span className={`status-pill ${status}`}>{status}</span>
                  </td>
                  <td>
                    <div className="rule-name">{rule.name}</div>
                    <div className="rule-condition">{describeRule(rule)}</div>
                  </td>
                  <td>
                    <div className="meter" title={`${rule.current_count} of ${rule.threshold}`}>
                      <span style={{ width: `${fill * 100}%` }} />
                    </div>
                    <div className="meter-label">
                      {rule.current_count} / {rule.threshold}
                    </div>
                  </td>
                  <td>{timeAgo(rule.last_triggered_at)}</td>
                  <td>{rule.webhook_url ? 'Yes' : 'No'}</td>
                  <td className="row-actions">
                    <button type="button" className="link-button" onClick={() => toggleRule(rule)}>
                      {rule.enabled ? 'Pause' : 'Resume'}
                    </button>
                    <button type="button" className="link-button" onClick={() => setEditing(rule)}>
                      Edit
                    </button>
                    <button type="button" className="link-button danger" onClick={() => deleteRule(rule)}>
                      Delete
                    </button>
                  </td>
                </tr>
              )
            })}
          </tbody>
        </table>
        {rules.data?.length === 0 && (
          <div className="empty">
            No alert rules yet. Create one to get notified when errors pile up.
          </div>
        )}
      </section>

      <section className="panel">
        <h2>History</h2>
        {events.data?.length === 0 && <p className="empty">No alerts have fired yet.</p>}
        <ol className="timeline">
          {events.data?.map((event) => (
            <li key={event.id}>
              <time>{formatDateTime(event.triggered_at)}</time>
              <div>
                <strong>{event.rule_name}</strong>
                <p>{event.message}</p>
                {event.webhook_status && <span className="webhook-status">Webhook: {event.webhook_status}</span>}
              </div>
            </li>
          ))}
        </ol>
      </section>

      <dialog ref={dialogRef} onClose={() => setEditing(undefined)}>
        {editing !== undefined && (
          <RuleForm
            key={editing?.id ?? 'new'}
            rule={editing}
            sources={sources.data?.map((s) => s.source) ?? []}
            onSave={saveRule}
            onCancel={() => setEditing(undefined)}
          />
        )}
      </dialog>
    </div>
  )
}
