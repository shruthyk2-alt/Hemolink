const API_BASE = (import.meta.env?.VITE_API_BASE_URL || '').replace(/\/$/, '');
const TOKEN_KEY = 'hemolink_token';
const LEGACY_TOKEN_KEY = 'lifelink_token';

export function getToken() {
  return localStorage.getItem(TOKEN_KEY) || localStorage.getItem(LEGACY_TOKEN_KEY);
}

export function setToken(token) {
  if (token) {
    localStorage.setItem(TOKEN_KEY, token);
    localStorage.removeItem(LEGACY_TOKEN_KEY);
  } else {
    localStorage.removeItem(TOKEN_KEY);
    localStorage.removeItem(LEGACY_TOKEN_KEY);
  }
}

async function request(path, options = {}) {
  const token = getToken();
  const headers = {
    'Content-Type': 'application/json',
    ...(options.headers || {}),
  };
  if (token) {
    headers.Authorization = `Bearer ${token}`;
  }
  const resp = await fetch(`${API_BASE}${path}`, { ...options, headers });
  const contentType = resp.headers.get('content-type') || '';
  const expectsHtml = path.startsWith('/api/hemopoints/certificate') || path.startsWith('/api/lifepoints/certificate');
  if (!expectsHtml && !contentType.includes('application/json') && contentType.includes('text/html')) {
    throw new Error(
      'HEMOLINK backend API is unreachable (received HTML instead of JSON). If frontend and backend are hosted separately, set VITE_API_BASE_URL in Vercel.'
    );
  }
  const data = contentType.includes('application/json') ? await resp.json() : await resp.text();
  if (!resp.ok) {
    const msg = (data && data.detail) || (typeof data === 'string' ? data : 'Request failed');
    throw new Error(msg);
  }
  return data;
}

export const api = {
  getMeta: () => request('/api/meta'),
  getMedicalGuidance: () => request('/api/medical-guidance'),
  login: (email, password) => request('/api/auth/login', { method: 'POST', body: JSON.stringify({ email, password }) }),
  demoLogin: (phone) => request('/api/auth/demo-login', { method: 'POST', body: JSON.stringify({ phone }) }),
  register: (payload) => request('/api/auth/register', { method: 'POST', body: JSON.stringify(payload) }),
  me: () => request('/api/auth/me'),

  requestOtp: (phone, purpose = 'auth') =>
    request('/api/auth/otp/request', { method: 'POST', body: JSON.stringify({ phone, purpose }) }),
  verifyOtp: (phone, code, otp_token = null) =>
    request('/api/auth/otp/verify', { method: 'POST', body: JSON.stringify({ phone, code, otp_token }) }),
  registerWithPhone: (payload) =>
    request('/api/auth/register-phone', { method: 'POST', body: JSON.stringify(payload) }),
  recoverAccount: (payload) =>
    request('/api/auth/recover', { method: 'POST', body: JSON.stringify(payload) }),
  updateAccountPreferences: (payload) =>
    request('/api/account/preferences', { method: 'PUT', body: JSON.stringify(payload) }),
  switchRole: (payload) =>
    request('/api/account/switch-role', { method: 'POST', body: JSON.stringify(payload) }),
  deactivateAccount: () =>
    request('/api/account/me', { method: 'DELETE' }),

  updateDonorProfile: (payload) => request('/api/donor/profile', { method: 'PUT', body: JSON.stringify(payload) }),
  getDonorHistory: () => request('/api/donor/history'),

  listAppointments: () => request('/api/appointments'),
  createAppointment: (payload) => request('/api/appointments', { method: 'POST', body: JSON.stringify(payload) }),
  rescheduleAppointment: (id, payload) =>
    request(`/api/appointments/${id}/reschedule`, { method: 'PUT', body: JSON.stringify(payload) }),
  cancelAppointment: (id) => request(`/api/appointments/${id}/cancel`, { method: 'POST' }),
  completeAppointmentDonation: (id, payload = {}) =>
    request(`/api/appointments/${id}/complete`, { method: 'POST', body: JSON.stringify(payload) }),
  markDonationDone: (payload = {}) =>
    request('/api/donor/donations/complete', { method: 'POST', body: JSON.stringify(payload) }),

  getAftercareOverview: () => request('/api/aftercare/overview'),
  toggleAftercareChecklist: (payload) =>
    request('/api/aftercare/checklist', { method: 'PUT', body: JSON.stringify(payload) }),
  updateAftercarePreferences: (payload) =>
    request('/api/aftercare/preferences', { method: 'PUT', body: JSON.stringify(payload) }),
  reportAftercareSymptom: (payload) =>
    request('/api/aftercare/symptoms', { method: 'POST', body: JSON.stringify(payload) }),
  requestHospitalFollowup: (payload) =>
    request('/api/aftercare/hospital-followup', { method: 'POST', body: JSON.stringify(payload) }),
  confirmHospitalFollowup: (id, payload) =>
    request(`/api/aftercare/hospital-followup/${id}/confirm`, { method: 'POST', body: JSON.stringify(payload) }),

  searchDonors: (params) => {
    const qs = new URLSearchParams(params).toString();
    return request(`/api/donors/search?${qs}`);
  },
  geoLookup: (q) => request(`/api/geo/lookup?q=${encodeURIComponent(q)}`),

  listRequests: () => request('/api/requests'),
  createRequest: (payload) => request('/api/requests', { method: 'POST', body: JSON.stringify(payload) }),
  getRequestDetail: (id) => request(`/api/requests/${id}`),
  escalateRequest: (id, payload) => request(`/api/requests/${id}/escalate`, { method: 'POST', body: JSON.stringify(payload) }),
  notifyRequest: (id, simulateFailure = false) =>
    request(`/api/requests/${id}/notify?simulate_failure=${simulateFailure}`, { method: 'POST' }),
  respondToRequest: (id, payload) => request(`/api/requests/${id}/respond`, { method: 'POST', body: JSON.stringify(payload) }),
  updateRequestStatus: (id, payload) => request(`/api/requests/${id}/status`, { method: 'PUT', body: JSON.stringify(payload) }),

  getNotifications: () => request('/api/notifications'),
  markNotificationRead: (id) => request(`/api/notifications/${id}/read`, { method: 'POST' }),
  retryFailedSms: () => request('/api/notifications/retry-failed', { method: 'POST' }),
  getSmsConfig: () => request('/api/sms/config'),
  updateSmsConfig: (payload) => request('/api/sms/config', { method: 'PUT', body: JSON.stringify(payload) }),

  getBloodBanks: (params) => {
    const qs = new URLSearchParams(params).toString();
    return request(`/api/blood-banks?${qs}`);
  },

  getCommunityImpact: () => request('/api/hemopoints/community'),
  listCommunityPosts: () => request('/api/community/posts'),
  createCommunityPost: (payload) =>
    request('/api/community/posts', { method: 'POST', body: JSON.stringify(payload) }),
  deleteCommunityPost: (id) => request(`/api/community/posts/${id}`, { method: 'DELETE' }),
  getMyHemoPoints: () => request('/api/hemopoints/me'),
  getMyLifePoints: () => request('/api/hemopoints/me'),
  getCertificateHtml: () => request('/api/hemopoints/certificate'),
  getCertificateMeta: () => request('/api/hemopoints/certificate/meta'),
  verifyCertificate: (certRef) => request(`/api/certificates/verify/${encodeURIComponent(certRef)}`),

  submitMisuseReport: (payload) => request('/api/misuse-reports', { method: 'POST', body: JSON.stringify(payload) }),
};
