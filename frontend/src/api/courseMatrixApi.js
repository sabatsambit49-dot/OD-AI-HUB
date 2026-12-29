import api from './client';

export const fetchCourseMatrix = async () => {
  const response = await api.get('/course-matrix');
  return response.data;
};

export const fetchCities = async () => {
  const response = await api.get('/course-matrix/cities');
  return response.data;
};

export const addCollege = async (data) => {
  const response = await api.post('/course-matrix/colleges', data);
  return response.data;
};

export const deleteCollege = async (id) => {
  const response = await api.delete(`/course-matrix/colleges/${id}`);
  return response.data;
};
