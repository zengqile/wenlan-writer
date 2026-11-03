import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { useLocation, useNavigate, useParams } from 'react-router-dom'
import {
  ArrowLeft,
  Check,
  Copy,
  Download,
  FileText,
  PanelRight,
  RefreshCw,
  Sparkles,
  Wand2,
} from 'lucide-react'
import { api, downloadRun, streamChat, type StreamEvent } from '../api'
import { Composer, type ComposerValue } from '../components/Composer'
import { DraftView } from '../components/DraftView'
import { EvidencePanel } from '../components/EvidencePanel'
import { Pipeline, defaultStages } from '../components/Pipeline'
import { useApp } from '../context/AppContext'
import type {
  Conversation,
  Framework,
  Material,
  Message,
  StageInfo,
  Validation,
} from '../types'

function nowIso() {
  return new Date().toISOString()
}

function shortDate(value?: string) {
  if (!value) return ''
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return ''
  return date.toLocaleDateString('zh-CN', { month: 'long', day: 'numeric', hour: '2-digit', minute: '2-digit' })
}

export function WorkspacePage() {
  const { conversationId } = useParams()
  const location = useLocation()
  const navigate = useNavigate()
  const { meta, tenant, refresh, bumpRefresh, toast } = useApp()

  const [conversation, setConversation] = useState<Conversation | null>(null)
  const [messages, setMessages] = useState<Message[]>([])
  const [stages, setStages] = useState<StageInfo[]>(defaultStages())
  const [running, setRunning] = useState(false)
  const [materials, setMaterials] = useState<Material[]>([])
  const [validation, setValidation] = useState<Validation | null>(null)
  const [framework, setFramework] = useState<Framework | null>(null)
  const [selectedCitation, setSelectedCitation] = useState<number | null>(null)
  const [panelOpen, setPanelOpen] = useState(true)
  const [copied, setCopied] = useState(false)
  const [form, setForm] = useState<ComposerValue>({
    prompt: '',
    genre: 'notice',
    tone: '庄重规范',
    length: 1200,
    useMaterials: true,
  })

  const bottomRef = useRef<HTMLDivElement>(null)
  const autostartRef = useRef(false)
  const skipLoadRef = useRef(false)
  const runningRef = useRef(false)
  const activeIdRef = useRef<string | undefined>(conversationId)

  useEffect(() => {
    activeIdRef.current = conversationId
  }, [conversationId])

  useEffect(() => {
    if (!meta) return
    setForm((current) => ({
      ...current,
      genre: current.genre || meta.genres[0]?.key || 'notice',
      tone: current.tone || meta.tones[0]?.value || '庄重规范',
      length: current.length || 1200,
    }))
  }, [meta])

  const resetEvidence = useCallback(() => {
    setMaterials([])
    setValidation(null)
    setFramework(null)
    setSelectedCitation(null)
  }, [])

  useEffect(() => {
    if (!conversationId) {
      setConversation(null)
      setMessages([])
      setStages(defaultStages())
      resetEvidence()
      setForm((current) => ({ ...current, prompt: '' }))
      return
    }
    if (skipLoadRef.current) {
      skipLoadRef.current = false
      return
    }
    let cancelled = false
    api
      .conversation(conversationId)
      .then((payload) => {
        if (cancelled) return
        const loaded = payload.conversation
        setConversation(loaded)
        setMessages(loaded.messages || [])
        setForm((current) => ({
          ...current,
          genre: loaded.genre || current.genre,
          prompt: '',
        }))
        const lastAssistant = [...(loaded.messages || [])]
          .reverse()
          .find((message) => message.role === 'assistant' && message.meta)
        if (lastAssistant?.meta) {
          setMaterials(lastAssistant.meta.materials || [])
          setValidation(lastAssistant.meta.validation || null)
          setFramework(lastAssistant.meta.framework || null)
          if (lastAssistant.meta.trace?.length) {
            setStages(lastAssistant.meta.trace)
          } else {
            setStages(
              defaultStages().map((stage) => ({
                ...stage,
                status: 'done',
                summary: '已完成',
              })),
            )
          }
        } else {
          setStages(defaultStages())
          resetEvidence()
        }
      })
      .catch((error) => {
        toast(error instanceof Error ? error.message : '加载文稿失败', 'error')
        navigate('/', { replace: true })
      })
    return () => {
      cancelled = true
    }
  }, [conversationId, navigate, resetEvidence, toast])

  useEffect(() => {
    if (running) {
      bottomRef.current?.scrollIntoView({ behavior: 'smooth', block: 'end' })
      return
    }
    const last = messages[messages.length - 1]
    if (last?.role === 'assistant') {
      window.requestAnimationFrame(() => {
        document
          .querySelector(`[data-message-id="${last.id}"]`)
          ?.scrollIntoView({ behavior: 'auto', block: 'start' })
      })
    } else {
      bottomRef.current?.scrollIntoView({ behavior: 'auto', block: 'end' })
    }
    // Only react to message count changes, not every stage tick.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [messages.length, running])

  const handleEvent = useCallback(
    (event: StreamEvent) => {
      if (event.type === 'meta') {
        const id = String(event.conversation_id || '')
        if (id) activeIdRef.current = id
        const userMessage = event.user_message as Message | undefined
        if (userMessage) {
          setMessages((current) => {
            const withoutTemp = current.filter((message) => message.id !== 'temp-user')
            if (withoutTemp.some((message) => message.id === userMessage.id)) return withoutTemp
            return [...withoutTemp, userMessage]
          })
        }
        return
      }
      if (event.type === 'stage') {
        const node = String(event.node || '')
        setStages((current) =>
          current.map((stage) =>
            stage.node === node
              ? {
                  ...stage,
                  status: (event.status as StageInfo['status']) || 'running',
                  summary: (event.summary as string) || stage.summary,
                  message: (event.message as string) || stage.message,
                  detail: (event.detail as Record<string, unknown>) || stage.detail,
                  elapsed_ms: (event.elapsed_ms as number) || stage.elapsed_ms,
                }
              : stage,
          ),
        )
        return
      }
      if (event.type === 'final') {
        const message = event.message as Message
        const finalValidation = event.validation as Validation
        const finalMaterials = (event.materials as Material[]) || []
        const finalFramework = event.framework as Framework
        const finalConversation = event.conversation as Conversation
        setMessages((current) => [...current, message])
        setValidation(finalValidation)
        setMaterials(finalMaterials)
        setFramework(finalFramework)
        if (message.meta.trace?.length) setStages(message.meta.trace)
        if (finalConversation) setConversation(finalConversation)
        setRunning(false)
        runningRef.current = false
        bumpRefresh()
        const id = String(event.conversation_id || finalConversation?.id || activeIdRef.current || '')
        if (id) {
          skipLoadRef.current = true
          navigate(`/write/${id}`, { replace: true })
        }
        return
      }
      if (event.type === 'error') {
        toast(String(event.message || '写作流程中断'), 'error')
        setRunning(false)
        runningRef.current = false
        bumpRefresh()
      }
    },
    [bumpRefresh, navigate, toast],
  )

  const startDraft = useCallback(
    async (options: ComposerValue) => {
      if (runningRef.current || !options.prompt.trim()) return
      runningRef.current = true
      setRunning(true)
      setPanelOpen(true)
      setStages(defaultStages())
      resetEvidence()
      const tempUser: Message = {
        id: 'temp-user',
        role: 'user',
        content: options.prompt.trim(),
        meta: {},
        created_at: nowIso(),
      }
      setMessages((current) => [...current, tempUser])
      try {
        await streamChat(
          {
            conversation_id: conversation?.id || activeIdRef.current || null,
            content: options.prompt.trim(),
            genre: options.genre,
            tone: options.tone,
            length: options.length,
            use_materials: options.useMaterials,
          },
          handleEvent,
        )
        setForm((current) => ({ ...current, prompt: '' }))
      } catch (error) {
        toast(error instanceof Error ? error.message : '写作失败', 'error')
        runningRef.current = false
        setRunning(false)
        setMessages((current) => current.filter((message) => message.id !== 'temp-user'))
      }
    },
    [conversation?.id, handleEvent, resetEvidence, toast],
  )

  useEffect(() => {
    if (autostartRef.current || !meta) return
    const state = location.state as { autostart?: boolean; options?: ComposerValue } | null
    if (state?.autostart && state.options) {
      autostartRef.current = true
      setForm(state.options)
      navigate('/write', { replace: true, state: null })
      void startDraft(state.options)
    }
  }, [location.state, meta, navigate, startDraft])

  const latestAssistant = useMemo(
    () => [...messages].reverse().find((message) => message.role === 'assistant'),
    [messages],
  )
  const activeTitle = conversation?.title || framework?.title || '新的文稿'
  const genreLabel =
    framework?.genre_label ||
    meta?.genres.find((genre) => genre.key === form.genre)?.label ||
    '自动识别'
  const canExport = Boolean(latestAssistant?.meta.run_id && validation)
  const exchangeCount = messages.filter((message) => message.role === 'user').length

  const copyDraft = async () => {
    if (!latestAssistant) return
    await navigator.clipboard.writeText(latestAssistant.content)
    setCopied(true)
    toast('成稿已复制', 'success')
    window.setTimeout(() => setCopied(false), 1800)
  }

  const exportDraft = async (format: 'md' | 'txt') => {
    if (!latestAssistant?.meta.run_id) return
    try {
      await downloadRun(latestAssistant.meta.run_id, format, activeTitle)
      toast(`已导出 .${format}`, 'success')
    } catch (error) {
      toast(error instanceof Error ? error.message : '导出失败', 'error')
    }
  }

  return (
    <div className="workspace-page">
      <header className="workspace-head">
        <button className="back-link" onClick={() => navigate('/')}>
          <ArrowLeft size={15} /> 写作台
        </button>
        <div className="workspace-title-row">
          <div>
            <div className="workspace-kicker">
              <span className="genre-chip">{genreLabel}</span>
              <span>{tenant?.short_name}</span>
              {conversation?.updated_at && <span>· {shortDate(conversation.updated_at)}</span>}
              <span className="workspace-status">
                <i /> {running ? '正在写作' : exchangeCount ? '已保存' : '未开始'}
              </span>
            </div>
            <h1>{activeTitle}</h1>
          </div>
          <div className="workspace-actions">
            <button className="ghost-button" onClick={() => void copyDraft()} disabled={!latestAssistant}>
              {copied ? <Check size={15} /> : <Copy size={15} />}
              {copied ? '已复制' : '复制'}
            </button>
            <div className="export-group">
              <button
                className="ghost-button"
                onClick={() => void exportDraft('md')}
                disabled={!canExport}
              >
                <Download size={15} /> 导出
              </button>
              <div className="export-menu">
                <button onClick={() => void exportDraft('md')}>Markdown</button>
                <button onClick={() => void exportDraft('txt')}>纯文本</button>
              </div>
            </div>
            <button
              className={`icon-button panel-toggle ${panelOpen ? 'active' : ''}`}
              onClick={() => setPanelOpen((value) => !value)}
              title="证据台"
            >
              <PanelRight size={17} />
            </button>
          </div>
        </div>
      </header>

      <div className={`workspace-body ${panelOpen ? '' : 'panel-closed'}`}>
        <section className="chat-column">
          <div className="chat-scroll">
            {messages.length === 0 ? (
              <div className="chat-empty">
                <div className="chat-empty-icon">
                  <Wand2 size={26} strokeWidth={1.5} />
                </div>
                <span className="mini-label">A QUIET DESK, A CLEAR BRIEF</span>
                <h2>这次，想写一份什么文稿？</h2>
                <p>
                  写下背景、对象和时限。文澜会先确认文种与结构，再从
                  「{tenant?.short_name || '当前空间'}」的素材里找依据，最后逐条校验。
                </p>
                <div className="empty-samples">
                  {(meta?.genres || []).slice(0, 3).map((genre) => (
                    <button
                      key={genre.key}
                      onClick={() =>
                        setForm((current) => ({
                          ...current,
                          genre: genre.key,
                          prompt: genre.sample_prompt,
                        }))
                      }
                    >
                      <span style={{ background: genre.accent }} />
                      {genre.sample_prompt.length > 26
                        ? `${genre.sample_prompt.slice(0, 26)}…`
                        : genre.sample_prompt}
                    </button>
                  ))}
                </div>
              </div>
            ) : (
              <div className="message-list">
                {messages.map((message) =>
                  message.role === 'user' ? (
                    <div className="message user" key={message.id}>
                      <div className="message-meta">
                        <span className="user-avatar">我</span>
                        <span>你</span>
                        <small>{shortDate(message.created_at)}</small>
                      </div>
                      <div className="user-bubble">{message.content}</div>
                    </div>
                  ) : (
                    <div
                      className="message assistant"
                      key={message.id}
                      data-message-id={message.id}
                    >
                      <div className="message-meta">
                        <span className="ai-avatar">
                          <Sparkles size={14} />
                        </span>
                        <span>文澜</span>
                        <small>{shortDate(message.created_at)}</small>
                        {message.meta.genre_label && (
                          <span className="meta-tag">{message.meta.genre_label}</span>
                        )}
                      </div>
                      {message.meta.trace?.length ? (
                        <Pipeline stages={message.meta.trace} compact />
                      ) : null}
                      <div className="assistant-body">
                        <DraftView
                          content={message.content}
                          onCite={(index) => {
                            setSelectedCitation(index)
                            setPanelOpen(true)
                          }}
                        />
                      </div>
                      <div className="message-foot">
                        <button
                          onClick={() => {
                            void navigator.clipboard.writeText(message.content)
                            toast('段落已复制', 'success')
                          }}
                        >
                          <Copy size={13} /> 复制
                        </button>
                        {message.meta.run_id && (
                          <button
                            onClick={() =>
                              void downloadRun(
                                message.meta.run_id!,
                                'md',
                                message.meta.title || activeTitle,
                              ).catch(() => toast('导出失败', 'error'))
                            }
                          >
                            <FileText size={13} /> Markdown
                          </button>
                        )}
                        {message.meta.validation && (
                          <span
                            className={`inline-score ${
                              message.meta.validation.passed ? 'ok' : 'bad'
                            }`}
                          >
                            校验 {message.meta.validation.score} 分
                          </span>
                        )}
                      </div>
                    </div>
                  ),
                )}
                {running && (
                  <div className="message assistant running-message">
                    <div className="message-meta">
                      <span className="ai-avatar">
                        <RefreshCw size={14} className="spin" />
                      </span>
                      <span>文澜</span>
                      <small>正在按三个节点推进</small>
                    </div>
                    <Pipeline stages={stages} />
                  </div>
                )}
              </div>
            )}
            <div ref={bottomRef} />
          </div>

          <div className="chat-composer">
            <Composer
              compact
              value={form}
              onChange={setForm}
              onSubmit={() => void startDraft(form)}
              genres={meta?.genres || []}
              tones={meta?.tones || []}
              lengths={meta?.lengths || []}
              loading={running}
            />
            <p className="composer-disclaimer">
              {meta?.engine.label} · 成稿与校验记录保存在「{tenant?.short_name}」空间，不会跨租户检索
            </p>
          </div>
        </section>

        {panelOpen && (
          <EvidencePanel
            materials={materials}
            validation={validation}
            framework={framework}
            selectedCitation={selectedCitation}
            onSelectCitation={setSelectedCitation}
            initialTab={validation && !materials.length ? 'validation' : 'materials'}
          />
        )}
      </div>
    </div>
  )
}
