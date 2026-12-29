import api from './client';

export const graphApi = {
  getInstitutionStats: async (institutionId) => {
    return (await api.get(`/graph-data/institution/${institutionId}`)).data;
  },
  getAggregateInstitutionStats: async (institutionIds, options = {}) => {
    const payload = {
      institution_ids: institutionIds,
      academic_year: options.academicYear || null,
      program_level: options.programLevel || null,
      stream: options.stream || null,
      sync_live: options.syncLive !== undefined ? options.syncLive : true,
    };
    return (await api.post('/graph-data/institutions/aggregate', payload)).data;
  },
  syncInstitutions2026_27: async (institutionIds) => {
    return (await api.post('/graph-data/institutions/sync-2026-27', { institution_ids: institutionIds })).data;
  },
  getBranchGraph: async (branchId) => {
    return (await api.get(`/graph-data/branch/${branchId}`)).data;
  },
  exportGraphCsv: async (graphPayload) => {
    return (await api.post('/graph-data/export', graphPayload, { responseType: 'blob' })).data;
  }
};
