import React, { createContext, useContext, useEffect, useState } from 'react';
import { api, getToken, setToken } from '../api/client';

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [meta, setMeta] = useState(null);
  const [loading, setLoading] = useState(true);

  const loadInitial = async () => {
    try {
      const metaData = await api.getMeta();
      setMeta(metaData);
      if (getToken()) {
        const me = await api.me();
        setUser(me.user);
      }
    } catch {
      setToken(null);
      setUser(null);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadInitial();
  }, []);

  const login = async (email, password) => {
    const res = await api.login(email, password);
    setToken(res.token);
    setUser(res.user);
    return res.user;
  };

  const verifyOtpAndSignIn = async (phone, code) => {
    const res = await api.verifyOtp(phone, code);
    if (!res.needs_registration && res.token && res.user) {
      setToken(res.token);
      setUser(res.user);
    }
    return res;
  };

  const registerWithPhone = async (payload) => {
    const res = await api.registerWithPhone(payload);
    setToken(res.token);
    setUser(res.user);
    return res.user;
  };

  const recoverAccount = async (payload) => {
    const res = await api.recoverAccount(payload);
    setToken(res.token);
    setUser(res.user);
    return res.user;
  };

  const register = async (payload) => {
    const res = await api.register(payload);
    setToken(res.token);
    setUser(res.user);
    return res.user;
  };

  const refreshUser = async () => {
    if (!getToken()) return null;
    const res = await api.me();
    setUser(res.user);
    return res.user;
  };

  const updatePreferences = async (payload) => {
    const res = await api.updateAccountPreferences(payload);
    setUser(res.user);
    return res.user;
  };

  const deactivateAccount = async () => {
    await api.deactivateAccount();
    setToken(null);
    setUser(null);
  };

  const switchJourney = async (role, donorData = null) => {
    const res = await api.switchRole({ role, donor_data: donorData });
    setToken(res.token);
    setUser(res.user);
    return res.user;
  };

  const logout = () => {
    setToken(null);
    setUser(null);
  };

  return (
    <AuthContext.Provider
      value={{
        user,
        meta,
        loading,
        login,
        verifyOtpAndSignIn,
        registerWithPhone,
        recoverAccount,
        register,
        logout,
        refreshUser,
        updatePreferences,
        switchJourney,
        deactivateAccount,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  return useContext(AuthContext);
}
