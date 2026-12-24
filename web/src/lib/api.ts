import type { TokenPairResponse, UserProfile } from "../types/api";

export const API_BASE_URL =
  (import.meta.env.VITE_API_BASE_URL as string | undefined)?.replace(/\/$/, "") ||
  "http://localhost:8000/api/v1";

const ACCESS_TOKEN_KEY = "lok_access_token";
const REFRESH_TOKEN_KEY = "lok_refresh_token";
const USER_KEY = "lok_user";

export class ApiError extends Error {
  status: number;

  constructor(status: number, message: string) {
    super(message);
    this.name = "ApiError";
    this.status = status;
  }
}

export function getStoredAccessToken(): string | null {
  return localStorage.getItem(ACCESS_TOKEN_KEY);
}

export function getStoredRefreshToken(): string | null {
  return localStorage.getItem(REFRESH_TOKEN_KEY);
}

export function getStoredUser(): UserProfile | null {
  const raw = localStorage.getItem(USER_KEY);
  if (!raw) return null;
  try {
    return JSON.parse(raw) as UserProfile;
  } catch {
    return null;
  }
}

export function saveAuthSession(pair: TokenPairResponse): void {
  localStorage.setItem(ACCESS_TOKEN_KEY, pair.access_token);
  localStorage.setItem(REFRESH_TOKEN_KEY, pair.refresh_token);
  localStorage.setItem(USER_KEY, JSON.stringify(pair.user));
}

export function saveStoredUser(user: UserProfile): void {
  localStorage.setItem(USER_KEY, JSON.stringify(user));
}

export function clearAuthSession(): void {
  localStorage.removeItem(ACCESS_TOKEN_KEY);
  localStorage.removeItem(REFRESH_TOKEN_KEY);
  localStorage.removeItem(USER_KEY);
}

function extractErrorMessage(data: unknown, fallback: string): string {
  if (!data || typeof data !== "object") return fallback;
  const detail = (data as { detail?: unknown }).detail;
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail)) {
    const msgs = detail
      .map((item) => {
        if (item && typeof item === "object" && "msg" in item) {
          return String((item as { msg: unknown }).msg);
        }
        return null;
      })
      .filter((m): m is string => Boolean(m));
    if (msgs.length > 0) return msgs.join(" ");
  }
  return fallback;
}

let pendingRefresh: Promise<boolean> | null = null;

async function attemptTokenRefresh(): Promise<boolean> {
  if (pendingRefresh) return pendingRefresh;
  const refreshToken = getStoredRefreshToken();
  if (!refreshToken) return false;

  pendingRefresh = (async () => {
    try {
      const response = await fetch(`${API_BASE_URL}/auth/refresh`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ refresh_token: refreshToken }),
      });
      if (!response.ok) return false;
      const data = (await response.json()) as TokenPairResponse;
      saveAuthSession(data);
      return true;
    } catch {
      return false;
    } finally {
      pendingRefresh = null;
    }
  })();

  return pendingRefresh;
}

export interface ApiRequestOptions extends RequestInit {
  auth?: boolean;
}

export async function apiRequest<T>(
  path: string,
  options: ApiRequestOptions = {}
): Promise<T> {
  const { auth = true, headers: rawHeaders, body, ...rest } = options;
  const isFormData = body instanceof FormData;

  const makeHeaders = (): Headers => {
    const headers = new Headers(rawHeaders);
    if (body !== undefined && !isFormData && !headers.has("Content-Type")) {
      headers.set("Content-Type", "application/json");
    }
    if (auth) {
      const token = getStoredAccessToken();
      if (token) {
        headers.set("Authorization", `Bearer ${token}`);
      }
    }
    return headers;
  };

  const url = `${API_BASE_URL}${path.startsWith("/") ? path : `/${path}`}`;
  let response = await fetch(url, { ...rest, body, headers: makeHeaders() });

  // Automatic one-time token refresh on 401 for authenticated endpoints
  const canRefresh =
    auth &&
    response.status === 401 &&
    !path.startsWith("/auth/login") &&
    !path.startsWith("/auth/refresh") &&
    !path.startsWith("/auth/register") &&
    Boolean(getStoredRefreshToken());

  if (canRefresh) {
    const refreshed = await attemptTokenRefresh();
    if (refreshed) {
      response = await fetch(url, { ...rest, body, headers: makeHeaders() });
    } else {
      clearAuthSession();
      window.dispatchEvent(new Event("lok:unauthorized"));
    }
  }

  if (!response.ok) {
    let errorData: unknown = null;
    try {
      errorData = await response.json();
    } catch {
      // Response had no JSON body
    }
    throw new ApiError(
      response.status,
      extractErrorMessage(errorData, `Request failed (${response.status})`)
    );
  }

  if (response.status === 204) {
    return undefined as T;
  }

  return (await response.json()) as T;
}
