import api from './client';

const data = (promise) => promise.then((r) => r.data);

export const catalogApi = {
  locations: (params) => data(api.get('/catalog/locations', { params })),
  usedDistricts: (params) => data(api.get('/catalog/locations/districts', { params })),

  cities: (params) => data(api.get('/catalog/cities', { params })),
  createCity: (body) => data(api.post('/catalog/cities', body)),
  updateCity: (id, body) => data(api.put(`/catalog/cities/${id}`, body)),
  deleteCity: (id) => data(api.delete(`/catalog/cities/${id}`)),

  courses: (params) => data(api.get('/catalog/courses', { params })),
  createCourse: (body) => data(api.post('/catalog/courses', body)),
  updateCourse: (id, body) => data(api.put(`/catalog/courses/${id}`, body)),
  deleteCourse: (id) => data(api.delete(`/catalog/courses/${id}`)),

  links: (params) => data(api.get('/catalog/institution-courses', { params })),
  createLink: (body) => data(api.post('/catalog/institution-courses', body)),
  updateLink: (id, body) => data(api.put(`/catalog/institution-courses/${id}`, body)),
  deleteLink: (id) => data(api.delete(`/catalog/institution-courses/${id}`)),

  branches: (linkId) => data(api.get(`/catalog/institution-courses/${linkId}/branches`)),
  createBranch: (linkId, name) => data(api.post(`/catalog/institution-courses/${linkId}/branches`, { name })),

  sessions: () => data(api.get('/catalog/sessions')),
  createSession: (body) => data(api.post('/catalog/sessions', body)),
  updateSession: (id, body) => data(api.put(`/catalog/sessions/${id}`, body)),
  deleteSession: (id) => data(api.delete(`/catalog/sessions/${id}`)),
};
