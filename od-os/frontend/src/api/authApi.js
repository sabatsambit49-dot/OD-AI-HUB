import api from './client';

export const authApi = {
  login: async (username, password, otp = '') => {
    const response = await api.post('/auth/login', { username, password, otp });
    return response.data;
  },
  register: async (userData) => {
    const response = await api.post('/auth/register', userData);
    return response.data;
  },
  changePassword: async (current_password, new_password) => {
    const response = await api.post('/auth/change-password', { current_password, new_password });
    return response.data;
  },
  getMe: async () => {
    const response = await api.get('/auth/me');
    return response.data;
  }
};
