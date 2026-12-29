import api from './client';

const data = (request) => request.then((r) => r.data);

export const workApi = {
  me: () => data(api.get('/work/me')),
  tasks: (scope) => data(api.get('/work/tasks', { params: { scope } })),
  addTask: (body) => data(api.post('/work/tasks', body)),
  updateTask: (id, body) => data(api.patch(`/work/tasks/${id}`, body)),
  deleteTask: (id) => data(api.delete(`/work/tasks/${id}`)),
  dashboard: (params) => data(api.get('/work/dashboard', { params })),
  overview: () => data(api.get('/work/overview')),
  bugs: () => data(api.get('/work/bugs')),
  addBug: (body) => data(api.post('/work/bugs', body)),
  updateBug: (id, body) => data(api.patch(`/work/bugs/${id}`, body)),
  deleteBug: (id) => data(api.delete(`/work/bugs/${id}`)),
  comment: (id, body) => data(api.post(`/work/bugs/${id}/comments`, { body })),
  taskComment: (id, body) => data(api.post(`/work/tasks/${id}/comments`, { body })),
  notifications: () => data(api.get('/work/notifications')),
  readNotification: (id) => data(api.post(`/work/notifications/${id}/read`)),
  readAllNotifications: () => data(api.post('/work/notifications/read-all')),
  setup: () => data(api.get('/work/setup')),
  addPerson: (body) => data(api.post('/work/people', body)),
  setMembership: (userId, body) => data(api.put(`/work/people/${userId}/membership`, body)),
  removeMembership: (id) => data(api.delete(`/work/memberships/${id}`)),
  addTeam: (body) => data(api.post('/work/teams', body)),
  deleteTeam: (id) => data(api.delete(`/work/teams/${id}`)),
  addRole: (body) => data(api.post('/work/roles', body)),
  updateRole: (id, body) => data(api.put(`/work/roles/${id}`, body)),
  deleteRole: (id) => data(api.delete(`/work/roles/${id}`)),
};
