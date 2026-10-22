export function Logo({ compact = false }: { compact?: boolean }) {
  return (
    <div className="brand">
      <span className="brand-mark" aria-hidden="true">
        文
      </span>
      {!compact && (
        <span className="brand-text">
          <strong>文澜</strong>
          <em>WENLAN</em>
        </span>
      )}
    </div>
  )
}
