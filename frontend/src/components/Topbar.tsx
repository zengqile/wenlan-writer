import { ChevronDown, Menu, Sparkles } from 'lucide-react'
import { useLocation } from 'react-router-dom'
import { useApp } from '../context/AppContext'

const labels: Record<string, { eyebrow: string; title: string }> = {
  '/': { eyebrow: '写作台', title: '新建文稿' },
  '/library': { eyebrow: '知识资产', title: '素材库' },
  '/history': { eyebrow: '工作记录', title: '历史文稿' },
  '/write': { eyebrow: '写作台', title: '写作对话' },
}

export function Topbar({ onMenu }: { onMenu: () => void }) {
  const { meta, tenants, tenant, switchTenant } = useApp()
  const location = useLocation()
  const key = location.pathname.startsWith('/write') ? '/write' : location.pathname
  const current = labels[key] || labels['/']
  const isWorkspace = location.pathname.startsWith('/write')

  return (
    <header className="topbar">
      <div className="topbar-left">
        <button className="icon-button mobile-menu" onClick={onMenu} aria-label="打开菜单">
          <Menu size={18} />
        </button>
        <div className="breadcrumb">
          <span>{current.eyebrow}</span>
          <i>/</i>
          <strong>{isWorkspace ? '对话写作' : current.title}</strong>
        </div>
      </div>

      <div className="topbar-right">
        <span className={`engine-pill ${meta?.engine.mode === 'model' ? 'model' : ''}`}>
          <Sparkles size={13} />
          {meta?.engine.mode === 'model' ? '大模型已连接' : '离线演示引擎'}
        </span>
        <label className="tenant-select">
          <span className="tenant-initial" style={{ background: tenant?.accent || '#0f6b5c' }}>
            {tenant?.short_name?.slice(0, 1) || '文'}
          </span>
          <span className="tenant-copy">
            <small>写作空间</small>
            <strong>{tenant?.short_name || '北辰政务'}</strong>
          </span>
          <select
            value={tenant?.id || 'beichen'}
            onChange={(event) => void switchTenant(event.target.value)}
            aria-label="切换写作空间"
          >
            {tenants.map((item) => (
              <option key={item.id} value={item.id}>
                {item.name}
              </option>
            ))}
          </select>
          <ChevronDown size={14} />
        </label>
      </div>
    </header>
  )
}
