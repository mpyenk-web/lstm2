import {
  LineChart, Line, XAxis, YAxis, CartesianGrid,
  Tooltip, Legend, ResponsiveContainer, ReferenceLine,
} from 'recharts'
import { Card } from './UI'

function fmt(ts) {
  if (!ts) return ''
  const d = new Date(ts)
  return `${d.getHours().toString().padStart(2, '0')}:${d.getMinutes().toString().padStart(2, '0')}`
}

const tooltipStyle = {
  contentStyle: { background: '#fff', border: '1px solid #e2e8f0', borderRadius: 8, fontSize: 12 },
  labelStyle: { color: '#64748b' },
}

export function PhTdsChart({ history, prediction }) {
  // Build data from history (newest last for chart)
  const data = (history || []).slice(0, 60).reverse().map(r => ({
    time: fmt(r.created_at),
    ph: r.ph ? parseFloat(r.ph) : null,
    tds: r.tds ? parseFloat(r.tds) : null,
  }))

  // Connect last actual point to prediction point
  if (prediction?.prediction_available && data.length > 0) {
    const lastPoint = data[data.length - 1]
    lastPoint.pred_ph = lastPoint.ph
    lastPoint.pred_tds = lastPoint.tds

    data.push({
      time: 'Pred',
      pred_ph: prediction.predicted_ph,
      pred_tds: prediction.predicted_tds,
    })
  }

  return (
    <Card>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 12 }}>
        <div style={{ fontWeight: 700, fontSize: 14 }}>Grafik Real-Time pH dan TDS</div>
        <div style={{ fontSize: 11, color: '#94a3b8' }}>Menampilkan {Math.min((history || []).length, 60)} data terakhir</div>
      </div>
      <ResponsiveContainer width="100%" height={260}>
        <LineChart data={data} margin={{ top: 5, right: 10, left: -10, bottom: 5 }}>
          <CartesianGrid strokeDasharray="3 3" stroke="#f1f5f9" />
          <XAxis dataKey="time" tick={{ fill: '#94a3b8', fontSize: 10 }} interval="preserveStartEnd" />
          <YAxis yAxisId="ph" domain={[4, 12]} tick={{ fill: '#94a3b8', fontSize: 10 }} label={{ value: 'pH', angle: -90, position: 'insideLeft', fill: '#94a3b8', fontSize: 11 }} />
          <YAxis yAxisId="tds" orientation="right" tick={{ fill: '#94a3b8', fontSize: 10 }} label={{ value: 'TDS (ppm)', angle: 90, position: 'insideRight', fill: '#94a3b8', fontSize: 11 }} />
          <Tooltip {...tooltipStyle} />
          <Legend wrapperStyle={{ fontSize: 12 }} />
          <ReferenceLine yAxisId="ph" y={6.5} stroke="#f59e0b" strokeDasharray="4 4" />
          <ReferenceLine yAxisId="ph" y={8.5} stroke="#f59e0b" strokeDasharray="4 4" />
          <Line yAxisId="ph" type="monotone" dataKey="ph" stroke="#3b82f6" dot={false} name="pH" strokeWidth={2} connectNulls />
          <Line yAxisId="ph" type="monotone" dataKey="pred_ph" stroke="#f59e0b" dot={{ r: 5, fill: '#f59e0b' }} name="Pred pH" strokeWidth={2} strokeDasharray="5 5" connectNulls />
          <Line yAxisId="tds" type="monotone" dataKey="tds" stroke="#ef4444" dot={false} name="TDS (ppm)" strokeWidth={2} connectNulls />
          <Line yAxisId="tds" type="monotone" dataKey="pred_tds" stroke="#a855f7" dot={{ r: 5, fill: '#a855f7' }} name="Pred TDS" strokeWidth={2} strokeDasharray="5 5" connectNulls />
        </LineChart>
      </ResponsiveContainer>
    </Card>
  )
}

export function PhChart({ history, prediction }) {
  const data = (history || []).slice(0, 60).reverse().map(r => ({
    time: fmt(r.created_at),
    actual: r.ph ? parseFloat(r.ph) : null,
  }))
  if (prediction?.prediction_available && data.length > 0) {
    const lastPoint = data[data.length - 1]
    lastPoint.predicted = lastPoint.actual
    data.push({ time: 'Pred', predicted: prediction.predicted_ph })
  }

  return (
    <Card>
      <div style={{ fontWeight: 700, fontSize: 13, marginBottom: 10, color: '#1e293b' }}>pH — Aktual vs Prediksi</div>
      <ResponsiveContainer width="100%" height={200}>
        <LineChart data={data}>
          <CartesianGrid strokeDasharray="3 3" stroke="#f1f5f9" />
          <XAxis dataKey="time" tick={{ fill: '#94a3b8', fontSize: 10 }} interval="preserveStartEnd" />
          <YAxis domain={[4, 12]} tick={{ fill: '#94a3b8', fontSize: 10 }} />
          <Tooltip {...tooltipStyle} />
          <Legend wrapperStyle={{ fontSize: 11 }} />
          <ReferenceLine y={6.5} stroke="#f59e0b" strokeDasharray="3 3" label={{ value: '6.5', fill: '#f59e0b', fontSize: 10 }} />
          <ReferenceLine y={8.5} stroke="#f59e0b" strokeDasharray="3 3" label={{ value: '8.5', fill: '#f59e0b', fontSize: 10 }} />
          <Line type="monotone" dataKey="actual" stroke="#3b82f6" dot={false} name="Aktual pH" strokeWidth={2} connectNulls />
          <Line type="monotone" dataKey="predicted" stroke="#f59e0b" dot={{ r: 5 }} name="Prediksi pH" strokeWidth={2} strokeDasharray="5 5" connectNulls />
        </LineChart>
      </ResponsiveContainer>
    </Card>
  )
}

export function TdsChart({ history, prediction }) {
  const data = (history || []).slice(0, 60).reverse().map(r => ({
    time: fmt(r.created_at),
    actual: r.tds ? parseFloat(r.tds) : null,
  }))
  if (prediction?.prediction_available && data.length > 0) {
    const lastPoint = data[data.length - 1]
    lastPoint.predicted = lastPoint.actual
    data.push({ time: 'Pred', predicted: prediction.predicted_tds })
  }

  return (
    <Card>
      <div style={{ fontWeight: 700, fontSize: 13, marginBottom: 10, color: '#1e293b' }}>TDS — Aktual vs Prediksi</div>
      <ResponsiveContainer width="100%" height={200}>
        <LineChart data={data}>
          <CartesianGrid strokeDasharray="3 3" stroke="#f1f5f9" />
          <XAxis dataKey="time" tick={{ fill: '#94a3b8', fontSize: 10 }} interval="preserveStartEnd" />
          <YAxis tick={{ fill: '#94a3b8', fontSize: 10 }} />
          <Tooltip {...tooltipStyle} />
          <Legend wrapperStyle={{ fontSize: 11 }} />
          <ReferenceLine y={500} stroke="#ef4444" strokeDasharray="3 3" label={{ value: '500', fill: '#ef4444', fontSize: 10 }} />
          <Line type="monotone" dataKey="actual" stroke="#ef4444" dot={false} name="Aktual TDS" strokeWidth={2} connectNulls />
          <Line type="monotone" dataKey="predicted" stroke="#a855f7" dot={{ r: 5 }} name="Prediksi TDS" strokeWidth={2} strokeDasharray="5 5" connectNulls />
        </LineChart>
      </ResponsiveContainer>
    </Card>
  )
}
