import { useRef } from 'react'
import type { Genre } from '../types'

export function GenreTabs({
  genres,
  value,
  onChange,
  compact = false,
}: {
  genres: Genre[]
  value: string
  onChange: (key: string) => void
  compact?: boolean
}) {
  if (compact) return null
  return (
    <div className="genre-tabs" role="tablist" aria-label="选择文种">
      {genres.map((genre) => (
        <button
          key={genre.key}
          role="tab"
          aria-selected={value === genre.key}
          className={`genre-tab ${value === genre.key ? 'active' : ''}`}
          onClick={() => onChange(genre.key)}
          title={genre.description}
        >
          <span className="genre-dot" style={{ background: genre.accent }} />
          {genre.label}
        </button>
      ))}
    </div>
  )
}

export type ComposerValue = {
  prompt: string
  genre: string
  tone: string
  length: number
  useMaterials: boolean
}

export function Composer({
  value,
  onChange,
  onSubmit,
  genres,
  tones,
  lengths,
  loading = false,
  autoFocus = false,
  compact = false,
}: {
  value: ComposerValue
  onChange: (value: ComposerValue) => void
  onSubmit: () => void
  genres: Genre[]
  tones: { value: string; label: string; hint: string }[]
  lengths: { value: number; label: string; hint: string }[]
  loading?: boolean
  autoFocus?: boolean
  compact?: boolean
}) {
  const textarea = useRef<HTMLTextAreaElement>(null)
  const selected = genres.find((genre) => genre.key === value.genre)

  const submit = () => {
    if (!loading && value.prompt.trim().length >= 4) onSubmit()
  }

  return (
    <section className={`composer ${compact ? 'composer-compact' : ''}`}>
      {!compact && (
        <div className="composer-topline">
          <span className="composer-kind">
            <i style={{ background: selected?.accent || '#0f6b5c' }} />
            {selected?.label || '智能识别'}写作
          </span>
          <span className="composer-hint">描述背景、对象和时限，框架会更准</span>
        </div>
      )}
      <textarea
        ref={textarea}
        value={value.prompt}
        autoFocus={autoFocus}
        placeholder="写下这次要写什么。例如：推进政务服务“一网通办”提质增效，2027 年一季度前完成窗口整合与数据共享……"
        rows={compact ? 3 : 5}
        onChange={(event) => onChange({ ...value, prompt: event.target.value })}
        onInput={(event) => {
          const element = event.currentTarget
          element.style.height = 'auto'
          element.style.height = `${Math.min(element.scrollHeight, 220)}px`
        }}
        onKeyDown={(event) => {
          if ((event.metaKey || event.ctrlKey) && event.key === 'Enter') {
            event.preventDefault()
            submit()
          }
        }}
      />
      <div className="composer-bottom">
        <div className="composer-options">
          <label className="mini-field">
            <span>语气</span>
            <select
              value={value.tone}
              onChange={(event) => onChange({ ...value, tone: event.target.value })}
            >
              {tones.map((tone) => (
                <option key={tone.value} value={tone.value}>
                  {tone.label}
                </option>
              ))}
            </select>
          </label>
          <label className="mini-field">
            <span>篇幅</span>
            <select
              value={value.length}
              onChange={(event) =>
                onChange({ ...value, length: Number(event.target.value) })
              }
            >
              {lengths.map((length) => (
                <option key={length.value} value={length.value}>
                  {length.label}
                </option>
              ))}
            </select>
          </label>
          <button
            type="button"
            className={`material-toggle ${value.useMaterials ? 'on' : ''}`}
            onClick={() => onChange({ ...value, useMaterials: !value.useMaterials })}
            title="检索当前写作空间的素材，并在成稿中标注引用"
          >
            <span className="toggle-track">
              <span className="toggle-thumb" />
            </span>
            引用素材
          </button>
        </div>
        <div className="composer-submit">
          <span className="key-hint">⌘ ↵</span>
          <button
            className="send-button"
            onClick={submit}
            disabled={loading || value.prompt.trim().length < 4}
            aria-label="开始写作"
          >
            {loading ? <span className="spinner" /> : <span className="send-arrow">↑</span>}
          </button>
        </div>
      </div>
    </section>
  )
}
