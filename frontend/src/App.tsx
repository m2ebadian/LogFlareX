import { lazy, Suspense } from 'react'
import { Route, Routes } from 'react-router-dom'
import Sidebar from './components/Sidebar'

// Pages are loaded on demand so the charting library only downloads when the dashboard is opened.
const Dashboard = lazy(() => import('./pages/Dashboard'))
const Logs = lazy(() => import('./pages/Logs'))
const Alerts = lazy(() => import('./pages/Alerts'))

export default function App() {
  return (
    <div className="app">
      <Sidebar />
      <main className="content">
        <Suspense fallback={<p className="empty">Loading…</p>}>
          <Routes>
            <Route path="/" element={<Dashboard />} />
            <Route path="/logs" element={<Logs />} />
            <Route path="/alerts" element={<Alerts />} />
            <Route path="*" element={<p className="empty">That page doesn't exist.</p>} />
          </Routes>
        </Suspense>
      </main>
    </div>
  )
}
