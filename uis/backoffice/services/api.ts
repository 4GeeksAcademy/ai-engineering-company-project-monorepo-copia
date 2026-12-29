/**
 * API base URL, derived from NEXT_PUBLIC_API_URL.
 */
export const API_URL = (process.env.NEXT_PUBLIC_API_URL ?? "").replace(/\/+$/, "");

/**
 * Returns an authorization header object if a token exists in localStorage.
 * @param extra - Additional headers to include.
 */
export function getAuthHeaders(
  extra: Record<string, string> = {},
): Record<string, string> {
  if (typeof window === "undefined") return extra;
  const token = localStorage.getItem("access_token");
  if (!token) return extra;
  return { ...extra, Authorization: `Bearer ${token}` };
}

/**
 * Extracts a human-readable error message from an unknown error value.
 * @param cause - The caught error value.
 * @param fallback - Default message if cause is not an Error instance.
 */
export function extractErrorMessage(cause: unknown, fallback: string): string {
  return cause instanceof Error ? cause.message : fallback;
}