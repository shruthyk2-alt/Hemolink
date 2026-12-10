import React, { createContext, useContext, useEffect, useState } from 'react';
import { api, getToken, setToken } from '../api/client';

const AuthContext = createContext(null);

const FALLBACK_META = {
  app_name: 'HEMOLINK',
  tagline: 'Connecting Lives, One Donation at a Time.',
  user_roles: ['Blood Requester', 'Blood Donor'],
  blood_groups: ['A+', 'A-', 'B+', 'B-', 'AB+', 'AB-', 'O+', 'O-'],
  blood_components: ['Whole Blood / RBC', 'Plasma', 'Platelets'],
  radius_options_km: [1, 3, 5, 10, 15],
  urgency_levels: ['Critical (Immediate)', 'Urgent (Within 4 hrs)', 'Standard (Within 24 hrs)'],
};

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [meta, setMeta] = useState(FALLBACK_META);
  // Only block initial render briefly when restoring an existing signed-in session token
  const [loading, setLoading] = useState(() => Boolean(getToken()));

  const loadInitial = async () => {
    api
      .getMeta()
      .then((metaData) => setMeta(metaData))
      .catch(() => {});

    const existingToken = getToken();
    if (!existingToken) {
      setLoading(false);
      return;
    }

    const timeoutId = setTimeout(() => setLoading(false), 6000);
    try {
      const me = await api.me();
      setUser(me.user);
    } catch {
      setToken(null);
      setUser(null);
    } finally {
      clearTimeout(timeoutId);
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

  const demoLogin = async (phone) => {
    const res = await api.demoLogin(phone);
    setToken(res.token);
    setUser(res.user);
    return res.user;
  };

  const verifyOtpAndSignIn = async (phone, code, otpToken = null) => {
    const res = await api.verifyOtp(phone, code, otpToken);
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
        demoLogin,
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
