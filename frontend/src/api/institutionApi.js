import api from './client';

export const institutionApi = {
  getInstitutions: async (params = {}) => {
    return (await api.get('/institutions', { params })).data;
  },
  getFilterOptions: async () => {
    return (await api.get('/institutions/filters')).data;
  },
  getSourcesStatus: async () => {
    return (await api.get('/institutions/sources-status')).data;
  },
  syncOfficialData: async (fetchRemote = false) => {
    return (await api.post('/institutions/sync-official', null, { params: { fetch_remote: fetchRemote } })).data;
  },
  searchInstitutions: async (searchPayload) => {
    return (await api.post('/institutions/search', searchPayload)).data;
  },
  searchInstitutionsPaged: async (searchPayload, skip = 0, limit = 24) => {
    return (await api.post('/institutions/search-paged', searchPayload, { params: { skip, limit } })).data;
  },
  getMatchingIds: async (searchPayload, limit = 5000) => {
    return (await api.post('/institutions/matching-ids', searchPayload, { params: { limit } })).data;
  },
  getInstitutionDetail: async (id) => {
    return (await api.get(`/institutions/${id}`)).data;
  },
  getInstitutionDependencies: async (id) => {
    return (await api.get(`/institutions/${id}/dependencies`)).data;
  },
  getAuditLogs: async (params = {}) => {
    return (await api.get('/institutions/audit-logs', { params })).data;
  },
  createInstitution: async (data) => {
    return (await api.post('/institutions', data)).data;
  },
  updateInstitution: async (id, data) => {
    return (await api.put(`/institutions/${id}`, data)).data;
  },
  deleteInstitution: async (id) => {
    return (await api.delete(`/institutions/${id}`)).data;
  },
  exportInstitutionCsv: async (id) => {
    return (await api.get(`/bulk/export-institutions/${id}`, { responseType: 'blob' })).data;
  },
  exportFilteredInstitutionsCsv: async (filters = {}, limit = 10000) => {
    return (await api.post('/bulk/export-institutions', filters, { params: { limit }, responseType: 'blob' })).data;
  },
};
