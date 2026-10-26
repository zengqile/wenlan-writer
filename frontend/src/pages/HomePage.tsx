import { useEffect, useMemo, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import {
  ArrowRight,
  BookOpen,
  Check,
  FileText,
  Layers3,
  Library,
  Search,
  ShieldCheck,
  Sparkles,
} from 'lucide-react'
import { Composer, GenreTabs, type ComposerValue } from '../components/Composer'
import { useApp } from '../context/AppContext'
import type { Genre } from '../types'

const templateSpecs: { genre: string; title: string; desc: string; prompt: string }[] = [
  {
    genre: 'notice',
    title: '会议通知',
    desc: '明确时间、对象、议程与要求',
    prompt: '召开全区数字政务改革推进会，部署窗口整合、数据共享和“人工智能+政务”场景建设',
  },
  {
    genre: 'summary',
    title: '年度总结',
    desc: '复盘工作、提炼亮点与不足',
    prompt: '2026年度数字政府建设工作总结，包含平台整合、数据治理、场景创新和下一步计划',
  },
  {
    genre: 'speech',
    title: '领导讲话',
    desc: '有对象感、有节奏的会议发言',
    prompt: '在全区人工智能产业推进会上的讲话，强调算力、场景与人才三件事',
  },
  {
    genre: 'plan',
    title: '专项方案',
    desc: '目标、任务、步骤与保障',
    prompt: '中小学人工智能教育试点工作方案，覆盖课程、师资、平台与评价',
  },
  {
    genre: 'research',
    title: '调研报告',
    desc: '从现状到问题，再到可落地建议',
    prompt: '社区养老服务设施布局与供需匹配调研，覆盖9个街道和23个社区',
  },
  {
    genre: 'press',
    title: '新闻通稿',
    desc: '导语先声夺人，用事实说话',
    prompt: '北辰区“一网通办”3.0上线，企业开办实现半日办结',
  },
]

function PaperIcon({ color }: { color: string }) {
  return (
    <span className="paper-icon" style={{ background: `${color}16`, color }}>
      <FileText size={20} strokeWidth={1.7} />
      <i style={{ background: color }} />
    </span>
  )
}

export function HomePage() {
  const { meta, overview, tenant, loading } = useApp()
  const navigate = useNavigate()
  const [form, setForm] = useState<ComposerValue>({
    prompt: '',
    genre: 'notice',
    tone: '庄重规范',
    length: 1200,
    useMaterials: true,
  })

  useEffect(() => {
    if (meta && !meta.genres.some((genre) => genre.key === form.genre)) {
      setForm((current) => ({ ...current, genre: meta.genres[0]?.key || 'notice' }))
    }
  }, [meta, form.genre])

  const activeGenre = useMemo<Genre | undefined>(
    () => meta?.genres.find((genre) => genre.key === form.genre),
    [meta, form.genre],
  )

  const submit = () => {
    if (!form.prompt.trim()) return
    navigate('/write', {
      state: { autostart: true, options: form },
    })
  }

  const pickTemplate = (spec: (typeof templateSpecs)[number]) => {
    setForm((current) => ({
      ...current,
      genre: spec.genre,
      prompt: spec.prompt,
      length: spec.genre === 'speech' ? 1800 : spec.genre === 'plan' ? 1800 : 1200,
    }))
    window.scrollTo({ top: 0, behavior: 'smooth' })
    window.setTimeout(() => {
      document.querySelector<HTMLTextAreaElement>('.composer textarea')?.focus()
    }, 220)
  }

  return (
    <div className="home-wrap">
      <div className="home-grid">
        <section className="home-main">
          <div className="hero">
            <div className="eyebrow">
              <span className="eyebrow-line" />
              {tenant?.short_name || '北辰政务'} · 智能写作工作台
            </div>
            <h1>
              把一个题目，
              <br />
              写成<em>可以交付</em>的文稿。
            </h1>
            <p className="hero-sub">
              先搭框架，再找素材，最后逐条校验。每一次写作都留下结构、引用与规则记录，
              <br className="wide-only" />
              不是一段无法核对的生成文本。
            </p>
          </div>

          <div className="composer-block">
            {meta && (
              <GenreTabs
                genres={meta.genres}
                value={form.genre}
                onChange={(genre) => setForm((current) => ({ ...current, genre }))}
              />
            )}
            <Composer
              value={form}
              onChange={setForm}
              onSubmit={submit}
              genres={meta?.genres || []}
              tones={meta?.tones || []}
              lengths={meta?.lengths || []}
              autoFocus
            />
            <div className="prompt-row">
              <span>试试</span>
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
                  {genre.sample_prompt.length > 32
                    ? `${genre.sample_prompt.slice(0, 32)}…`
                    : genre.sample_prompt}
                </button>
              ))}
            </div>
          </div>

          <div className="pipeline-strip">
            {[
              {
                no: '01',
                title: '搭框架',
                caption: '文种识别',
                desc: '按通知、报告、讲话等 8 类文种，生成可执行的一级结构。',
                icon: Layers3,
              },
              {
                no: '02',
                title: '找素材',
                caption: 'RAG + 关键词',
                desc: 'BM25 与向量混合召回，逐段引用当前空间的真实材料。',
                icon: Search,
              },
              {
                no: '03',
                title: '做校验',
                caption: '脚本 + 模型自测',
                desc: '结构、篇幅、引用、语体逐条检查，模型复述规则并评分。',
                icon: ShieldCheck,
              },
            ].map((step, index) => (
              <div className="pipeline-step" key={step.no}>
                <div className="pipeline-step-head">
                  <span className="step-no">{step.no}</span>
                  <step.icon size={17} strokeWidth={1.7} />
                </div>
                <div className="pipeline-step-title">
                  {step.title}
                  <small>{step.caption}</small>
                </div>
                <p>{step.desc}</p>
                {index < 2 && <span className="pipeline-connector" />}
              </div>
            ))}
          </div>

          <section className="templates-section">
            <div className="section-heading">
              <div>
                <span className="section-kicker">START FROM A SHAPE</span>
                <h2>从一种成熟的文稿开始</h2>
              </div>
              <button className="text-button" onClick={() => navigate('/library')}>
                查看素材库 <ArrowRight size={14} />
              </button>
            </div>
            <div className="template-grid">
              {templateSpecs.map((spec) => {
                const genre = meta?.genres.find((item) => item.key === spec.genre)
                return (
                  <button key={spec.title} className="template-card" onClick={() => pickTemplate(spec)}>
                    <div className="template-card-top">
                      <PaperIcon color={genre?.accent || '#0f6b5c'} />
                      <span className="template-tag">{genre?.label || spec.genre}</span>
                    </div>
                    <strong>{spec.title}</strong>
                    <p>{spec.desc}</p>
                    <span className="template-go">
                      使用模板 <ArrowRight size={13} />
                    </span>
                  </button>
                )
              })}
            </div>
          </section>
        </section>

        <aside className="home-aside">
          <div className="aside-card workspace-card">
            <div className="aside-card-head">
              <span>当前写作空间</span>
              <span className="status-dot" />
            </div>
            <div className="workspace-name">
              <span
                className="workspace-mark"
                style={{ background: tenant?.accent || '#0f6b5c' }}
              >
                {tenant?.short_name?.slice(0, 1) || '文'}
              </span>
              <div>
                <strong>{tenant?.name || '北辰区数字政务中心'}</strong>
                <small>{tenant?.description || '政务服务与数字改革'}</small>
              </div>
            </div>
            <div className="stat-grid">
              <div>
                <strong>{overview?.stats.documents ?? '—'}</strong>
                <span>素材</span>
              </div>
              <div>
                <strong>{overview?.stats.chunks ?? '—'}</strong>
                <span>片段</span>
              </div>
              <div>
                <strong>{overview?.stats.completed_runs ?? '—'}</strong>
                <span>成稿</span>
              </div>
            </div>
            <button className="aside-link" onClick={() => navigate('/library')}>
              <Library size={14} /> 管理这个空间的素材
              <ArrowRight size={13} />
            </button>
          </div>

          <div className="aside-card">
            <div className="aside-card-head">
              <span>最近写作</span>
              <BookOpen size={14} />
            </div>
            <div className="aside-recent">
              {(overview?.conversations || []).slice(0, 4).map((item) => (
                <button
                  key={item.id}
                  onClick={() => navigate(`/write/${item.id}`)}
                  className="aside-recent-item"
                >
                  <span className="recent-chip">{item.genre.slice(0, 1).toUpperCase()}</span>
                  <span>
                    <strong>{item.title}</strong>
                    <small>
                      {new Date(item.updated_at).toLocaleDateString('zh-CN', {
                        month: 'short',
                        day: 'numeric',
                      })}
                      {item.message_count ? ` · ${item.message_count} 条` : ''}
                    </small>
                  </span>
                </button>
              ))}
              {!overview?.conversations.length && (
                <p className="aside-empty">还没有写作记录。你的第一篇文稿会出现在这里。</p>
              )}
            </div>
            <button className="aside-link" onClick={() => navigate('/history')}>
              查看全部历史 <ArrowRight size={13} />
            </button>
          </div>

          <div className="aside-note">
            <div className="aside-note-head">
              <ShieldCheck size={16} />
              <strong>每一稿都可核对</strong>
            </div>
            <ul>
              <li>
                <Check size={12} /> 数据按租户隔离，检索只在本空间进行
              </li>
              <li>
                <Check size={12} /> 引用编号可回到原始素材
              </li>
              <li>
                <Check size={12} /> 校验结果与成稿一并留存
              </li>
            </ul>
          </div>

          {loading && <div className="aside-skeleton" />}
        </aside>
      </div>

      <footer className="home-footer">
        <span>文澜 WenLan · LangGraph × FastAPI × React</span>
        <span>
          <Sparkles size={12} /> {activeGenre?.description || '把写作过程变成可检查的流程。'}
        </span>
      </footer>
    </div>
  )
}
