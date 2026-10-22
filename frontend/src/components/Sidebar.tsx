import { useEffect, useState } from 'react'
import { NavLink, useNavigate } from 'react-router-dom'
import {
  BookOpen,
  Clock3,
  FileText,
  History,
  Library,
  Plus,
  Sparkles,
} from 'lucide-react'
import { api } from '../api'
import { useApp } from '../context/AppContext'
import type { Conversation } from '../types'
import { Logo } from './Logo'

const navItems = [
  { to: '/', label: '写作台', icon: Sparkles, end: true },
  { to: '/library', label: '素材库', icon: Library },
  { to: '/history', label: '历史文稿', icon: History },
]

export function Sidebar({
  open,
  onClose,
}: {
  open: boolean
  onClose: () => void
}) {
  const { tenant, refreshKey, meta } = useApp()
  const [recent, setRecent] = useState<Conversation[]>([])
  const navigate = useNavigate()

  useEffect(() => {
    let cancelled = false
    api
      .conversations()
      .then((payload) => {
        if (!cancelled) setRecent(payload.conversations.slice(0, 5))
      })
      .catch(() => undefined)
    return () => {
      cancelled = true
    }
  }, [tenant?.id, refreshKey])

  const goNew = () => {
    navigate('/')
    onClose()
  }

  return (
    <>
      <aside className={`sidebar ${open ? 'is-open' : ''}`}>
        <div className="sidebar-head">
          <Logo />
          <span className="pro-badge">工作室</span>
        </div>

        <button className="new-doc" onClick={goNew}>
          <Plus size={17} strokeWidth={2.2} />
          新建写作
          <span className="new-doc-key">N</span>
        </button>

        <nav className="nav">
          {navItems.map((item) => (
            <NavLink
              key={item.to}
              to={item.to}
              end={item.end}
              className={({ isActive }) => `nav-item ${isActive ? 'active' : ''}`}
              onClick={onClose}
            >
              <item.icon size={17} strokeWidth={1.8} />
              {item.label}
            </NavLink>
          ))}
        </nav>

        <div className="sidebar-section">
          <div className="section-label">
            <span>最近写作</span>
            <Clock3 size={13} />
          </div>
          <div className="recent-list">
            {recent.length === 0 && <p className="sidebar-empty">还没有文稿，从一句话开始。</p>}
            {recent.map((item) => (
              <button
                key={item.id}
                className="recent-item"
                onClick={() => {
                  navigate(`/write/${item.id}`)
                  onClose()
                }}
              >
                <FileText size={14} strokeWidth={1.7} />
                <span>{item.title}</span>
              </button>
            ))}
          </div>
        </div>

        <div className="sidebar-section sidebar-collection">
          <div className="section-label">
            <span>工作空间</span>
            <BookOpen size={13} />
          </div>
          <div className="collection-row">
            <span className="collection-dot" style={{ background: tenant?.accent || '#0f6b5c' }} />
            <div>
              <strong>{tenant?.short_name || '加载中'}</strong>
              <small>{tenant?.stats.documents ?? 0} 份素材 · {tenant?.stats.chunks ?? 0} 个片段</small>
            </div>
          </div>
        </div>

        <div className="sidebar-foot">
          <div className="engine-card">
            <span className={`engine-dot ${meta?.engine.mode === 'model' ? 'live' : ''}`} />
            <div>
              <strong>{meta?.engine.label || '本地演示引擎'}</strong>
              <small>{meta?.engine.mode === 'model' ? '框架 · 成稿 · 评审' : '无需密钥，开箱可用'}</small>
            </div>
          </div>
          <div className="user-row">
            <span className="avatar">澜</span>
            <div>
              <strong>{tenant?.short_name || '文澜用户'}</strong>
              <small>多租户隔离空间</small>
            </div>
          </div>
        </div>
      </aside>
      {open && <button className="sidebar-scrim" aria-label="关闭菜单" onClick={onClose} />}
    </>
  )
}
