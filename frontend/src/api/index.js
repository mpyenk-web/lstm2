import axios from 'axios'

const BASE = import.meta.env.VITE_API_URL || ''

const api = axios.create({ baseURL: BASE })

// Error interceptor - jangan expose detail ke console production
api.interceptors.response.use(
  r => r,
  err => {
    const code = err?.response?.data?.detail?.error_code || err?.response?.status
    console.warn(`[API Error] ${err.config?.url} → ${code}`)
    return Promise.reject(err)
  }
)

export const getLatest = () => api.get('/api/latest').then(r => r.data)
export const getHistory = (limit = 100) => api.get(`/api/history?limit=${limit}`).then(r => r.data)
export const getLstmPredict = () => api.get('/api/lstm/predict').then(r => r.data)
export const postLstmTrain = () => api.post('/api/lstm/train').then(r => r.data)
export const getDosingLatest = () => api.get('/api/dosing/latest').then(r => r.data)
export const getDosingHistory = (limit = 50) => api.get(`/api/dosing/history?limit=${limit}`).then(r => r.data)
export const getPredictionsHistory = (limit = 50) => api.get(`/api/predictions/history?limit=${limit}`).then(r => r.data)
export const getNotifications = () => api.get('/api/notifications').then(r => r.data)
export const getStatus = () => api.get('/api/status').then(r => r.data)
export const getDosingEvents = (limit = 10) => api.get(`/api/dosing-events?limit=${limit}`).then(r => r.data)
export const getSummary = () => api.get('/api/summary').then(r => r.data)
export const getDebugDb = () => api.get('/api/debug/db').then(r => r.data)
