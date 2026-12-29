import api from './client';

const data = (request) => request.then((r) => r.data);

export const marketingApi = {
  me: () => data(api.get('/marketing/me')),
  overview: (params) => data(api.get('/marketing/overview', { params })),
  content: (params) => data(api.get('/marketing/content', { params })),
  item: (id) => data(api.get(`/marketing/content/${id}`)),
  addContent: (body) => data(api.post('/marketing/content', body)),
  saveContent: (id, body) => data(api.put(`/marketing/content/${id}`, body)),
  move: (id, body) => data(api.post(`/marketing/content/${id}/move`, body)),
  deleteContent: (id) => data(api.delete(`/marketing/content/${id}`)),
  brands: () => data(api.get('/marketing/brands')),
  saveBrand: (id, body) => data(id ? api.put(`/marketing/brands/${id}`, body) : api.post('/marketing/brands', body)),
  deleteBrand: (id) => data(api.delete(`/marketing/brands/${id}`)),
  campaigns: () => data(api.get('/marketing/campaigns')),
  saveCampaign: (id, body) => data(id ? api.put(`/marketing/campaigns/${id}`, body) : api.post('/marketing/campaigns', body)),
  deleteCampaign: (id) => data(api.delete(`/marketing/campaigns/${id}`)),
  resources: () => data(api.get('/resources')),
  addTool: (body) => data(api.post('/resources/tools', body)),
  deleteTool: (id) => data(api.delete(`/resources/tools/${id}`)),
  addSnippet: (body) => data(api.post('/resources/snippets', body)),
  deleteSnippet: (id) => data(api.delete(`/resources/snippets/${id}`)),
};
