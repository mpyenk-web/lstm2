import { useCallback, useState, useEffect, useRef } from 'react'
import { usePolling } from './hooks/usePolling'
import {
  getLatest, getHistory, getLstmPredict, getDosingHistory,
  getPredictionsHistory, getNotifications, getStatus,
  getDosingEvents, getSummary, postLstmTrain,
} from './api'
import {
  MetricCard, WaterStatusCard, SummaryCard,
  PredictionCard, DosingSimCard, SensorDetailCard,
} from './components/Cards'
import { PhTdsChart, PhChart, TdsChart } from './components/Charts'
import { PredictionHistory, DosingHistory, DosingEventsTable } from './components/History'
import { NotificationPanel } from './components/NotificationPanel'
import { ErrorAlert, Card, InfoRow, Badge, CardLabel, BigValue } from './components/UI'

function formatAgo(seconds) {
  if (seconds == null || seconds < 0) return '-';
  if (seconds < 60) return `${seconds}s ago`;
  const m = Math.floor(seconds / 60);
  if (m < 60) return `${m}m ago`;
  const h = Math.floor(m / 60);
  const remM = m % 60;
  return `${h}h ${remM}m ago`;
}
import './App.css'

const PH_MIN = 6.5
const PH_MAX = 8.5
const TDS_MAX = 500

function phValueColor(v) {
  if (v == null) return '#1e293b'
  const val = parseFloat(v)
  return val >= PH_MIN && val <= PH_MAX ? '#16a34a' : '#dc2626'
}

function tdsValueColor(v) {
  if (v == null) return '#1e293b'
  const val = parseFloat(v)
  return val <= TDS_MAX ? '#16a34a' : '#dc2626'
}

