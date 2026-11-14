import { NavLink } from 'react-router-dom'
import { api } from '../api'
import { usePolling } from '../hooks/usePolling'

const links = [
  { to: '/', label: 'Dashboard' },
  { to: '/logs', label: 'Logs' },
  { to: '/alerts', label: 'Alerts' },
]

export default function Sidebar() {
  const health = usePolling(api.health, 15000)
  const online = health.data?.status === 'ok' && !health.error

  return (
    <aside className="sidebar">
      <div className="brand">
        <img src="/favicon.svg" alt="" width={28} height={28} />
        <span>LogFlareX</span>
      </div>

      <nav>
        {links.map((link) => (
          <NavLink key={link.to} to={link.to} end={link.to === '/'}>
            {link.label}
          </NavLink>
        ))}
      </nav>

      <div className={`api-status ${online ? 'online' : 'offline'}`} role="status">
        <span className="dot" />
        {health.loading ? 'Connecting…' : online ? 'API connected' : 'API unreachable'}
      </div>
    </aside>
  )
}
