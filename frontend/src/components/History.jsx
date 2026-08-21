import { Card } from './UI'

function fmtDt(ts) {
  if (!ts) return '-'
  return new Date(ts).toLocaleString('id-ID')
}

function StatusPill({ status }) {
  const isStd = status === 'STANDAR' || status === 'standar'
  return (
    <span style={{
      background: isStd ? '#dcfce7' : '#fee2e2',
      color: isStd ? '#16a34a' : '#dc2626',
      padding: '2px 8px', borderRadius: 10, fontSize: 11, fontWeight: 700,
    }}>
      {isStd ? 'STANDAR' : 'TIDAK STANDAR'}
    </span>
  )
}

export function PredictionHistory({ data }) {
  return (
    <Card>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 12 }}>
        <div style={{ fontWeight: 700, fontSize: 14 }}>Histori Prediksi LSTM</div>
      </div>
      <div style={{ overflowX: 'auto' }}>
        <table>
          <thead>
            <tr>
              {['Waktu', 'pH Aktual', 'TDS Aktual', 'pH Prediksi', 'TDS Prediksi', 'Model'].map(h => (
                <th key={h} style={{ fontSize: 12, color: '#64748b', fontWeight: 600, paddingBottom: 8 }}>{h}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {(data || []).map(r => (
              <tr key={r.id}>
                <td style={{ fontSize: 12, color: '#64748b' }}>{fmtDt(r.created_at)}</td>
                <td style={{ fontSize: 13, color: '#3b82f6', fontWeight: 600 }}>{r.actual_ph ?? '-'}</td>
                <td style={{ fontSize: 13, color: '#ef4444', fontWeight: 600 }}>{r.actual_tds ?? '-'}</td>
                <td style={{ fontSize: 13, color: '#f59e0b', fontWeight: 700 }}>{r.predicted_ph ?? '-'}</td>
                <td style={{ fontSize: 13, color: '#a855f7', fontWeight: 700 }}>{r.predicted_tds ?? '-'}</td>
                <td style={{ fontSize: 11, color: '#94a3b8' }}>{r.model_version}</td>
              </tr>
            ))}
            {!data?.length && (
              <tr><td colSpan={6} style={{ padding: 20, color: '#94a3b8', textAlign: 'center', fontSize: 13 }}>Belum ada data prediksi</td></tr>
            )}
          </tbody>
        </table>
      </div>
    </Card>
  )
}

export function DosingHistory({ data }) {
  return (
    <Card>
      <div style={{ fontWeight: 700, fontSize: 14, marginBottom: 12 }}>Histori Dosing Simulation</div>
      <div style={{ overflowX: 'auto' }}>
        <table>
          <thead>
            <tr>
              {['Waktu', 'pH Pred', 'TDS Pred', 'Kimia', 'Dosis (mL)', 'Durasi (det)', 'Alasan', 'Status'].map(h => (
                <th key={h} style={{ fontSize: 12, color: '#64748b', fontWeight: 600, paddingBottom: 8 }}>{h}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {(data || []).map(r => (
              <tr key={r.id}>
                <td style={{ fontSize: 12, color: '#64748b' }}>{fmtDt(r.created_at)}</td>
                <td style={{ fontSize: 13, color: '#f59e0b', fontWeight: 600 }}>{r.predicted_ph ?? '-'}</td>
                <td style={{ fontSize: 13, color: '#a855f7', fontWeight: 600 }}>{r.predicted_tds ?? '-'}</td>
                <td style={{ fontSize: 13, fontWeight: 700, color: '#dc2626' }}>{r.chemical}</td>
                <td style={{ fontSize: 13 }}>{r.dose_ml}</td>
                <td style={{ fontSize: 13 }}>{r.duration_sec}</td>
                <td style={{ fontSize: 11, color: '#64748b', maxWidth: 180, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>{r.trigger_reason}</td>
                <td>
                  <span style={{
                    background: r.simulation_status === 'SIMULATED' ? '#fee2e2' : '#dcfce7',
                    color: r.simulation_status === 'SIMULATED' ? '#dc2626' : '#16a34a',
                    padding: '2px 8px', borderRadius: 8, fontSize: 11, fontWeight: 700,
                  }}>{r.simulation_status}</span>
                </td>
              </tr>
            ))}
            {!data?.length && (
              <tr><td colSpan={8} style={{ padding: 20, color: '#94a3b8', textAlign: 'center', fontSize: 13 }}>Belum ada histori dosing</td></tr>
            )}
          </tbody>
        </table>
      </div>
    </Card>
  )
}

export function DosingEventsTable({ data }) {
  return (
    <Card>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 12 }}>
        <div style={{ fontWeight: 700, fontSize: 14 }}>Riwayat 10 Dosing Terakhir</div>
        <div style={{ fontSize: 11, color: '#94a3b8' }}>Event penuangan kimia</div>
      </div>
      <div style={{ overflowX: 'auto' }}>
        <table>
          <thead>
            <tr>
              {['Waktu', 'Kimia', 'Durasi', 'Dose', 'pH', 'TDS'].map(h => (
                <th key={h} style={{ fontSize: 12, color: '#64748b', fontWeight: 600, paddingBottom: 8 }}>{h}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {(data || []).map(r => (
              <tr key={r.id}>
                <td style={{ fontSize: 12, color: '#64748b' }}>{fmtDt(r.created_at)}</td>
                <td style={{ fontSize: 13, fontWeight: 700, color: r.chemical === 'PAC' ? '#2563eb' : '#7c3aed' }}>{r.chemical}</td>
                <td style={{ fontSize: 13 }}>{r.duration_sec} detik</td>
                <td style={{ fontSize: 13 }}>{r.dose_ml} mL</td>
                <td style={{ fontSize: 13, color: '#3b82f6' }}>{r.ph_at_event}</td>
                <td style={{ fontSize: 13, color: '#ef4444' }}>{r.tds_at_event}</td>
              </tr>
            ))}
            {!data?.length && (
              <tr><td colSpan={6} style={{ padding: 20, color: '#94a3b8', textAlign: 'center', fontSize: 13 }}>Belum ada data dosing</td></tr>
            )}
          </tbody>
        </table>
      </div>
    </Card>
  )
}
