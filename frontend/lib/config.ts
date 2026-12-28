const configuredApiUrl = process.env.NEXT_PUBLIC_API_URL?.trim();

if (process.env.NODE_ENV === "production" && !configuredApiUrl) {
  throw new Error(
    "NEXT_PUBLIC_API_URL must be explicitly configured in production."
  );
}

const apiUrl = configuredApiUrl || "http://localhost:8000";

let parsedApiUrl: URL;

try {
  parsedApiUrl = new URL(apiUrl);
} catch {
  throw new Error(
    "NEXT_PUBLIC_API_URL must be a valid absolute HTTP or HTTPS URL."
  );
}

if (
  !["http:", "https:"].includes(parsedApiUrl.protocol) ||
  !parsedApiUrl.hostname ||
  parsedApiUrl.username ||
  parsedApiUrl.password ||
  parsedApiUrl.pathname !== "/" ||
  parsedApiUrl.search ||
  parsedApiUrl.hash
) {
  throw new Error(
    "NEXT_PUBLIC_API_URL must contain only an HTTP or HTTPS origin, without credentials, paths, query strings, or fragments."
  );
}

if (
  process.env.NODE_ENV === "production" &&
  parsedApiUrl.protocol !== "https:"
) {
  throw new Error(
    "Production requires NEXT_PUBLIC_API_URL to use HTTPS."
  );
}

export const API_BASE_URL = parsedApiUrl.origin;