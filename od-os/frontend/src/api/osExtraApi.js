import api from './client';

const data = (request) => request.then((r) => r.data);
const file = (f) => { const form = new FormData(); form.append('file', f); return form; };

export const accountApi = {
  options: () => data(api.get('/auth/options')),
  forgot: (email) => data(api.post('/auth/forgot', { email })),
  reset: (token, password) => data(api.post('/auth/reset', { token, password })),
  verify: (token) => data(api.post('/auth/verify-email', { token })),
  accept: (body) => data(api.post('/auth/accept-invite', body)),
  me: () => data(api.get('/os/account')),
  alerts: (email_alerts) => data(api.put('/os/account/alerts', { email_alerts })),
  twoStep: (action, body) => data(api.post(`/os/account/two-step/${action}`, body)),
};

export const adminApi = {
  access: () => data(api.get('/os/admin/access')),
  invite: (body) => data(api.post('/os/admin/invites', body)),
  settings: (invite_only) => data(api.put('/os/admin/settings', { invite_only })),
  expiry: (id, expires_at) => data(api.put(`/os/admin/memberships/${id}/expiry`, { expires_at })),
  except: (user, body) => data(api.put(`/os/admin/people/${user}/exceptions`, body)),
  clear: (id) => data(api.delete(`/os/admin/exceptions/${id}`)),
  outbox: () => data(api.get('/os/admin/outbox')),
};

export const chatApi = {
  channels: () => data(api.get('/os/chat/channels')),
  add: (body) => data(api.post('/os/chat/channels', body)),
  messages: (id) => data(api.get(`/os/chat/channels/${id}/messages`)),
  send: (id, body) => data(api.post(`/os/chat/channels/${id}/messages`, { body })),
  read: (id, last_id) => data(api.post(`/os/chat/channels/${id}/read`, { last_id })),
};

export const moreApi = {
  portal: () => data(api.get('/os/portal')),
  version: (id, n) => data(api.get(`/os/records/item/${id}/versions/${n}`, { responseType: 'blob' })),
  social: () => data(api.get('/os/social')),
  addStat: (body) => data(api.post('/os/social/stats', body)),
  importStats: (f) => data(api.post('/os/social/import', file(f), { headers: { 'Content-Type': 'multipart/form-data' } })),
  github: () => data(api.get('/os/github')),
  pull: (repo, number) => data(api.get('/os/github/pull', { params: { repo, number } })),
  comment: (body) => data(api.post('/os/github/comment', body)),
  act: (job, kind, body) => data(api.post(`/os/ai/jobs/${job}/${kind}`, body)),
};

export const trainingApi = {
  all: () => data(api.get('/os/training')),
  save: (id, body) => data(id ? api.put(`/os/training/${id}`, body) : api.post('/os/training', body)),
  remove: (id) => data(api.delete(`/os/training/${id}`)),
  dismiss: (id) => data(api.delete(`/os/training/untaught/${id}`)),
  tryIt: (question) => data(api.post('/os/training/try', { question })),
  importCsv: (f) => data(api.post('/os/training/import', file(f), { headers: { 'Content-Type': 'multipart/form-data' } })),
};

export const docApi = {
  tasks: () => data(api.get('/os/ai/tasks-taught')),
  attach: (f) => data(api.post('/os/ai/attach', file(f), { headers: { 'Content-Type': 'multipart/form-data' } })),
};
