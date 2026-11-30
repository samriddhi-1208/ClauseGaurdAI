import axios from 'axios';

const API = axios.create({
  baseURL: import.meta.env.VITE_API_URL || '/api',
  headers: {
    'Content-Type': 'application/json'
  }
});

// Interceptor to attach JWT token
API.interceptors.request.use((config) => {
  const token = localStorage.getItem('clauseguard_token');
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
}, (error) => Promise.reject(error));

export const authAPI = {
  login: (data) => API.post('/auth/login', data),
  verifyOtp: (data) => API.post('/auth/verify-otp', data),
  resendOtp: (data) => API.post('/auth/resend-otp', data),
  register: (data) => API.post('/auth/register', data),
  getMe: () => API.get('/auth/me')
};

export const documentAPI = {
  upload: (formData, onProgress) => API.post('/documents/upload', formData, {
    headers: { 'Content-Type': 'multipart/form-data' },
    onUploadProgress: (e) => {
      if (onProgress && e.total) {
        const percent = Math.round((e.loaded * 100) / e.total);
        onProgress(percent);
      }
    }
  }),
  getAll: () => API.get('/documents'),
  getRiskInsights: () => API.get('/documents/risk-insights'),
  getById: (id) => API.get(`/documents/${id}`),
  getClauses: (id) => API.get(`/documents/${id}/clauses`),
  analyzeRisk: (id) => API.post(`/documents/${id}/analyze-risk`),
  delete: (id) => API.delete(`/documents/${id}`)
};

export const analysisAPI = {
  compare: (documentIds) => API.post('/analysis/compare', { documentIds }),
  compareVersions: (documentIdV1, documentIdV2) => API.post('/analysis/compare-versions', { documentIdV1, documentIdV2 }),
  getAll: () => API.get('/analysis'),
  getById: (id) => API.get(`/analysis/${id}`)
};

export const chatAPI = {
  ask: (question, documentIds) => API.post('/chat', { question, documentIds })
};

export const demoAPI = {
  seed: () => API.post('/demo/seed')
};

export default API;
