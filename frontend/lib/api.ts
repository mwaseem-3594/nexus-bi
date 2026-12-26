﻿
import {
  getAccessToken,
  refreshSessionAccessToken,
} from "./session";

const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

type ApiOptions = RequestInit & {
  accessToken?: string;
};

function getErrorMessage(
  data: unknown,
  fallback: string
): string {
  if (!data || typeof data !== "object") {
    return fallback;
  }

  const result = data as {
    detail?: unknown;
    message?: unknown;
    error?: { message?: unknown };
  };

  if (typeof result.error?.message === "string") {
    return result.error.message;
  }

  if (typeof result.detail === "string") {
    return result.detail;
  }

  if (typeof result.message === "string") {
    return result.message;
  }

  return fallback;
}

function shouldRefresh(endpoint: string): boolean {
  return !endpoint.startsWith("/api/v1/auth/");
}

function createHeaders(
  options: ApiOptions,
  token: string | null
): Headers {
  const headers = new Headers(options.headers);

  if (
    options.body &&
    !(options.body instanceof FormData)
  ) {
    headers.set("Content-Type", "application/json");
  }

  if (token) {
    headers.set("Authorization", `Bearer ${token}`);
  } else {
    headers.delete("Authorization");
  }

  return headers;
}

async function executeRequest(
  endpoint: string,
  options: ApiOptions,
  token: string | null
): Promise<Response> {
  const requestOptions = { ...options };
  delete requestOptions.accessToken;
  delete requestOptions.headers;

  return fetch(`${API_BASE_URL}${endpoint}`, {
    ...requestOptions,
    headers: createHeaders(options, token),
    credentials: "include",
  });
}

export async function apiRequest<T>(
  endpoint: string,
  options: ApiOptions = {}
): Promise<T> {
  const originalToken =
    getAccessToken() || options.accessToken || null;

  let response = await executeRequest(
    endpoint,
    options,
    originalToken
  );

  if (
    response.status === 401 &&
    originalToken &&
    shouldRefresh(endpoint)
  ) {
    const newToken = await refreshSessionAccessToken(
      originalToken
    );

    response = await executeRequest(
      endpoint,
      options,
      newToken
    );
  }

  const data = await response.json().catch(() => null);

  if (!response.ok) {
    throw new Error(
      getErrorMessage(data, `API Error: ${response.status}`)
    );
  }

  return data as T;
}

export async function apiDownload(
  endpoint: string,
  accessToken?: string
): Promise<Blob> {
  const originalToken =
    getAccessToken() || accessToken || null;

  const options: ApiOptions = {
    method: "GET",
  };

  let response = await executeRequest(
    endpoint,
    options,
    originalToken
  );

  if (
   response.status === 401 &&
   originalToken &&
   shouldRefresh(endpoint)
   ) {
    const newToken = await refreshSessionAccessToken(
      originalToken
    );

    response = await executeRequest(
      endpoint,
      options,
      newToken
    );
  }

  if (!response.ok) {
    const data = await response.json().catch(() => null);

    throw new Error(
      getErrorMessage(
        data,
        `Download failed: ${response.status}`
      )
    );
  }

  return response.blob();
}