export default function App() {
  const [toastQueue, setToastQueue] = useState([])   // antrian notif belum tampil
  const [currentToast, setCurrentToast] = useState(null) // { ...n, exiting }
  const [activeTab, setActiveTab] = useState('dashboard')
  const seenNotificationIds = useRef(new Set())
  const toastTimerRef = useRef(null)

  // Configure faster polling intervals for simulation responsiveness (2-3 seconds)
  const { data: latest, error: latestErr } = usePolling(useCallback(getLatest, []), 2000)
  const { data: history } = usePolling(useCallback(getHistory, []), 3000)
  const { data: prediction } = usePolling(useCallback(getLstmPredict, []), 2000)
  const { data: dosingHist } = usePolling(useCallback(getDosingHistory, []), 2000)
  const { data: predHist } = usePolling(useCallback(getPredictionsHistory, []), 3000)
  const { data: notifications } = usePolling(useCallback(getNotifications, []), 2000)
  const { data: status } = usePolling(useCallback(getStatus, []), 3000)
  const { data: dosingEvents } = usePolling(useCallback(getDosingEvents, []), 3000)
  const { data: summary } = usePolling(useCallback(getSummary, []), 3000)

  const isInitialNotifRef = useRef(true)

  // Tambah notif baru ke antrian (hanya notif yang baru muncul setelah page load)
  useEffect(() => {
    if (!notifications?.length) return
    if (isInitialNotifRef.current) {
      notifications.forEach(n => seenNotificationIds.current.add(n.id))
      isInitialNotifRef.current = false
      return
    }
    const newOnes = notifications.filter(n => !seenNotificationIds.current.has(n.id))
    if (!newOnes.length) return
    newOnes.forEach(n => seenNotificationIds.current.add(n.id))
    setToastQueue(prev => [...prev, ...newOnes])
  }, [notifications])

  // Proses antrian: tampilkan 1 per 1, smooth fade-in dan fade-out
  useEffect(() => {
    if (currentToast && !currentToast.exiting) return // sedang tampil
    if (!toastQueue.length) return

    const next = toastQueue[0]
    setToastQueue(prev => prev.slice(1))
    setCurrentToast({ ...next, exiting: false })

    clearTimeout(toastTimerRef.current)
    toastTimerRef.current = setTimeout(() => {
      setCurrentToast(prev => prev ? { ...prev, exiting: true } : null)
      setTimeout(() => setCurrentToast(null), 400)
    }, 3500)
  }, [toastQueue, currentToast])

  const dbOk = status?.database === 'ok'
  const modelReady = status?.model_ready

  const ph = latest?.ph != null ? parseFloat(latest.ph) : null
  const tds = latest?.tds != null ? parseFloat(latest.tds) : null
  const waterLevel = latest?.water_level_cm != null ? parseFloat(latest.water_level_cm) : null
  const waterVol = latest?.water_volume_liter != null ? parseFloat(latest.water_volume_liter) : null

  const avgPh = summary?.hourly_avg?.avg_ph ? parseFloat(summary.hourly_avg.avg_ph).toFixed(2) : null
  const avgTds = summary?.hourly_avg?.avg_tds ? parseFloat(summary.hourly_avg.avg_tds).toFixed(1) : null
  const todayDosing = summary?.today_dosing?.total_dosing ?? 0
  const totalDoseMl = summary?.total_dose_ml ? Math.round(summary.total_dose_ml) : 0
  const pacCount = summary?.pac_count ?? 0
  const kaporitCount = summary?.kaporit_count ?? 0

  // Derive simulation status indicators
  const simulatorRunning = latest && latest.device_id === 'SIMULATOR_ESP32' && latest.seconds_ago !== -1 && latest.seconds_ago <= 10
  const dosingSimStatus = prediction?.dosing_simulations?.length > 0 ? prediction.dosing_simulations[0].simulation_status : 'NO_DOSING'

  return (
    <div style={{ minHeight: '100vh', background: '#f0f4f8' }}>
      {/* ── Toast Container ── */}
      <div style={{
        position: 'fixed', top: 20, right: 20, zIndex: 9999, maxWidth: 350,
      }}>
        {currentToast && (
          <div
            className={currentToast.exiting ? 'toast-exit' : 'toast-enter'}
            onMouseEnter={() => clearTimeout(toastTimerRef.current)}
            onMouseLeave={() => {
              toastTimerRef.current = setTimeout(() => {
                setCurrentToast(prev => prev ? { ...prev, exiting: true } : null)
                setTimeout(() => setCurrentToast(null), 500)
              }, 800)
            }}
            style={{
              background: 'rgba(255,255,255,0.97)',
              borderLeft: `5px solid ${currentToast.type === 'NORMAL' ? '#16a34a' : '#dc2626'}`,
              borderRadius: 8,
              boxShadow: '0 4px 16px rgba(0,0,0,0.18)',
              padding: '12px 16px',
              cursor: 'default',
              transition: 'box-shadow 0.3s ease',
            }}
          >
            <div style={{ fontWeight: 800, fontSize: 13, color: currentToast.type === 'NORMAL' ? '#16a34a' : '#dc2626', marginBottom: 4, display: 'flex', alignItems: 'center', gap: 6 }}>
              {currentToast.title?.startsWith('✅') || currentToast.title?.startsWith('⚠') ? null : (
                <span>{currentToast.type === 'NORMAL' ? '✅' : '⚠️'}</span>
              )}
              <span>{currentToast.title}</span>
            </div>
            <div style={{ fontSize: 12, lineHeight: '1.4', color: '#334155' }}>{currentToast.message}</div>
            {currentToast.type !== 'NORMAL' && (
              <div style={{ fontSize: 11, color: '#64748b', marginTop: 6, padding: '6px 8px', background: '#f8fafc', borderRadius: 4 }}>
                {currentToast.predicted_ph != null && (
                  <>pH Pred: <span style={{ fontWeight: 700, color: '#0f172a' }}>{currentToast.predicted_ph}</span> | TDS Pred: <span style={{ fontWeight: 700, color: '#0f172a' }}>{currentToast.predicted_tds} ppm</span><br /></>
                )}
                Simulasi: <span style={{ fontWeight: 700, color: '#2563eb' }}>Dosing {currentToast.chemical || 'PAC/KAPORIT'}</span>
              </div>
            )}
          </div>
        )}
      </div>

      {/* ── Header ── */}
      <div style={{
        background: 'linear-gradient(135deg, #1d4ed8 0%, #0ea5e9 100%)',
        padding: '14px 24px',
        display: 'flex', justifyContent: 'space-between', alignItems: 'center',
        boxShadow: '0 2px 8px rgba(0,0,0,0.15)',
      }}>
        <div>
          <div style={{ fontSize: 20, fontWeight: 800, color: '#fff' }}>
            💧 Dashboard IoT Water Treatment
          </div>
          <div style={{ fontSize: 12, color: '#bfdbfe' }}>
            Monitoring pH, TDS, dan Prediksi LSTM — Website 2
          </div>
        </div>
        <div style={{ display: 'flex', gap: 12, alignItems: 'center' }}>
          <div style={{
            background: latest?.device_online ? '#16a34a' : '#dc2626',
            color: '#fff', padding: '6px 14px', borderRadius: 20,
            fontSize: 12, fontWeight: 700,
          }}>
            DEVICE STATUS: {latest?.device_online ? 'ONLINE' : 'OFFLINE'}
          </div>
        </div>
      </div>

      {/* ── Status Indicator Bar ── */}
      <div style={{
        background: '#fff',
        borderBottom: '1px solid #e2e8f0',
        padding: '10px 24px',
        display: 'flex',
        flexWrap: 'wrap',
        justifyContent: 'space-between',
        alignItems: 'center',
        gap: 16,
        boxShadow: '0 1px 3px rgba(0,0,0,0.05)'
      }}>
        <div style={{ display: 'flex', gap: 20, flexWrap: 'wrap', alignItems: 'center' }}>
          {/* API Status */}
          <div style={{ display: 'flex', alignItems: 'center', gap: 6, fontSize: 13 }}>
            <span style={{ color: '#64748b', fontWeight: 500 }}>API Status:</span>
            <span style={{
              background: latest ? '#dcfce7' : '#fee2e2',
              color: latest ? '#16a34a' : '#dc2626',
              padding: '3px 8px',
              borderRadius: 6,
              fontWeight: 700,
              fontSize: 11
            }}>
              {latest ? 'CONNECTED' : 'DISCONNECTED'}
            </span>
          </div>

          {/* Database Connected */}
          <div style={{ display: 'flex', alignItems: 'center', gap: 6, fontSize: 13 }}>
            <span style={{ color: '#64748b', fontWeight: 500 }}>DB Status:</span>
            <span style={{
              background: dbOk ? '#dcfce7' : '#fee2e2',
              color: dbOk ? '#16a34a' : '#dc2626',
              padding: '3px 8px',
              borderRadius: 6,
              fontWeight: 700,
              fontSize: 11
            }}>
              {dbOk ? 'CONNECTED' : 'ERROR'}
            </span>
          </div>

          {/* Dosing simulation status */}
          <div style={{ display: 'flex', alignItems: 'center', gap: 6, fontSize: 13 }}>
            <span style={{ color: '#64748b', fontWeight: 500 }}>Dosing Simulation:</span>
            <span style={{
              background: dosingSimStatus === 'SIMULATED' ? '#fef9c3' : dosingSimStatus === 'NO_DOSING' ? '#dcfce7' : '#f1f5f9',
              color: dosingSimStatus === 'SIMULATED' ? '#ca8a04' : dosingSimStatus === 'NO_DOSING' ? '#16a34a' : '#64748b',
              padding: '3px 8px',
              borderRadius: 6,
              fontWeight: 700,
              fontSize: 11
            }}>
              {dosingSimStatus}
            </span>
          </div>
        </div>

        <div style={{ display: 'flex', gap: 16, alignItems: 'center', fontSize: 12, color: '#64748b' }}>
          {/* Last sensor update */}
          <div>
            <b>Last Sensor Update:</b> {latest?.created_at ? new Date(latest.created_at).toLocaleTimeString('id-ID') : '-'}
            {latest?.seconds_ago != null && latest.seconds_ago >= 0 && ` (${formatAgo(latest.seconds_ago)})`}
          </div>
          
          {/* Last prediction */}
          <div>
            <b>Last Prediction:</b> {prediction?.predicted_at ? new Date(prediction.predicted_at).toLocaleTimeString('id-ID') : '-'}
          </div>
        </div>
      </div>

      {/* ── Navigation Tab Bar ── */}
      <div style={{
        background: '#fff',
        display: 'flex',
        justifyContent: 'center',
        borderBottom: '1px solid #e2e8f0',
        padding: '0 24px',
        gap: 20
      }}>
        {[
          { id: 'dashboard', label: '📊 Dashboard', desc: 'System overview' },
          { id: 'monitoring', label: '📈 Monitoring', desc: 'Realtime telemetry' },
          { id: 'lstm', label: '🧠 LSTM Prediction', desc: 'LSTM forecasting' },
          { id: 'dosing', label: '🧪 Automatic Dosing', desc: 'Dosing simulation' },
          { id: 'history', label: '📋 History', desc: 'All history log' }
        ].map(tab => {
          const isSelected = activeTab === tab.id
          return (
            <button
              key={tab.id}
              onClick={() => setActiveTab(tab.id)}
              style={{
                background: 'none',
                border: 'none',
                borderBottom: isSelected ? '4px solid #1d4ed8' : '4px solid transparent',
                color: isSelected ? '#1d4ed8' : '#64748b',
                padding: '14px 16px',
                fontSize: 14,
                fontWeight: 700,
                cursor: 'pointer',
                transition: 'all 0.2s ease',
                display: 'flex',
                flexDirection: 'column',
                alignItems: 'center',
                gap: 2
              }}
            >
              <span>{tab.label}</span>
              <span style={{ fontSize: 10, fontWeight: 400, color: isSelected ? '#2563eb' : '#94a3b8' }}>{tab.desc}</span>
            </button>
          )
        })}
      </div>

      {/* ── Main content view area ── */}
      <div style={{ maxWidth: 1280, margin: '0 auto', padding: '16px' }}>
        {latestErr && !dbOk && (
          <ErrorAlert msg="Koneksi database gagal. Periksa konfigurasi DB_HOST, DB_USER, DB_PASSWORD di environment variables. Buka /api/debug/db untuk detail." />
        )}

        {/* ── Dashboard Tab ── */}
        {activeTab === 'dashboard' && (
          <div>
            {/* Side-by-side Current vs Prediction Panel */}
            <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 12, marginBottom: 12 }}>
              {/* CURRENT CARD */}
              <Card style={{ borderLeft: `4px solid ${ph != null && tds != null && (ph >= 6.5 && ph <= 8.5 && tds <= 500) ? '#16a34a' : '#dc2626'}` }}>
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 12 }}>
                  <CardLabel>AKTUAL SENSOR (CURRENT)</CardLabel>
                  <Badge
                    label={ph != null && tds != null && (ph >= 6.5 && ph <= 8.5 && tds <= 500) ? 'STANDARD' : 'NOT STANDARD'}
                    color={ph != null && tds != null && (ph >= 6.5 && ph <= 8.5 && tds <= 500) ? 'green' : 'red'}
                  />
                </div>
                <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 12 }}>
                  <div>
                    <div style={{ fontSize: 11, color: '#64748b', marginBottom: 4 }}>Actual pH</div>
                    <BigValue value={ph != null ? ph.toFixed(2) : '-'} color={phValueColor(ph)} />
                    <div style={{ fontSize: 10, color: '#94a3b8' }}>Standar: 6.5 - 8.5</div>
                  </div>
                  <div>
                    <div style={{ fontSize: 11, color: '#64748b', marginBottom: 4 }}>Actual TDS</div>
                    <BigValue value={tds != null ? tds.toFixed(1) : '-'} unit="ppm" color={tdsValueColor(tds)} />
                    <div style={{ fontSize: 10, color: '#94a3b8' }}>Limit: ≤ 500 ppm</div>
                  </div>
                </div>
              </Card>

              {/* PREDICTION CARD */}
              <Card style={{ borderLeft: `4px solid ${prediction?.prediction_available ? (prediction?.quality?.is_standard ? '#16a34a' : '#dc2626') : '#94a3b8'}` }}>
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 12 }}>
                  <CardLabel>PREDIKSI LSTM (FORECAST)</CardLabel>
                  <Badge
                    label={prediction?.prediction_available ? (prediction?.quality?.is_standard ? 'PREDICTED STANDARD' : 'PREDICTED VIOLATION') : 'NOT TRAINED / N/A'}
                    color={prediction?.prediction_available ? (prediction?.quality?.is_standard ? 'green' : 'red') : 'gray'}
                  />
                </div>
                <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 12 }}>
                  <div>
                    <div style={{ fontSize: 11, color: '#64748b', marginBottom: 4 }}>Predicted pH</div>
                    <BigValue value={prediction?.predicted_ph != null ? parseFloat(prediction.predicted_ph).toFixed(2) : '-'} color={phValueColor(prediction?.predicted_ph)} />
                    <div style={{ fontSize: 10, color: '#94a3b8' }}>Model: {prediction?.model_version || (modelReady ? 'LSTM-v1' : 'NOT TRAINED')}</div>
                  </div>
                  <div>
                    <div style={{ fontSize: 11, color: '#64748b', marginBottom: 4 }}>Predicted TDS</div>
                    <BigValue value={prediction?.predicted_tds != null ? parseFloat(prediction.predicted_tds).toFixed(1) : '-'} unit="ppm" color={tdsValueColor(prediction?.predicted_tds)} />
                    <div style={{ fontSize: 10, color: '#94a3b8' }}>Model: {prediction?.model_version || (modelReady ? 'LSTM-v1' : 'NOT TRAINED')}</div>
                  </div>
                </div>
              </Card>
            </div>

            {/* Telemetry and Summary Row */}
            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(5, 1fr)', gap: 12, marginBottom: 12 }}>
              <WaterStatusCard data={latest} style={{ minHeight: 120 }} />
              <MetricCard
                label="Ketinggian Air"
                value={waterLevel != null ? waterLevel.toFixed(1) : '-'}
                unit="cm"
                sub={latest?.device_id ? `${latest.device_id} Ultrasonic` : '-'}
                minHeight={120}
              />
              <MetricCard
                label="Volume Air"
                value={waterVol != null ? waterVol.toFixed(1) : '-'}
                unit="L"
                sub="Estimasi Tangki"
                minHeight={120}
              />
              <SummaryCard label="Total Dosing PAC" value={pacCount.toLocaleString()} sub={`${summary?.today_dosing?.pac_total_ml ?? 0} mL total`} accent="#2563eb" minHeight={120} />
              <SummaryCard label="Total Dosing Kaporit" value={kaporitCount.toLocaleString()} sub={`${summary?.today_dosing?.kaporit_total_ml ?? 0} mL total`} accent="#7c3aed" minHeight={120} />
            </div>

            {(avgPh || avgTds) && (
              <div style={{ marginBottom: 12 }}>
                <div style={{
                  background: '#fff', borderRadius: 10, padding: '12px 18px',
                  boxShadow: '0 1px 4px rgba(0,0,0,0.08)',
                  display: 'flex', alignItems: 'center', gap: 8,
                }}>
                  <span style={{ fontSize: 12, color: '#64748b' }}>Rata-rata 1 Jam:</span>
                  <span style={{ fontSize: 18, fontWeight: 800, color: '#1d4ed8' }}>
                    pH {avgPh} | TDS {avgTds}
                  </span>
                  <span style={{ fontSize: 12, color: '#94a3b8' }}>pH dan TDS</span>
                </div>
              </div>
            )}

            <div style={{ marginBottom: 12 }}>
              <PhTdsChart history={history} prediction={prediction} />
            </div>

            <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 12, marginBottom: 12 }}>
              <SensorDetailCard data={latest} />
              <DosingEventsTable data={dosingEvents} />
            </div>
          </div>
        )}

        {/* ── Monitoring Tab ── */}
        {activeTab === 'monitoring' && (
          <div>
            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(4, 1fr)', gap: 12, marginBottom: 12 }}>
              <MetricCard label="Suhu Air" value={latest?.temperature != null ? latest.temperature.toFixed(1) : '-'} unit="°C" sub="Suhu Air Tangki" />
              <MetricCard label="Turbidity" value={latest?.turbidity != null ? latest.turbidity.toFixed(2) : '-'} unit="NTU" sub="Kekeruhan Air" />
              <MetricCard label="Ketinggian Air" value={waterLevel != null ? waterLevel.toFixed(1) : '-'} unit="cm" />
              <MetricCard label="Volume Air" value={waterVol != null ? waterVol.toFixed(1) : '-'} unit="L" />
            </div>

            <div style={{ marginBottom: 12 }}>
              <PhTdsChart history={history} prediction={prediction} />
            </div>

            <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 12, marginBottom: 12 }}>
              <SensorDetailCard data={latest} />
              <Card>
                <div style={{ fontWeight: 700, fontSize: 14, marginBottom: 12 }}>Log Telemetri Sensor</div>
                <div style={{ maxHeight: 380, overflowY: 'auto' }}>
                  <table>
                    <thead>
                      <tr>
                        <th>Waktu</th>
                        <th>pH</th>
                        <th>TDS</th>
                        <th>Suhu</th>
                        <th>Turbidity</th>
                      </tr>
                    </thead>
                    <tbody>
                      {history && history.slice(0, 30).map((h, i) => (
                        <tr key={i}>
                          <td>{h.created_at ? new Date(h.created_at).toLocaleTimeString('id-ID') : '-'}</td>
                          <td style={{ color: phValueColor(h.ph), fontWeight: 700 }}>{h.ph != null ? parseFloat(h.ph).toFixed(2) : '-'}</td>
                          <td style={{ color: tdsValueColor(h.tds), fontWeight: 700 }}>{h.tds != null ? parseFloat(h.tds).toFixed(1) : '-'}</td>
                          <td>{h.temperature != null ? parseFloat(h.temperature).toFixed(1) : '-'} °C</td>
                          <td>{h.turbidity != null ? parseFloat(h.turbidity).toFixed(2) : '-'} NTU</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </Card>
            </div>
          </div>
        )}

        {/* ── LSTM Prediction Tab ── */}
        {activeTab === 'lstm' && (
          <div>
            <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 12, marginBottom: 12 }}>
              <PredictionCard pred={prediction} />
              <Card>
                <div style={{ fontWeight: 700, fontSize: 14, marginBottom: 12, display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                  <span>Status Engine LSTM</span>
                  <button
                    onClick={async () => {
                      if (window.confirm("Apakah Anda yakin ingin melatih ulang model LSTM? Proses ini membutuhkan waktu beberapa saat.")) {
                        try {
                          await postLstmTrain();
                          alert("Training model berhasil dimulai!");
                        } catch(err) {
                          alert("Gagal melatih model: " + err);
                        }
                      }
                    }}
                    style={{
                      background: '#2563eb', color: '#fff', border: 'none',
                      borderRadius: 4, padding: '4px 10px', fontSize: 11,
                      fontWeight: 700, cursor: 'pointer'
                    }}
                  >
                    🔄 RETRAIN MODEL
                  </button>
                </div>
                <InfoRow label="Model Status" value={modelReady ? 'TRAINED & READY' : 'SIMULATION MODE'} valueColor={modelReady ? '#16a34a' : '#ca8a04'} />
                <InfoRow label="Version" value={prediction?.model_version || 'N/A'} />
                <InfoRow label="Sequence Length" value="10 sensor readings" />
                <InfoRow label="Automatic Processing" value="ACTIVE" valueColor="#16a34a" />
              </Card>
            </div>

            <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 12, marginBottom: 12 }}>
              <PhChart history={history} prediction={prediction} />
              <TdsChart history={history} prediction={prediction} />
            </div>

            <div style={{ marginBottom: 12 }}>
              <PredictionHistory data={predHist} />
            </div>
          </div>
        )}

        {/* ── Automatic Dosing Tab ── */}
        {activeTab === 'dosing' && (
          <div>
            <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 12, marginBottom: 12 }}>
              <DosingSimCard pred={prediction} latest={latest} />
              <Card>
                <div style={{ fontWeight: 700, fontSize: 14, marginBottom: 12 }}>Summary Dosing Hari Ini</div>
                <InfoRow label="Total Dosing PAC" value={`${pacCount} kali`} />
                <InfoRow label="Total Volume PAC" value={`${summary?.today_dosing?.pac_total_ml ?? 0} mL`} />
                <InfoRow label="Total Dosing Kaporit" value={`${kaporitCount} kali`} />
                <InfoRow label="Total Volume Kaporit" value={`${summary?.today_dosing?.kaporit_total_ml ?? 0} mL`} />
                <InfoRow label="Total Volume Dosing" value={`${totalDoseMl} mL`} valueColor="#1d4ed8" />
              </Card>
            </div>

            <div style={{ marginBottom: 12 }}>
              <DosingHistory data={dosingHist} />
            </div>
          </div>
        )}

        {/* ── History Tab ── */}
        {activeTab === 'history' && (
          <div>
            <div style={{ marginBottom: 12 }}>
              <DosingHistory data={dosingHist} />
            </div>
            <div style={{ marginBottom: 12 }}>
              <PredictionHistory data={predHist} />
            </div>
            <div style={{ marginBottom: 12 }}>
              <DosingEventsTable data={dosingEvents} />
            </div>
          </div>
        )}

        <div style={{ textAlign: 'center', color: '#94a3b8', fontSize: 11, paddingBottom: 20, marginTop: 24 }}>
          Prototype Dashboard | IoT pH-TDS | PAC &amp; Kaporit Dosing | LSTM Prediction
          &nbsp;—&nbsp; Standar: pH 6.5–8.5 | TDS ≤ 500 mg/L
          &nbsp;—&nbsp; SIMULASI DOSING BUKAN KONTROL HARDWARE
        </div>
      </div>
    </div>
  )
}

