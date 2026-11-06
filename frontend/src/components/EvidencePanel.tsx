import { useEffect, useState } from 'react'
import {
  BookOpen,
  Check,
  ChevronRight,
  CircleAlert,
  FileCheck2,
  FlaskConical,
  X,
} from 'lucide-react'
import type { Framework, Material, Validation } from '../types'

type Tab = 'materials' | 'validation'

export function EvidencePanel({
  materials,
  validation,
  framework,
  initialTab = 'materials',
  selectedCitation,
  onSelectCitation,
}: {
  materials: Material[]
  validation: Validation | null
  framework: Framework | null
  initialTab?: Tab
  selectedCitation?: number | null
  onSelectCitation?: (index: number) => void
}) {
  const [tab, setTab] = useState<Tab>(initialTab)

  useEffect(() => {
    if (initialTab === 'validation' && validation) setTab('validation')
  }, [initialTab, validation])

  useEffect(() => {
    if (!selectedCitation) return
    setTab('materials')
    const element = document.querySelector(`[data-cite="${selectedCitation}"]`)
    element?.scrollIntoView({ behavior: 'smooth', block: 'center' })
  }, [selectedCitation])

  const passed = validation?.checks.filter((check) => check.passed).length || 0
  const total = validation?.checks.length || 0

  return (
    <aside className="evidence-panel">
      <div className="evidence-tabs">
        <button className={tab === 'materials' ? 'active' : ''} onClick={() => setTab('materials')}>
          素材 <span>{materials.length}</span>
        </button>
        <button className={tab === 'validation' ? 'active' : ''} onClick={() => setTab('validation')}>
          校验 <span>{validation ? `${passed}/${total}` : '—'}</span>
        </button>
      </div>

      {tab === 'materials' ? (
        <div className="evidence-body">
          {materials.length === 0 ? (
            <div className="evidence-empty">
              <BookOpen size={26} strokeWidth={1.4} />
              <strong>还没有引用素材</strong>
              <p>开启「引用素材」后，系统会在当前写作空间做关键词与向量混合检索。</p>
            </div>
          ) : (
            <>
              <div className="evidence-intro">
                <span className="mini-label">RETRIEVED CONTEXT</span>
                <p>
                  命中 {materials.length} 个片段，按段落分配。点击角标或卡片查看出处。
                </p>
              </div>
              <div className="material-list">
                {materials.map((material) => (
                  <button
                    key={material.id}
                    data-cite={material.citation}
                    className={`material-card ${
                      selectedCitation === material.citation ? 'selected' : ''
                    }`}
                    onClick={() => onSelectCitation?.(material.citation)}
                  >
                    <div className="material-head">
                      <span className="cite-badge">{material.citation}</span>
                      <strong>{material.title}</strong>
                      <span className="score">{Math.round(material.score * 100)}%</span>
                    </div>
                    <p>{material.snippet}</p>
                    <div className="material-foot">
                      <span>{material.keywords.slice(0, 3).join(' · ')}</span>
                      <ChevronRight size={13} />
                    </div>
                  </button>
                ))}
              </div>
            </>
          )}
          {framework && (
            <div className="retrieval-note">
              <FlaskConical size={14} />
              <span>
                混合检索：BM25 {framework.engine === 'model' ? '+ 语义向量' : '+ 字符向量'}；结果按租户隔离。
              </span>
            </div>
          )}
        </div>
      ) : (
        <div className="evidence-body">
          {!validation ? (
            <div className="evidence-empty">
              <FileCheck2 size={26} strokeWidth={1.4} />
              <strong>校验尚未开始</strong>
              <p>成稿后会运行 Python 规则脚本，并让模型逐条复述规则、给出自测结论。</p>
            </div>
          ) : (
            <>
              <div className={`score-card ${validation.passed ? 'pass' : 'fail'}`}>
                <div
                  className="score-ring"
                  style={{
                    background: `conic-gradient(${
                      validation.passed ? '#0f6b5c' : '#b45309'
                    } ${validation.score * 3.6}deg, #e9e4d9 0deg)`,
                  }}
                >
                  <div>
                    <strong>{validation.score}</strong>
                    <span>综合分</span>
                  </div>
                </div>
                <div className="score-copy">
                  <span className="mini-label">RULE SELF-TEST</span>
                  <strong>{validation.passed ? '可以进入人工定稿' : '建议先处理校验问题'}</strong>
                  <p>{validation.summary}</p>
                  <small>
                    脚本 {validation.deterministic_score} 分 · 模型自测 {validation.judge_score} 分
                  </small>
                </div>
              </div>

              <div className="check-metrics">
                <div>
                  <strong>{validation.metrics.char_count}</strong>
                  <span>字数</span>
                </div>
                <div>
                  <strong>{validation.metrics.citations}</strong>
                  <span>引用</span>
                </div>
                <div>
                  <strong>
                    {passed}/{total}
                  </strong>
                  <span>规则通过</span>
                </div>
              </div>

              {validation.repair_note && (
                <div className="repair-note">
                  <CircleAlert size={14} />
                  已自动处理：{validation.repair_note}
                </div>
              )}

              <div className="check-list">
                {validation.checks.map((check) => (
                  <div key={check.id} className={`check-row ${check.passed ? 'ok' : 'bad'}`}>
                    <span className="check-icon">
                      {check.passed ? <Check size={12} /> : <X size={12} />}
                    </span>
                    <div>
                      <strong>{check.label}</strong>
                      <p>{check.detail}</p>
                    </div>
                  </div>
                ))}
              </div>

              {validation.rule_checks.length > 0 && (
                <div className="rule-self-test">
                  <div className="rule-self-test-head">
                    <span className="mini-label">模型规则自测</span>
                    <em>{validation.judge.engine === 'model' ? 'MODEL' : 'LOCAL'}</em>
                  </div>
                  {validation.rule_checks.slice(0, 6).map((check) => (
                    <div key={check.rule_id} className="rule-chip-row">
                      <span className={check.passed ? 'rule-dot ok' : 'rule-dot bad'} />
                      <strong>{check.rule_id}</strong>
                      <span>{check.reason}</span>
                    </div>
                  ))}
                </div>
              )}

              {validation.suggestions.length > 0 && (
                <div className="suggestions">
                  <span className="mini-label">继续打磨</span>
                  {validation.suggestions.map((suggestion, index) => (
                    <p key={index}>{suggestion}</p>
                  ))}
                </div>
              )}
            </>
          )}
        </div>
      )}
    </aside>
  )
}
