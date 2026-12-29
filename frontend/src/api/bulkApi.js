import api from './client';

const form = (file, extra = {}) => {
  const fd = new FormData();
  fd.append('file', file);
  Object.entries(extra).forEach(([k, v]) => fd.append(k, v));
  return fd;
};

// No manual Content-Type: the browser must add the multipart boundary itself.
const upload = { headers: { 'Content-Type': undefined }, timeout: 120000 };

export const bulkApi = {
  importCsv: async (file, updateExisting = false) =>
    (await api.post('/bulk/import-csv', form(file), { ...upload, params: { update_existing: updateExisting } })).data,
  exportFilteredInstitutions: async (filters = {}, limit = 10000) =>
    (await api.post('/bulk/export-institutions', filters, { params: { limit }, responseType: 'blob' })).data,
  validateCsv: async (file) => (await api.post('/bulk/validate', form(file), upload)).data,
  convertRaw: async (file, category, defaults, useAi = false) =>
    (await api.post(
      '/bulk/convert',
      form(file, { category, defaults: JSON.stringify(defaults || {}), use_ai: useAi ? 'true' : 'false' }),
      { ...upload, timeout: 300000 }
    )).data,
  aiStatus: async () => (await api.get('/bulk/ai-status')).data,
  downloadTemplate: async () => (await api.get('/bulk/template', { responseType: 'blob' })).data,
  downloadSectionTemplate: async (section) =>
    (await api.get(`/bulk/template/${encodeURIComponent(section)}`, { responseType: 'blob' })).data,

  listBin: async () => (await api.get('/bulk/recycle-bin')).data,
  importFromBin: async (name) =>
    (await api.post(`/bulk/recycle-bin/${encodeURIComponent(name)}/import`, null, { timeout: 120000 })).data,
  downloadBinFile: async (name) =>
    (await api.get(`/bulk/recycle-bin/${encodeURIComponent(name)}/download`, { responseType: 'blob' })).data,
  deleteBinFile: async (name) => (await api.delete(`/bulk/recycle-bin/${encodeURIComponent(name)}`)).data,

  deleteBatch: async (entityType, ids = null, deleteAll = false, districtId = null) =>
    (await api.post('/bulk/delete-batch', {
      entity_type: entityType,
      ids: ids,
      delete_all: deleteAll,
      district_id: districtId,
    })).data,
  previewDuplicates: async () => (await api.get('/bulk/duplicates-preview')).data,
  deduplicate: async () => (await api.post('/bulk/deduplicate')).data,
};

export const saveBlob = (blob, filename) => {
  const url = window.URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  window.URL.revokeObjectURL(url);
};

export const apiErrorMessage = (err, fallback) => {
  const detail = err?.response?.data?.detail;
  if (typeof detail === 'string') return detail;
  if (Array.isArray(detail)) return detail.map((d) => d.msg).join(', ');
  if (!err?.response) return `${fallback} (cannot reach the server: ${err?.message || 'network error'})`;
  return `${fallback} (HTTP ${err.response.status})`;
};
