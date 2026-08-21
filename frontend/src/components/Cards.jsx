import { Card, CardLabel, BigValue, Badge, InfoRow } from './UI'

const PH_MIN = 6.5, PH_MAX = 8.5, TDS_MAX = 500

function phBadgeColor(v) {
  if (v == null) return 'gray'
  return v >= PH_MIN && v <= PH_MAX ? 'green' : 'red'
}
function tdsBadgeColor(v) {
  if (v == null) return 'gray'
  return v <= TDS_MAX ? 'green' : 'red'
}
function phValueColor(v) {
  if (v == null) return '#1e293b'
  return v >= PH_MIN && v <= PH_MAX ? '#16a34a' : '#dc2626'
}
function tdsValueColor(v) {
  if (v == null) return '#1e293b'
  return v <= TDS_MAX ? '#16a34a' : '#dc2626'
}

// ── Top metric cards (like Website 1) ────────────────────────
export function MetricCard({ label, value, unit, sub, color }) {
  return (
    <Card>
      <CardLabel>{label}</CardLabel>
      <BigValue value={value} unit={unit} color={color || '#1e293b'} />
      {sub && <div style={{ fontSize: 11, color: '#94a3b8', marginTop: 4 }}>{sub}</div>}
    </Card>
  )
}

export function WaterStatusCard({ data, style }) {
  if (!data) return (
    <Card style={style}>
      <CardLabel>Status Air</CardLabel>
      <div style={{ color: '#94a3b8', fontSize: 13 }}>Memuat...</div>
    </Card>
  )

  const q = data.current_quality
  const isStd = q?.is_standard

  return (
    <Card style={style}>
      <CardLabel>Status Air</CardLabel>
      <div style={{ marginBottom: 6 }}>
        <span style={{
          fontSize: 20, fontWeight: 800,
          color: isStd === true ? '#16a34a' : isStd === false ? '#dc2626' : '#94a3b8',
        }}>
          {isStd === true ? 'STANDAR' : isStd === false ? 'TIDAK STANDAR' : 'SENSOR ERROR'}
        </span>
      </div>
      <div style={{ fontSize: 11, color: '#94a3b8' }}>Standar: pH 6.5–8.5 | TDS ≤ 500 mg/L</div>
      <div style={{ fontSize: 11, color: '#94a3b8', marginTop: 2 }}>
        Update: {data.created_at ? new Date(data.created_at).toLocaleString('id-ID') : '-'}
      </div>
    </Card>
  )
}

// ── Summary cards (dosing counts) ────────────────────────────
export function SummaryCard({ label, value, sub, accent = '#2563eb', minHeight }) {
  return (
    <Card style={minHeight ? { minHeight } : undefined}>
      <CardLabel>{label}</CardLabel>
      <BigValue value={value} color={accent} />
      {sub && <div style={{ fontSize: 11, color: '#94a3b8', marginTop: 4 }}>{sub}</div>}
    </Card>
  )
}

