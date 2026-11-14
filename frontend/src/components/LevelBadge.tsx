import type { Level } from '../types'

export default function LevelBadge({ level }: { level: Level }) {
  return (
    <span className={`level-badge level-${level.toLowerCase()}`}>
      {level === 'WARNING' ? 'WARN' : level === 'CRITICAL' ? 'CRIT' : level}
    </span>
  )
}
