import { useEffect, useMemo, useState } from 'react'
import {
  BookOpen,
  Database,
  FilePlus2,
  FileText,
  Plus,
  Search,
  ShieldCheck,
  Trash2,
  X,
} from 'lucide-react'
import { api } from '../api'
import { useApp } from '../context/AppContext'
import type { DocumentItem } from '../types'

const genreLabels: Record<string, string> = {
  notice: '通知',
  report: '报告',
  speech: '讲话',
  summary: '总结',
  plan: '方案',
  request: '请示',
  research: '调研',
  press: '新闻',
  reference: '参考',
}

export function LibraryPage() {
  const { meta, tenant, refreshKey, bumpRefresh, toast } = useApp()
  const [documents, setDocuments] = useState<DocumentItem[]>([])
  const [stats, setStats] = useState({ documents: 0, chunks: 0 })
  const [query, setQuery] = useState('')
  const [loading, setLoading] = useState(true)
  const [showCreate, setShowCreate] = useState(false)
  const [preview, setPreview] = useState<DocumentItem | null>(null)
  const [saving, setSaving] = useState(false)
  const [draft, setDraft] = useState({
    title: '',
    genre: 'reference',
    tags: '',
    content: '',
  })

  useEffect(() => {
    let cancelled = false
    setLoading(true)
    api
      .documents()
      .then((payload) => {
        if (cancelled) return
        setDocuments(payload.documents)
        setStats(payload.stats)
      })
      .catch((error) => {
        if (!cancelled) toast(error instanceof Error ? error.message : '加载素材失败', 'error')
      })
      .finally(() => {
        if (!cancelled) setLoading(false)
      })
    return () => {
      cancelled = true
    }
  }, [tenant?.id, refreshKey, toast])

  const filtered = useMemo(() => {
    const keyword = query.trim().toLowerCase()
    if (!keyword) return documents
    return documents.filter(
      (document) =>
        document.title.toLowerCase().includes(keyword) ||
        document.content.toLowerCase().includes(keyword) ||
        document.tags.some((tag) => tag.toLowerCase().includes(keyword)),
    )
  }, [documents, query])

  const submit = async () => {
    if (draft.title.trim().length < 2) {
      toast('请填写素材标题', 'error')
      return
    }
    if (draft.content.trim().length < 20) {
      toast('素材内容至少需要 20 个字', 'error')
      return
    }
    setSaving(true)
    try {
      await api.createDocument({
        title: draft.title.trim(),
        content: draft.content.trim(),
        genre: draft.genre,
        tags: draft.tags
          .split(/[,，、\s]+/)
          .map((tag) => tag.trim())
          .filter(Boolean),
      })
      toast('素材已入库，下一次写作会自动检索', 'success')
      setShowCreate(false)
      setDraft({ title: '', genre: 'reference', tags: '', content: '' })
      bumpRefresh()
    } catch (error) {
      toast(error instanceof Error ? error.message : '保存失败', 'error')
    } finally {
      setSaving(false)
    }
  }

  const remove = async (document: DocumentItem) => {
    if (!window.confirm(`删除「${document.title}」？删除后不会再参与检索。`)) return
    try {
      await api.deleteDocument(document.id)
      setDocuments((current) => current.filter((item) => item.id !== document.id))
      toast('素材已删除', 'success')
      bumpRefresh()
    } catch (error) {
      toast(error instanceof Error ? error.message : '删除失败', 'error')
    }
  }

  return (
    <div className="library-page page-inner">
      <header className="page-heading">
        <div>
          <span className="eyebrow">
            <span className="eyebrow-line" />
            {tenant?.short_name} · 知识资产
          </span>
          <h1>让每一篇文稿，都有据可查。</h1>
          <p>
            这里的材料只属当前写作空间。框架节点产生的检索词，会与文档片段做 BM25
            与向量混合匹配，并在成稿中留下可回跳的引用编号。
          </p>
        </div>
        <button className="primary-button" onClick={() => setShowCreate(true)}>
          <Plus size={16} /> 添加素材
        </button>
      </header>

      <div className="library-stats">
        <div className="library-stat">
          <span className="stat-icon">
            <BookOpen size={17} />
          </span>
          <div>
            <strong>{stats.documents}</strong>
            <span>份素材</span>
          </div>
          <small>按租户隔离存储</small>
        </div>
        <div className="library-stat">
          <span className="stat-icon amber">
            <Database size={17} />
          </span>
          <div>
            <strong>{stats.chunks}</strong>
            <span>个检索片段</span>
          </div>
          <small>自动切片与关键词标注</small>
        </div>
        <div className="library-stat">
          <span className="stat-icon blue">
            <ShieldCheck size={17} />
          </span>
          <div>
            <strong>{documents.filter((document) => document.is_seed).length}</strong>
            <span>份示例材料</span>
          </div>
          <small>可直接替换为你的文档</small>
        </div>
      </div>

      <section className="library-panel">
        <div className="library-toolbar">
          <div className="search-field">
            <Search size={15} />
            <input
              value={query}
              onChange={(event) => setQuery(event.target.value)}
              placeholder="搜索标题、正文或标签…"
            />
            {query && (
              <button onClick={() => setQuery('')} aria-label="清空搜索">
                <X size={13} />
              </button>
            )}
          </div>
          <span className="toolbar-meta">
            当前空间：{tenant?.name} · {filtered.length} 条结果
          </span>
        </div>

        {loading ? (
          <div className="library-loading">
            <span className="spinner dark" />
            正在读取素材目录…
          </div>
        ) : filtered.length === 0 ? (
          <div className="library-empty">
            <FileText size={28} strokeWidth={1.4} />
            <strong>{query ? '没有匹配的素材' : '这个空间还没有素材'}</strong>
            <p>{query ? '换一个关键词试试，或清空搜索。' : '添加一份政策文件、工作简报或历史成稿，让写作有据可依。'}</p>
            <button className="ghost-button" onClick={() => setShowCreate(true)}>
              <FilePlus2 size={15} /> 添加第一份素材
            </button>
          </div>
        ) : (
          <div className="document-list">
            <div className="document-row document-head">
              <span>素材</span>
              <span>标签</span>
              <span>片段</span>
              <span>更新时间</span>
              <span />
            </div>
            {filtered.map((document) => (
              <div className="document-row" key={document.id}>
                <button className="document-title" onClick={() => setPreview(document)}>
                  <span className="doc-type">{genreLabels[document.genre] || '资料'}</span>
                  <span>
                    <strong>{document.title}</strong>
                    <small>
                      {document.is_seed ? '示例材料 · ' : ''}约 {document.content.length} 字
                    </small>
                  </span>
                </button>
                <div className="doc-tags">
                  {document.tags.slice(0, 3).map((tag) => (
                    <span key={tag}>{tag}</span>
                  ))}
                </div>
                <span className="doc-chunks">{document.chunk_count} 段</span>
                <span className="doc-date">
                  {new Date(document.updated_at).toLocaleDateString('zh-CN', {
                    month: '2-digit',
                    day: '2-digit',
                  })}
                </span>
                <button
                  className="icon-button danger"
                  onClick={() => void remove(document)}
                  title="删除素材"
                >
                  <Trash2 size={15} />
                </button>
              </div>
            ))}
          </div>
        )}
      </section>

      <div className="library-footnote">
        <ShieldCheck size={15} />
        <span>
          检索请求始终携带租户标识，后端在 SQL 与索引两层过滤。其他空间无法通过接口读取这里的素材。
        </span>
      </div>

      {showCreate && (
        <div className="modal-backdrop" onMouseDown={() => setShowCreate(false)}>
          <div className="modal" onMouseDown={(event) => event.stopPropagation()}>
            <div className="modal-head">
              <div>
                <span className="mini-label">NEW SOURCE</span>
                <h2>添加一份素材</h2>
              </div>
              <button className="icon-button" onClick={() => setShowCreate(false)}>
                <X size={17} />
              </button>
            </div>
            <div className="modal-body">
              <label className="field">
                <span>标题</span>
                <input
                  value={draft.title}
                  onChange={(event) => setDraft({ ...draft, title: event.target.value })}
                  placeholder="例如：北辰区2027年数字政府建设工作要点"
                />
              </label>
              <div className="field-grid">
                <label className="field">
                  <span>材料类型</span>
                  <select
                    value={draft.genre}
                    onChange={(event) => setDraft({ ...draft, genre: event.target.value })}
                  >
                    <option value="reference">参考材料</option>
                    {meta?.genres.map((genre) => (
                      <option key={genre.key} value={genre.key}>
                        {genre.label}
                      </option>
                    ))}
                  </select>
                </label>
                <label className="field">
                  <span>标签（逗号分隔）</span>
                  <input
                    value={draft.tags}
                    onChange={(event) => setDraft({ ...draft, tags: event.target.value })}
                    placeholder="数字政府, 一网通办"
                  />
                </label>
              </div>
              <label className="field">
                <span>正文</span>
                <textarea
                  rows={9}
                  value={draft.content}
                  onChange={(event) => setDraft({ ...draft, content: event.target.value })}
                  placeholder="粘贴政策文件、领导讲话、工作数据或历史成稿。系统会自动切分检索片段。"
                />
              </label>
              <div className="modal-tip">
                <Database size={14} /> 入库后立即参与当前空间的混合检索；引用编号会指向这份材料。
              </div>
            </div>
            <div className="modal-foot">
              <button className="ghost-button" onClick={() => setShowCreate(false)}>
                取消
              </button>
              <button className="primary-button" onClick={() => void submit()} disabled={saving}>
                {saving ? <span className="spinner" /> : <Plus size={15} />}
                保存并入库
              </button>
            </div>
          </div>
        </div>
      )}

      {preview && (
        <div className="modal-backdrop" onMouseDown={() => setPreview(null)}>
          <div className="modal preview-modal" onMouseDown={(event) => event.stopPropagation()}>
            <div className="modal-head">
              <div>
                <span className="mini-label">{genreLabels[preview.genre] || '素材'} · {preview.chunk_count} 个片段</span>
                <h2>{preview.title}</h2>
              </div>
              <button className="icon-button" onClick={() => setPreview(null)}>
                <X size={17} />
              </button>
            </div>
            <div className="preview-tags">
              {preview.tags.map((tag) => (
                <span key={tag}>{tag}</span>
              ))}
            </div>
            <div className="preview-content">{preview.content}</div>
            <div className="modal-foot">
              <span className="modal-meta">
                更新于 {new Date(preview.updated_at).toLocaleString('zh-CN')}
              </span>
              <button className="ghost-button" onClick={() => setPreview(null)}>
                关闭
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  )
}
