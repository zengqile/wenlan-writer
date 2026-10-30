import { Fragment } from 'react'

const HEADING = /^([一二三四五六七八九十]+)、\s*(.+)$/
const SUBHEADING = /^（([一二三四五六七八九十]+)）\s*(.+)$/
const CITATION = /\[(\d+)\]/g

function withCitations(text: string, onCite?: (index: number) => void) {
  const parts: React.ReactNode[] = []
  let last = 0
  let match: RegExpExecArray | null
  CITATION.lastIndex = 0
  while ((match = CITATION.exec(text)) !== null) {
    if (match.index > last) parts.push(text.slice(last, match.index))
    const index = Number(match[1])
    parts.push(
      <button
        key={`${match.index}-${index}`}
        className="citation"
        onClick={() => onCite?.(index)}
        title={`查看第 ${index} 条素材`}
      >
        {index}
      </button>,
    )
    last = match.index + match[0].length
  }
  if (last < text.length) parts.push(text.slice(last))
  return parts.map((part, index) => <Fragment key={index}>{part}</Fragment>)
}

export function DraftView({
  content,
  onCite,
  dense = false,
}: {
  content: string
  onCite?: (index: number) => void
  dense?: boolean
}) {
  const blocks = content.split(/\n{2,}/).filter((block) => block.trim())
  let titleSeen = false
  return (
    <article className={`draft-paper ${dense ? 'dense' : ''}`}>
      {blocks.map((raw, index) => {
        const block = raw.trim()
        const lines = block.split('\n').map((line) => line.trim()).filter(Boolean)
        if (!titleSeen && index === 0) {
          titleSeen = true
          return (
            <h1 key={index} className="draft-title">
              {block}
            </h1>
          )
        }
        if (lines.length === 1) {
          const heading = lines[0].match(HEADING)
          if (heading) {
            return (
              <h2 key={index} className="draft-heading">
                <span>{heading[1]}、</span>
                {heading[2]}
              </h2>
            )
          }
          const sub = lines[0].match(SUBHEADING)
          if (sub) {
            return (
              <h3 key={index} className="draft-subheading">
                （{sub[1]}）{sub[2]}
              </h3>
            )
          }
          if (lines[0].endsWith('：') && lines[0].length < 50) {
            return (
              <p key={index} className="draft-addressee">
                {lines[0]}
              </p>
            )
          }
          if (/^(特此通知|特此报告|妥否，请批示|谢谢大家)/.test(lines[0])) {
            return (
              <p key={index} className="draft-closing">
                {lines[0]}
              </p>
            )
          }
        }
        return (
          <p key={index} className="draft-paragraph">
            {withCitations(block, onCite)}
          </p>
        )
      })}
    </article>
  )
}