// ── LSTM Prediction Card ──────────────────────────────────────
export function PredictionCard({ pred }) {
  if (!pred) return (
    <Card>
      <CardLabel>Prediksi LSTM</CardLabel>
      <div style={{ color: '#94a3b8', fontSize: 13 }}>Memuat...</div>
    </Card>
  )

  const isTrained = pred.model_ready && pred.prediction_available
  const isStd = isTrained ? pred.quality?.is_standard : null
  const accent = isTrained ? (isStd ? '#16a34a' : '#dc2626') : '#94a3b8'
  const version = pred.model_version || (isTrained ? 'LSTM-v1' : 'NOT TRAINED')

  return (
    <Card style={{ borderLeft: `4px solid ${accent}` }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', marginBottom: 12 }}>
        <CardLabel>Prediksi LSTM (FORECAST)</CardLabel>
        <Badge
          label={isTrained ? (isStd ? 'PREDICTED STANDARD' : 'PREDICTED VIOLATION') : 'NOT TRAINED / N/A'}
          color={isTrained ? (isStd ? 'green' : 'red') : 'gray'}
        />
      </div>
      <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 12, marginBottom: 10 }}>
        <div>
          <div style={{ fontSize: 11, color: '#64748b', marginBottom: 2 }}>Prediksi pH</div>
          <BigValue value={pred.predicted_ph != null ? pred.predicted_ph : '-'} color={phValueColor(pred.predicted_ph)} />
          <div style={{ fontSize: 10, color: '#94a3b8' }}>Aktual: {pred.actual_ph != null ? pred.actual_ph : '-'}</div>
        </div>
        <div>
          <div style={{ fontSize: 11, color: '#64748b', marginBottom: 2 }}>Prediksi TDS</div>
          <BigValue value={pred.predicted_tds != null ? pred.predicted_tds : '-'} unit="mg/L" color={tdsValueColor(pred.predicted_tds)} />
          <div style={{ fontSize: 10, color: '#94a3b8' }}>Aktual: {pred.actual_tds != null ? pred.actual_tds : '-'}</div>
        </div>
      </div>
      <div style={{ fontSize: 11, color: '#94a3b8', display: 'flex', justifyContent: 'space-between' }}>
        <span>Status Model: {isTrained ? `${version} (READY)` : 'NOT TRAINED / N/A'}</span>
        <span>{pred.predicted_at ? new Date(pred.predicted_at).toLocaleTimeString('id-ID') : ''}</span>
      </div>
    </Card>
  )
}

// ── Dosing Simulation Card ────────────────────────────────────
export function DosingSimCard({ pred, latest }) {
  const actualPh = latest?.ph != null ? parseFloat(latest.ph) : null
  const actualTds = latest?.tds != null ? parseFloat(latest.tds) : null
  
  const actualBad = actualPh != null && actualTds != null && (actualPh < PH_MIN || actualPh > PH_MAX || actualTds > TDS_MAX)
  const predBad = pred?.prediction_available && pred?.quality?.is_standard === false
  const required = pred?.dosing_required || actualBad || predBad
  const sims = pred?.dosing_simulations || []

  let status = "NO DOSING"
  let statusColor = "green"
  if (required) {
    const pumpActive = latest?.pac_pump_status === 1 || latest?.kaporit_pump_status === 1
    status = pumpActive ? "DOSING SIMULATED" : "DOSING REQUIRED"
    statusColor = pumpActive ? "yellow" : "red"
  }

  return (
    <Card style={{ borderLeft: `4px solid ${status === 'NO DOSING' ? '#16a34a' : status === 'DOSING SIMULATED' ? '#f59e0b' : '#dc2626'}` }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 16 }}>
        <CardLabel>AUTOMATIC DOSING</CardLabel>
        <Badge
          label={status}
          color={statusColor}
        />
      </div>

      {status === "NO DOSING" ? (
        <div style={{ fontSize: 13, color: '#64748b', margin: '20px 0', textAlign: 'center' }}>
          ✅ Kualitas air dalam batas standar. Tidak ada aktivitas dosing.
        </div>
      ) : (
        <div>
          {sims.length > 0 ? (
            sims.map((s, i) => {
              let trigger = "ACTUAL SENSOR"
              let reason = s.trigger_reason || "Water quality out of standard"
              if (s.trigger_reason && s.trigger_reason.startsWith("[")) {
                const parts = s.trigger_reason.split("]")
                trigger = parts[0].slice(1)
                reason = parts.slice(1).join("]").trim()
              }
              return (
                <div key={i} style={{
                  background: '#f8fafc', borderRadius: 8, padding: '12px 14px',
                  marginBottom: 10, border: '1px solid #e2e8f0',
                }}>
                  <div style={{ fontWeight: 800, color: '#1e3a8a', fontSize: 13, marginBottom: 8, display: 'flex', justifyContent: 'space-between' }}>
                    <span>🧪 Kimia: {s.chemical}</span>
                    <span style={{ color: '#64748b', fontSize: 11, fontWeight: 500 }}>Trigger: {trigger}</span>
                  </div>
                  
                  <div style={{ fontSize: 12, color: '#334155', marginBottom: 8 }}>
                    <b>Penyebab:</b> {reason}
                  </div>

                  <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr 1fr', gap: 8, background: '#fff', padding: '8px 10px', borderRadius: 6, border: '1px solid #f1f5f9' }}>
                    <div>
                      <div style={{ fontSize: 9, color: '#94a3b8', textTransform: 'uppercase' }}>Dosis Simulasi</div>
                      <div style={{ fontWeight: 700, fontSize: 13, color: '#0f172a' }}>{s.dose_ml} mL</div>
                    </div>
                    <div>
                      <div style={{ fontSize: 9, color: '#94a3b8', textTransform: 'uppercase' }}>Durasi</div>
                      <div style={{ fontWeight: 700, fontSize: 13, color: '#0f172a' }}>{s.duration_sec} det</div>
                    </div>
                    <div>
                      <div style={{ fontSize: 9, color: '#94a3b8', textTransform: 'uppercase' }}>Konsentrasi</div>
                      <div style={{ fontWeight: 700, fontSize: 13, color: '#0f172a' }}>{s.dose_mg_l} mg/L</div>
                    </div>
                  </div>
                </div>
              )
            })
          ) : (
            <div style={{
              background: '#f8fafc', borderRadius: 8, padding: '12px 14px',
              border: '1px solid #e2e8f0',
            }}>
              <div style={{ fontWeight: 800, color: '#1e3a8a', fontSize: 13, marginBottom: 8 }}>
                🧪 Kimia: PAC / KAPORIT
              </div>
              <div style={{ fontSize: 12, color: '#334155', marginBottom: 4 }}>
                <b>Penyebab:</b> Kualitas air aktual melebihi batas standar.
              </div>
              <div style={{ fontSize: 12, color: '#64748b' }}>
                <b>Trigger:</b> ACTUAL SENSOR (LSTM non-blocking)
              </div>
            </div>
          )}
        </div>
      )}

      <div style={{
        marginTop: 14, padding: '6px 10px', background: '#f8fafc',
        borderRadius: 6, fontSize: 10, color: '#94a3b8', textAlign: 'center',
        border: '1px dashed #cbd5e1', fontWeight: 600
      }}>
        SIMULATION ONLY — NO REAL HARDWARE CONTROL
      </div>
    </Card>
  )
}

