import React, { createContext, useContext, useEffect, useState } from 'react';
import { useAuth } from './AuthContext';
import { osApi } from '../api/osApi';

const OsContext = createContext(null);

// Which modules this person can use, fetched once per sign-in.
export const OsProvider = ({ children }) => {
  const { user } = useAuth();
  const [info, setInfo] = useState(null);
  useEffect(() => {
    setInfo(null);
    if (user) osApi.modules().then(setInfo).catch(() => setInfo({ modules: {}, people: [], staff: false, admin: false, permissions: [] }));
  }, [user?.id]);
  return <OsContext.Provider value={info}>{children}</OsContext.Provider>;
};

export const useOs = () => useContext(OsContext);
