import React, { createContext, useContext, useState, useEffect } from 'react';
import { authApi } from '../api/authApi';

const AuthContext = createContext(null);

export const AuthProvider = ({ children }) => {
  const [user, setUser] = useState(null);
  const [token, setToken] = useState(localStorage.getItem('edutrack_token'));
  const [loading, setLoading] = useState(true);

  const logout = async (serverRevoke = true) => {
    const currentToken = localStorage.getItem('edutrack_token');
    localStorage.removeItem('edutrack_token');
    setToken(null);
    setUser(null);
    if (serverRevoke && currentToken) {
      try {
        await authApi.logout(currentToken);
      } catch {
        // Ignore server errors during logout; local state is already cleared.
      }
    }
  };

  useEffect(() => {
    const fetchMe = async () => {
      if (token) {
        try {
          const userData = await authApi.getMe();
          setUser(userData);
        } catch (err) {
          console.warn("Session expired or invalid token:", err?.message || err);
          logout(false);
        }
      }
      setLoading(false);
    };
    fetchMe();
  }, [token]);

  useEffect(() => {
    const handleRevoked = () => {
      logout(false);
    };
    window.addEventListener('auth-revoked', handleRevoked);
    return () => window.removeEventListener('auth-revoked', handleRevoked);
  }, []);

  const login = async (username, password) => {
    const data = await authApi.login(username, password);
    localStorage.setItem('edutrack_token', data.access_token);
    setToken(data.access_token);
    setUser(data.user);
    return data.user;
  };

  const value = {
    user,
    token,
    loading,
    login,
    logout,
    isAdmin: user?.role === 'admin',
    isEditor: user?.role === 'editor' || user?.role === 'admin',
    isViewer: !user || user?.role === 'viewer'
  };

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
};

export const useAuth = () => useContext(AuthContext);
