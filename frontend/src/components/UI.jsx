// Shared UI primitives - light theme matching Website 1 style

export function Card({ children, style = {} }) {
  return (
    <div style={{
      background: '#fff',
      borderRadius: 10,
      padding: '16px 18px',
      boxShadow: '0 1px 4px rgba(0,0,0,0.08)',
      ...style,
    }}>
      {children}
    </div>
  )
}

export function CardLabel({ children }) {
  return <div style={{ fontSize: 12, color: '#64748b', marginBottom: 4 }}>{children}</div>
}

export function BigValue({ value, unit, color = '#1e293b' }) {
  return (
    <div style={{ display: 'flex', alignItems: 'baseline', gap: 4 }}>
      <span style={{ fontSize: 32, fontWeight: 800, color, lineHeight: 1 }}>{value ?? '-'}</span>
      {unit && <span style={{ fontSize: 13, color: '#94a3b8' }}>{unit}</span>}
    </div>
  )
}

export function Badge({ label, color = 'green' }) {
  const colors = {
    green: { bg: '#dcfce7', text: '#16a34a', border: '#bbf7d0' },
    red: { bg: '#fee2e2', text: '#dc2626', border: '#fecaca' },
    yellow: { bg: '#fef9c3', text: '#ca8a04', border: '#fef08a' },
    gray: { bg: '#f1f5f9', text: '#64748b', border: '#e2e8f0' },
    blue: { bg: '#dbeafe', text: '#2563eb', border: '#bfdbfe' },
  }
  const c = colors[color] || colors.gray
  return (
    <span style={{
      background: c.bg, color: c.text, border: `1px solid ${c.border}`,
      padding: '3px 10px', borderRadius: 20, fontSize: 12, fontWeight: 700,
      display: 'inline-block',
    }}>
      {label}
    </span>
  )
}

export function SectionHeader({ title, subtitle }) {
  return (
    <div style={{ marginBottom: 12 }}>
      <h2 style={{ fontSize: 15, fontWeight: 700, color: '#1e293b' }}>{title}</h2>
      {subtitle && <div style={{ fontSize: 12, color: '#94a3b8' }}>{subtitle}</div>}
    </div>
  )
}

export function Divider() {
  return <div style={{ height: 1, background: '#e2e8f0', margin: '16px 0' }} />
}

export function ErrorAlert({ msg }) {
  if (!msg) return null
  return (
    <div style={{
      background: '#fee2e2', border: '1px solid #fecaca', borderRadius: 8,
      padding: '10px 14px', color: '#dc2626', fontSize: 13, marginBottom: 12,
    }}>
      ⚠ {msg}
    </div>
  )
}

export function InfoRow({ label, value, valueColor }) {
  return (
    <div style={{ display: 'flex', justifyContent: 'space-between', padding: '6px 0', borderBottom: '1px solid #f1f5f9' }}>
      <span style={{ color: '#64748b', fontSize: 13 }}>{label}</span>
      <span style={{ color: valueColor || '#1e293b', fontSize: 13, fontWeight: 600 }}>{value ?? '-'}</span>
    </div>
  )
}
