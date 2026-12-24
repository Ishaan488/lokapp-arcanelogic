import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useState,
  type ReactNode,
} from "react";
import {
  apiRequest,
  clearAuthSession,
  getStoredAccessToken,
  getStoredUser,
  saveAuthSession,
  saveStoredUser,
} from "../lib/api";
import type { TokenPairResponse, UserProfile } from "../types/api";

interface RegisterInput {
  full_name: string;
  email: string;
  phone?: string;
  password: string;
}

interface AuthContextValue {
  user: UserProfile | null;
  isLoading: boolean;
  login: (email: string, password: string) => Promise<UserProfile>;
  register: (input: RegisterInput) => Promise<UserProfile>;
  logout: () => Promise<void>;
  refreshProfile: () => Promise<void>;
}

const AuthContext = createContext<AuthContextValue | undefined>(undefined);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<UserProfile | null>(() => getStoredUser());
  const [isLoading, setIsLoading] = useState<boolean>(() =>
    Boolean(getStoredAccessToken())
  );

  const refreshProfile = useCallback(async () => {
    const token = getStoredAccessToken();
    if (!token) {
      setUser(null);
      setIsLoading(false);
      return;
    }
    try {
      const profile = await apiRequest<UserProfile>("/users/me");
      saveStoredUser(profile);
      setUser(profile);
    } catch {
      clearAuthSession();
      setUser(null);
    } finally {
      setIsLoading(false);
    }
  }, []);

  useEffect(() => {
    void refreshProfile();
  }, [refreshProfile]);

  useEffect(() => {
    const handleUnauthorized = () => {
      clearAuthSession();
      setUser(null);
    };
    window.addEventListener("lok:unauthorized", handleUnauthorized);
    return () => window.removeEventListener("lok:unauthorized", handleUnauthorized);
  }, []);

  const login = useCallback(async (email: string, password: string) => {
    const pair = await apiRequest<TokenPairResponse>("/auth/login", {
      method: "POST",
      auth: false,
      body: JSON.stringify({ email, password }),
    });
    saveAuthSession(pair);
    setUser(pair.user);
    return pair.user;
  }, []);

  const register = useCallback(async (input: RegisterInput) => {
    const pair = await apiRequest<TokenPairResponse>("/auth/register", {
      method: "POST",
      auth: false,
      body: JSON.stringify({
        full_name: input.full_name,
        email: input.email,
        phone: input.phone || undefined,
        password: input.password,
      }),
    });
    saveAuthSession(pair);
    setUser(pair.user);
    return pair.user;
  }, []);

  const logout = useCallback(async () => {
    try {
      if (getStoredAccessToken()) {
        await apiRequest("/auth/logout", { method: "POST" });
      }
    } catch {
      // Clear local session regardless of server response
    } finally {
      clearAuthSession();
      setUser(null);
    }
  }, []);

  return (
    <AuthContext.Provider
      value={{ user, isLoading, login, register, logout, refreshProfile }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) {
    throw new Error("useAuth must be used within an AuthProvider.");
  }
  return ctx;
}
