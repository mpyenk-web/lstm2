import { useState, useEffect } from 'react'

export function NotificationPanel({ notifications }) {
  const [dismissed, setDismissed] = useState(new Set())

  const active = (notifications || []).filter(n => !dismissed.has(n.id))
  if (!active.length) return null

  return (
    <div style={{ marginBottom: 16 }}>
      {active.slice(0, 5).map(n => {
        const isNormal = n.type === 'NORMAL'
        return (
          <div key={n.id} style={{
            background: isNormal ? '#f0fdf4' : '#fffbeb',
            border: isNormal ? '1px solid #bbf7d0' : '1px solid #fcd34d',
            borderRadius: 8, padding: '12px 16px', marginBottom: 8,
            display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start',
            boxShadow: '0 1px 3px rgba(0,0,0,0.05)',
            transition: 'all 0.2s ease-in-out'
          }}>
            <div>
              <div style={{ fontWeight: 700, fontSize: 13, color: isNormal ? '#166534' : '#92400e', marginBottom: 4 }}>
                {n.title}
              </div>
              <div style={{ fontSize: 13, color: isNormal ? '#1f2937' : '#78350f' }}>{n.message}</div>
              {!isNormal && (
                <>
                  <div style={{ fontSize: 12, color: '#b45309', marginTop: 6 }}>
                    {n.predicted_ph != null ? (
                      <>pH Prediksi: <b>{n.predicted_ph}</b> &nbsp;|&nbsp; TDS Prediksi: <b>{n.predicted_tds} ppm</b> &nbsp;|&nbsp; </>
                    ) : null}
                    Kimia: <b>{n.chemical}</b>
                  </div>
                  <div style={{ fontSize: 11, color: '#d97706', marginTop: 3 }}>{n.trigger_reason}</div>
                </>
              )}
            </div>
            <button
              onClick={() => setDismissed(prev => new Set([...prev, n.id]))}
              style={{
                background: 'none', border: 'none',
                color: isNormal ? '#166534' : '#d97706',
                cursor: 'pointer', fontSize: 20, padding: '0 4px',
                lineHeight: 1, fontWeight: 'bold'
              }}
            >×</button>
          </div>
        )
      })}
    </div>
  )
}
