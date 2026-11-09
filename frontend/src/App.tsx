import { useState } from 'react'
import { Outlet } from 'react-router-dom'
import { AlertCircle, CheckCircle2, Info, X } from 'lucide-react'
import { Sidebar } from './components/Sidebar'
import { Topbar } from './components/Topbar'
import { useApp } from './context/AppContext'

export function AppShell() {
  const [sidebarOpen, setSidebarOpen] = useState(false)
  const { toasts, dismissToast } = useApp()

  return (
    <div className="app-shell">
      <Sidebar open={sidebarOpen} onClose={() => setSidebarOpen(false)} />
      <div className="app-main">
        <Topbar onMenu={() => setSidebarOpen(true)} />
        <main className="page">
          <Outlet />
        </main>
      </div>

      <div className="toast-stack" role="status" aria-live="polite">
        {toasts.map((toast) => (
          <div key={toast.id} className={`toast toast-${toast.tone}`}>
            {toast.tone === 'error' ? (
              <AlertCircle size={17} />
            ) : toast.tone === 'success' ? (
              <CheckCircle2 size={17} />
            ) : (
              <Info size={17} />
            )}
            <span>{toast.message}</span>
            <button onClick={() => dismissToast(toast.id)} aria-label="关闭提示">
              <X size={14} />
            </button>
          </div>
        ))}
      </div>
    </div>
  )
}
