import { useState, type FormEvent } from 'react'
import { ruleToInput } from '../api'
import { LEVELS, type AlertRule, type AlertRuleInput, type Level } from '../types'

interface Props {
  rule: AlertRule | null
  sources: string[]
  onSave: (input: AlertRuleInput) => Promise<void>
  onCancel: () => void
}

const EMPTY: AlertRuleInput = {
  name: '',
  level: 'ERROR',
  source: null,
  threshold: 10,
  window_minutes: 5,
  cooldown_minutes: 10,
  webhook_url: null,
  enabled: true,
}

export default function RuleForm({ rule, sources, onSave, onCancel }: Props) {
  const [form, setForm] = useState<AlertRuleInput>(rule ? ruleToInput(rule) : EMPTY)
  const [error, setError] = useState<string | null>(null)
  const [saving, setSaving] = useState(false)

  function update<K extends keyof AlertRuleInput>(key: K, value: AlertRuleInput[K]) {
    setForm({ ...form, [key]: value })
  }

  async function handleSubmit(event: FormEvent) {
    event.preventDefault()
    setSaving(true)
    setError(null)
    try {
      await onSave({ ...form, webhook_url: form.webhook_url?.trim() || null })
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not save the rule')
      setSaving(false)
    }
  }

  return (
    <form className="rule-form" onSubmit={handleSubmit}>
      <h2>{rule ? 'Edit rule' : 'New alert rule'}</h2>

      <label>
        Name
        <input
          required
          maxLength={100}
          value={form.name}
          onChange={(e) => update('name', e.target.value)}
          placeholder="e.g. Checkout errors"
          autoFocus
        />
      </label>

      <div className="form-row">
        <label>
          Level
          <select value={form.level ?? ''} onChange={(e) => update('level', (e.target.value || null) as Level | null)}>
            <option value="">Any level</option>
            {LEVELS.map((level) => (
              <option key={level} value={level}>
                {level}
              </option>
            ))}
          </select>
        </label>
        <label>
          Source
          <input
            list="known-sources"
            value={form.source ?? ''}
            onChange={(e) => update('source', e.target.value || null)}
            placeholder="Any source"
          />
          <datalist id="known-sources">
            {sources.map((source) => (
              <option key={source} value={source} />
            ))}
          </datalist>
        </label>
      </div>

      <div className="form-row">
        <label>
          Alert when at least
          <input
            type="number"
            min={1}
            required
            value={form.threshold}
            onChange={(e) => update('threshold', Number(e.target.value))}
          />
        </label>
        <label>
          logs arrive within (minutes)
          <input
            type="number"
            min={1}
            max={1440}
            required
            value={form.window_minutes}
            onChange={(e) => update('window_minutes', Number(e.target.value))}
          />
        </label>
      </div>

      <label>
        Quiet period after firing (minutes)
        <input
          type="number"
          min={0}
          max={1440}
          value={form.cooldown_minutes}
          onChange={(e) => update('cooldown_minutes', Number(e.target.value))}
        />
      </label>

      <label>
        Webhook URL
        <input
          type="url"
          value={form.webhook_url ?? ''}
          onChange={(e) => update('webhook_url', e.target.value)}
          placeholder="https://hooks.slack.com/services/..."
        />
        <span className="hint">Optional. Works with Slack and Discord incoming webhooks.</span>
      </label>

      <label className="checkbox">
        <input type="checkbox" checked={form.enabled} onChange={(e) => update('enabled', e.target.checked)} />
        Enabled
      </label>

      {error && <p className="form-error">{error}</p>}

      <div className="form-actions">
        <button type="button" className="secondary" onClick={onCancel}>
          Cancel
        </button>
        <button type="submit" disabled={saving}>
          {saving ? 'Saving…' : rule ? 'Save changes' : 'Create rule'}
        </button>
      </div>
    </form>
  )
}
