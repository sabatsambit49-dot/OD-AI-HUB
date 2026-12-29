import api from './client';

export const programApi = {
  listPrograms: async (params = {}) => (await api.get('/programs', { params })).data,
  createProgram: async (data) => (await api.post('/programs', data)).data,
  updateProgram: async (id, data) => (await api.put(`/programs/${id}`, data)).data,
  deleteProgram: async (id) => (await api.delete(`/programs/${id}`)).data,
};
