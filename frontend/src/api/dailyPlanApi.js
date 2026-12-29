import api from './client';

const P = '/daily-plan';
const data = (r) => r.data;

export const dp = {
  get: (path, params) => api.get(P + path, { params }).then(data),
  post: (path, body, config) => api.post(P + path, body ?? {}, config).then(data),
  put: (path, body) => api.put(P + path, body).then(data),
  patch: (path, body) => api.patch(P + path, body).then(data),
  del: (path) => api.delete(P + path).then(data),
};
