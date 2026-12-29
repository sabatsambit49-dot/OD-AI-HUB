import api from './client';

const data = (request) => request.then((r) => r.data);

export const osApi = {
  modules: () => data(api.get('/os/modules')),
  home: (today) => data(api.get('/os/home', { params: { today } })),
  records: (kind) => data(api.get(`/os/records/${kind}`)),
  addRecord: (kind, values) => data(api.post(`/os/records/${kind}`, { data: values })),
  saveRecord: (id, values) => data(api.put(`/os/records/item/${id}`, { data: values })),
  moveRecord: (id, status) => data(api.post(`/os/records/item/${id}/move`, { status })),
  deleteRecord: (id) => data(api.delete(`/os/records/item/${id}`)),
  upload: (file) => {
    const form = new FormData();
    form.append('file', file);
    return data(api.post('/os/files', form, { headers: { 'Content-Type': 'multipart/form-data' } }));
  },
  download: (id, key) => data(api.get(`/os/records/item/${id}/file/${key}`, { responseType: 'blob' })),
  export: (kind, params) => data(api.get(`/os/export/${kind}`, { params, responseType: 'blob' })),
  approvals: () => data(api.get('/os/approvals')),
  projects: () => data(api.get('/os/projects')),
  project: (id) => data(api.get(`/os/projects/${id}`)),
  saveProject: (id, body) => data(id ? api.put(`/os/projects/${id}`, body) : api.post('/os/projects', body)),
  saveCard: (project, id, body) => data(id ? api.put(`/os/projects/${project}/cards/${id}`, body) : api.post(`/os/projects/${project}/cards`, body)),
  moveCard: (project, id, column) => data(api.post(`/os/projects/${project}/cards/${id}/move`, { column })),
  deleteCard: (project, id) => data(api.delete(`/os/projects/${project}/cards/${id}`)),
  saveMilestone: (project, id, body) => data(id ? api.put(`/os/projects/${project}/milestones/${id}`, body) : api.post(`/os/projects/${project}/milestones`, body)),
  addSprint: (project, body) => data(api.post(`/os/projects/${project}/sprints`, body)),
  calendar: (month) => data(api.get('/os/calendar', { params: { month } })),
  attendance: (month) => data(api.get('/os/attendance', { params: { month } })),
  checkIn: (today) => data(api.post('/os/attendance/check-in', null, { params: { today } })),
  checkOut: () => data(api.post('/os/attendance/check-out')),
  search: (q) => data(api.get('/os/search', { params: { q } })),
  reports: () => data(api.get('/os/reports')),
  audit: () => data(api.get('/os/audit')),
};

export const aiApi = {
  status: () => data(api.get('/os/ai/status')),
  ask: (body) => data(api.post('/os/ai/jobs', body)),
  jobs: () => data(api.get('/os/ai/jobs')),
  review: () => data(api.get('/os/ai/review')),
  cancel: (id) => data(api.post(`/os/ai/jobs/${id}/cancel`)),
  submit: (id, text) => data(api.post(`/os/ai/jobs/${id}/submit`, { text })),
  decide: (id, body) => data(api.post(`/os/ai/jobs/${id}/review`, body)),
  preference: (text) => data(api.put('/os/ai/preference', { text })),
  rate: (id, rating) => data(api.post(`/os/ai/jobs/${id}/rating`, { rating })),
  dataset: () => data(api.get('/os/ai/dataset', { responseType: 'blob' })),
  tasks: (id, tasks) => data(api.post(`/os/ai/jobs/${id}/tasks`, { tasks })),
  content: (id, body) => data(api.post(`/os/ai/jobs/${id}/content`, body)),
};
