import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from "react";

import { ApiError, apiRequest, getToken, setToken } from "../api/client";
import type { Me } from "../api/types";

type AuthState = {
  me: Me | null;
  loading: boolean;
  error: string | null;
  login: (email: string) => Promise<void>;
  bootstrap: (email: string, fullName: string, role: string) => Promise<void>;
  logout: () => void;
  hasPermission: (code: string) => boolean;
  refreshMe: () => Promise<void>;
};

const AuthContext = createContext<AuthState | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [me, setMe] = useState<Me | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const refreshMe = useCallback(async () => {
    const token = getToken();
    if (!token) {
      setMe(null);
      return;
    }
    const profile = await apiRequest<Me>("/v1/me");
    setMe(profile);
  }, []);

  useEffect(() => {
    let cancelled = false;
    (async () => {
      try {
        await refreshMe();
      } catch (err) {
        if (!cancelled) {
          setToken(null);
          setMe(null);
          if (err instanceof ApiError && err.status !== 401) {
            setError(err.message);
          }
        }
      } finally {
        if (!cancelled) setLoading(false);
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [refreshMe]);

  const login = useCallback(async (email: string) => {
    setError(null);
    const result = await apiRequest<{ access_token: string }>("/v1/dev/login", {
      body: { email },
      token: null,
    });
    setToken(result.access_token);
    await refreshMe();
  }, [refreshMe]);

  const bootstrap = useCallback(
    async (email: string, fullName: string, role: string) => {
      setError(null);
      const result = await apiRequest<{ access_token: string }>("/v1/dev/bootstrap", {
        body: { email, full_name: fullName, role },
        token: null,
      });
      setToken(result.access_token);
      await refreshMe();
    },
    [refreshMe],
  );

  const logout = useCallback(() => {
    setToken(null);
    setMe(null);
  }, []);

  const hasPermission = useCallback(
    (code: string) => Boolean(me?.permissions.includes(code)),
    [me],
  );

  const value = useMemo(
    () => ({ me, loading, error, login, bootstrap, logout, hasPermission, refreshMe }),
    [me, loading, error, login, bootstrap, logout, hasPermission, refreshMe],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthState {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used within AuthProvider");
  return ctx;
}
