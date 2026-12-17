import React, { createContext, useCallback, useContext, useEffect, useState } from 'react';
import { apiFetch, setCsrfToken } from '../lib/api';
import { UserPublic } from '../types/api';

interface AuthContextValue {
  user: UserPublic | null;
  loading: boolean;
  refreshUser: () => Promise<void>;
  login: (email: string, password: string) => Promise<UserPublic>;
  register: (data: {
    email: string;
    full_name: string;
    password: string;
    contact_preference: 'in_app' | 'email_only';
  }) => Promise<UserPublic>;
  logout: () => Promise<void>;
  hasRole: (role: string) => boolean;
}

const AuthContext = createContext<AuthContextValue | undefined>(undefined);

export const AuthProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [user, setUser] = useState<UserPublic | null>(null);
  const [loading, setLoading] = useState(true);

  const refreshUser = useCallback(async () => {
    try {
      const me = await apiFetch<UserPublic>('/auth/me');
      setCsrfToken(me.csrf_token);
      setUser(me);
    } catch {
      setCsrfToken(null);
      setUser(null);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void refreshUser();
  }, [refreshUser]);

  const login = async (email: string, password: string) => {
    const me = await apiFetch<UserPublic>('/auth/login', {
      method: 'POST',
      body: JSON.stringify({ email, password }),
    });
    setCsrfToken(me.csrf_token);
    setUser(me);
    return me;
  };

  const register = async (data: {
    email: string;
    full_name: string;
    password: string;
    contact_preference: 'in_app' | 'email_only';
  }) => {
    const me = await apiFetch<UserPublic>('/auth/register', {
      method: 'POST',
      body: JSON.stringify(data),
    });
    setCsrfToken(me.csrf_token);
    setUser(me);
    return me;
  };

  const logout = async () => {
    try {
      await apiFetch('/auth/logout', { method: 'POST' });
    } finally {
      setCsrfToken(null);
      setUser(null);
    }
  };

  const hasRole = useCallback(
    (role: string) => Boolean(user?.roles?.includes(role)),
    [user]
  );

  return (
    <AuthContext.Provider value={{ user, loading, refreshUser, login, register, logout, hasRole }}>
      {children}
    </AuthContext.Provider>
  );
};

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) {
    throw new Error('useAuth must be used inside AuthProvider');
  }
  return ctx;
}
