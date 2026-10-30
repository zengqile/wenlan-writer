import { Check, CircleDashed, Loader2, TriangleAlert } from 'lucide-react'
import type { StageInfo } from '../types'

const labels = [
  { node: 'framework', label: '搭框架', hint: '识别文种 · 生成结构' },
  { node: 'materials', label: '找素材', hint: '混合检索 · 组织初稿' },
  { node: 'validation', label: '做校验', hint: '规则脚本 · 模型自测' },
]

export function defaultStages(): StageInfo[] {
  return labels.map((item, index) => ({
    ...item,
    index: index + 1,
    status: 'pending',
  }))
}

export function Pipeline({
  stages,
  compact = false,
}: {
  stages: StageInfo[]
  compact?: boolean
}) {
  return (
    <div className={`pipeline ${compact ? 'pipeline-compact' : ''}`}>
      {labels.map((item, index) => {
        const stage = stages.find((entry) => entry.node === item.node)
        const status = stage?.status || 'pending'
        return (
          <div key={item.node} className={`pipeline-card status-${status}`}>
            <div className="pipeline-card-head">
              <span className="pipeline-index">0{index + 1}</span>
              <span className={`pipeline-icon ${status}`}>
                {status === 'running' ? (
                  <Loader2 size={14} className="spin" />
                ) : status === 'done' ? (
                  <Check size={14} />
                ) : status === 'warning' ? (
                  <TriangleAlert size={14} />
                ) : (
                  <CircleDashed size={14} />
                )}
              </span>
            </div>
            <strong>{item.label}</strong>
            <span className="pipeline-hint">{item.hint}</span>
            <p className="pipeline-summary">
              {stage?.summary ||
                stage?.message ||
                (status === 'running' ? '处理中…' : '等待上一步')}
            </p>
            {stage?.elapsed_ms ? <span className="pipeline-time">{stage.elapsed_ms} ms</span> : null}
            {index < labels.length - 1 && <i className="pipeline-line" />}
          </div>
        )
      })}
    </div>
  )
}
