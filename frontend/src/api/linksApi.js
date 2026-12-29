import api from './client';

export const linksApi = {
  processLink: async (url) => {
    const response = await api.post('/process-link', { url });
    return response.data;
  },
};
