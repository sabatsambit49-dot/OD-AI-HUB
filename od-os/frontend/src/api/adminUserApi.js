import api from './client';

export const adminUserApi = {
  fetchActiveUsers: async () => {
    const response = await api.get('/admin/users/active');
    return response.data;
  },
  revokeUserSession: async (jti) => {
    const response = await api.post('/admin/users/revoke', { jti });
    return response.data;
  },
  revokeAllUserSessions: async (userId) => {
    const response = await api.post(`/admin/users/revoke-all/${userId}`);
    return response.data;
  },
  fetchAllUsersWithStatus: async () => {
    const response = await api.get('/admin/users/all');
    return response.data;
  },
  fetchPendingUsers: async () => {
    const response = await api.get('/admin/users/pending');
    return response.data;
  },
  approveUser: async (userId, role) => {
    const response = await api.post(`/admin/users/${userId}/approve`, { role });
    return response.data;
  },
  changeUserRole: async (userId, role) => {
    const response = await api.put(`/admin/users/${userId}/role`, { role });
    return response.data;
  },
  setPassword: async (userId, password) => {
    const response = await api.post(`/admin/users/${userId}/password`, { password });
    return response.data;
  },
  deleteUserAccount: async (userId) => {
    const response = await api.delete(`/admin/users/${userId}`);
    return response.data;
  }
};
