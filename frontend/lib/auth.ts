import { apiRequest } from "./api";

export interface LoginResponse {
  data: {
    access_token: string;
    token_type: "bearer";
    expires_in: number;
  };
}

export interface LoginCredentials {
  email: string;
  password: string;
}

let refreshPromise: Promise<LoginResponse> | null = null;

export async function login(
  credentials: LoginCredentials
): Promise<LoginResponse> {
  return apiRequest<LoginResponse>("/api/v1/auth/login", {
    method: "POST",
    body: JSON.stringify(credentials),
  });
}

export function getCsrfToken(): string {
  if (typeof document === "undefined") {
    return "";
  }

  const cookie = document.cookie
    .split("; ")
    .find((item) => item.startsWith("nexus_bi_csrf="));

  return cookie
    ? decodeURIComponent(cookie.substring("nexus_bi_csrf=".length))
    : "";
}

export function refreshAccessToken(): Promise<LoginResponse> {
  if (!refreshPromise) {
    const csrfToken = getCsrfToken();

    if (!csrfToken) {
      return Promise.reject(
        new Error("No CSRF cookie found. Please log in again.")
      );
    }

    refreshPromise = apiRequest<LoginResponse>(
      "/api/v1/auth/refresh",
      {
        method: "POST",
        headers: {
          "X-CSRF-Token": csrfToken,
        },
      }
    ).finally(() => {
      refreshPromise = null;
    });
  }

  return refreshPromise;
}

export async function logout(csrfToken: string): Promise<void> {
  await apiRequest("/api/v1/auth/logout", {
    method: "POST",
    headers: {
      "X-CSRF-Token": csrfToken,
    },
  });
}
