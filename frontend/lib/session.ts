
const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

export interface SessionResponse {
  data: {
    access_token: string;
    token_type: "bearer";
    expires_in: number;
  };
}

let currentAccessToken: string | null = null;

let sessionGeneration = 0;

let refreshPromise: {
  generation: number;
  promise: Promise<string>;
} | null = null;

const listeners = new Set<(token: string | null) => void>();

function notifyListeners() {
  listeners.forEach((listener) => listener(currentAccessToken));
}

export function getAccessToken(): string | null {
  return currentAccessToken;
}

export function setSessionAccessToken(token: string | null): void {
  sessionGeneration += 1;
  currentAccessToken = token;
  notifyListeners();
}

export function subscribeToAccessToken(
  listener: (token: string | null) => void
): () => void {
  listeners.add(listener);

  return () => {
    listeners.delete(listener);
  };
}

export function getCsrfToken(): string {
  if (typeof document === "undefined") {
    return "";
  }

  const cookie = document.cookie
    .split("; ")
    .find((item) => item.startsWith("nexus_bi_csrf="));

  return cookie
    ? decodeURIComponent(
        cookie.substring("nexus_bi_csrf=".length)
      )
    : "";
}

export async function refreshSessionAccessToken(
  rejectedToken?: string
): Promise<string> {
  // Another request may already have refreshed this token.
  if (
    rejectedToken &&
    currentAccessToken &&
    currentAccessToken !== rejectedToken
  ) {
    return currentAccessToken;
  }

  const generation = sessionGeneration;

  // Share only a refresh started under the current session generation.
  if (refreshPromise?.generation === generation) {
    return refreshPromise.promise;
  }

  const promise = Promise.resolve()
    .then(async () => {
      try {
        const csrfToken = getCsrfToken();

        if (!csrfToken) {
          throw new Error(
            "No CSRF cookie found. Please log in again."
          );
        }

        const response = await fetch(
          `${API_BASE_URL}/api/v1/auth/refresh`,
          {
            method: "POST",
            headers: {
              "X-CSRF-Token": csrfToken,
            },
            credentials: "include",
          }
        );

        const result = await response.json().catch(() => null);

        if (!response.ok) {
          throw new Error(
            result?.error?.message ||
            result?.detail ||
            result?.message ||
            `Session refresh failed: ${response.status}`
          );
        }

        const newToken = result?.data?.access_token;

        if (typeof newToken !== "string" || !newToken) {
          throw new Error(
            "The server returned an invalid access token."
          );
        }

        // Do not allow an older refresh to overwrite a newer session.
        if (generation !== sessionGeneration) {
          if (currentAccessToken) {
            return currentAccessToken;
          }

          throw new Error(
            "The session changed while it was being refreshed."
          );
        }

        currentAccessToken = newToken;
        notifyListeners();

        return newToken;
      } catch (error: unknown) {
        // Clear the token only if this refresh still owns the session.
        if (generation === sessionGeneration) {
          currentAccessToken = null;
          notifyListeners();
        }

        throw error;
      }
    })
    .finally(() => {
      // An older refresh must not clear a newer refresh promise.
      if (refreshPromise?.promise === promise) {
        refreshPromise = null;
      }
    });

  refreshPromise = {
    generation,
    promise,
  };

  return promise;
}