// ── Sensor Detail Table (like Website 1 bottom-left) ─────────
export function SensorDetailCard({ data }) {
  if (!data) return null
  return (
    <Card>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 10 }}>
        <div style={{ fontWeight: 700, fontSize: 14 }}>Data Sensor Terakhir</div>
        <div style={{ fontSize: 11, color: '#94a3b8' }}>Pembacaan terakhir dari ESP32</div>
      </div>
      <InfoRow label="Device ID" value={data.device_id} />
      <InfoRow label="pH" value={data.ph} valueColor={phValueColor(data.ph ? parseFloat(data.ph) : null)} />
      <InfoRow label="TDS" value={data.tds ? `${data.tds} ppm` : '-'} valueColor={tdsValueColor(data.tds ? parseFloat(data.tds) : null)} />
      <InfoRow label="Suhu" value={data.temperature ? `${data.temperature} °C` : '-'} />
      <InfoRow label="Turbidity" value={data.turbidity ? `${data.turbidity} NTU` : '-'} />
      <InfoRow label="Jarak Sensor" value={data.distance_cm ? `${data.distance_cm} cm` : '-'} />
      <InfoRow label="Ketinggian Air" value={data.water_level_cm ? `${data.water_level_cm} cm` : '-'} />
      <InfoRow label="Volume Air" value={data.water_volume_liter ? `${data.water_volume_liter} Liter` : '-'} />
      <InfoRow label="Pompa PAC" value={data.pac_pump_status ? 'ON' : 'OFF'} valueColor={data.pac_pump_status ? '#16a34a' : '#64748b'} />
      <InfoRow label="Pompa Kaporit" value={data.kaporit_pump_status ? 'ON' : 'OFF'} valueColor={data.kaporit_pump_status ? '#16a34a' : '#64748b'} />
      <InfoRow label="Durasi PAC" value={data.pac_pump_duration_sec ? `${data.pac_pump_duration_sec} detik` : '0.0 detik'} />
      <InfoRow label="Durasi Kaporit" value={data.kaporit_pump_duration_sec ? `${data.kaporit_pump_duration_sec} detik` : '0.0 detik'} />
    </Card>
  )
}
