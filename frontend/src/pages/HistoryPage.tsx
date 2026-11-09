import { useEffect, useMemo, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import {
  ArrowUpRight,
  Clock3,
  FileText,
  History,
  Search,
  Sparkles,
  Trash2,
} from 'lucide-react'
import { api } from '../api'
import { useApp } from '../context/AppContext'
import type { Conversation } from '../types'

const genreLabels: Record<string, string> = {
  notice: '通知',
  report: '报告',
  speech: '讲话',
  summary: '总结',
  plan: '方案',
  request: '请示',
  research: '调研',
  press: '新闻',
}

export function HistoryPage() {
  const { tenant, refreshKey, toast } = useApp()
  const navigate = useNavigate()
  const [items, setItems] = useState<Conversation[]>([])
  const [query, setQuery] = useState('')
  const [loading, setLoading] = useState(true)

  const load = () => {
    setLoading(true)
    api
      .conversations()
      .then((payload) => setItems(payload.conversations))
      .catch((error) => toast(error instanceof Error ? error.message : '加载历史失败', 'error'))
      .finally(() => setLoading(false))
  }

  useEffect(() => {
    load()
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [tenant?.id, refreshKey])

  const filtered = useMemo(() => {
    const keyword = query.trim().toLowerCase()
    if (!keyword) return items
    return items.filter(
      (item) =>
        item.title.toLowerCase().includes(keyword) ||
        item.topic.toLowerCase().includes(keyword),
    )
  }, [items, query])

  const remove = async (item: Conversation) => {
    if (!window.confirm(`删除「${item.title}」？对话和成稿将一并移除。`)) return
    try {
      await api.deleteConversation(item.id)
      setItems((current) => current.filter((entry) => entry.id !== item.id))
      toast('文稿已删除', 'success')
    } catch (error) {
      toast(error instanceof Error ? error.message : '删除失败', 'error')
    }
  }

  return (
    <div className="history-page page-inner">
      <header className="page-heading">
        <div>
          <span className="eyebrow">
            <span className="eyebrow-line" />
            {tenant?.short_name} · 工作记录
          </span>
          <h1>写过的每一稿，都还留着来路。</h1>
          <p>对话、成稿、引用素材和校验结果一起保存，方便你回头核对或继续修改。</p>
        </div>
        <button className="primary-button" onClick={() => navigate('/')}>
          <Sparkles size={16} /> 新建写作
        </button>
      </header>

      <div className="history-toolbar">
        <div className="search-field">
          <Search size={15} />
          <input
            value={query}
            onChange={(event) => setQuery(event.target.value)}
            placeholder="搜索标题或写作主题…"
          />
        </div>
        <span className="toolbar-meta">{filtered.length} 篇文稿</span>
      </div>

      {loading ? (
        <div className="library-loading">
          <span className="spinner dark" /> 正在整理文稿…
        </div>
      ) : filtered.length === 0 ? (
        <div className="history-empty">
          <History size={30} strokeWidth={1.4} />
          <strong>{query ? '没有找到相关文稿' : '还没有写过文稿'}</strong>
          <p>{query ? '换个关键词试试。' : '从一句话开始，文澜会记录完整的三节点写作过程。'}</p>
          <button className="primary-button" onClick={() => navigate('/')}>
            <Sparkles size={15} /> 开始第一篇
          </button>
        </div>
      ) : (
        <div className="history-grid">
          {filtered.map((item) => (
            <article key={item.id} className="history-card">
              <button className="history-card-main" onClick={() => navigate(`/write/${item.id}`)}>
                <div className="history-card-top">
                  <span className="doc-type">{genreLabels[item.genre] || item.genre}</span>
                  <span className={`history-status status-${item.status}`}>
                    {item.status === 'ready' ? '已保存' : item.status === 'writing' ? '写作中' : '需处理'}
                  </span>
                </div>
                <h3>{item.title}</h3>
                <p>{item.topic || '未记录写作主题'}</p>
                <div className="history-card-foot">
                  <span>
                    <Clock3 size={13} />
                    {new Date(item.updated_at).toLocaleString('zh-CN', {
                      month: '2-digit',
                      day: '2-digit',
                      hour: '2-digit',
                      minute: '2-digit',
                    })}
                  </span>
                  <span>
                    <FileText size={13} />
                    {item.message_count || 0} 条消息
                  </span>
                  <span className="open-hint">
                    打开 <ArrowUpRight size={13} />
                  </span>
                </div>
              </button>
              <button
                className="history-delete"
                onClick={() => void remove(item)}
                title="删除文稿"
              >
                <Trash2 size={14} />
              </button>
            </article>
          ))}
        </div>
      )}
    </div>
  )
}
