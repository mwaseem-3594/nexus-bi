
import { apiRequest } from "./api";
import { getCsrfToken, setSessionAccessToken } from "./session";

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

export { getCsrfToken };

export async function login(
  credentials: LoginCredentials
): Promise<LoginResponse> {
  const response = await apiRequest<LoginResponse>(
    "/api/v1/auth/login",
    {
      method: "POST",
      body: JSON.stringify(credentials),
    }
  );

  setSessionAccessToken(response.data.access_token);

  return response;
}

export async function logout(
  csrfToken: string
): Promise<void> {
  if (!csrfToken) {
    throw new Error("CSRF token is missing. Cannot safely log out.");
  }

  await apiRequest("/api/v1/auth/logout", {
    method: "POST",
    headers: {
      "X-CSRF-Token": csrfToken,
    },
  });

  setSessionAccessToken(null);
}
