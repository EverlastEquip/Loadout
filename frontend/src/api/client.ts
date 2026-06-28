// Typed fetch wrapper for the Loadout API.
// Same-origin session auth: we read Django's CSRF cookie and send it as
// X-CSRFToken on every unsafe request (MS9.5 hard rule — no JWT).

function getCookie(name: string): string | null {
  const match = document.cookie.match(new RegExp("(^|;\\s*)" + name + "=([^;]*)"));
  return match ? decodeURIComponent(match[2]) : null;
}

export class ApiError extends Error {
  status: number;
  data: unknown;
  constructor(status: number, data: unknown) {
    super(typeof data === "object" && data && "detail" in data ? String((data as any).detail) : `HTTP ${status}`);
    this.status = status;
    this.data = data;
  }
}

const UNSAFE = new Set(["POST", "PUT", "PATCH", "DELETE"]);

export async function api<T = unknown>(
  path: string,
  options: { method?: string; body?: unknown; params?: Record<string, unknown> } = {},
): Promise<T> {
  const method = (options.method ?? "GET").toUpperCase();
  let url = path.startsWith("/api") ? path : `/api${path}`;

  if (options.params) {
    const qs = new URLSearchParams();
    for (const [k, v] of Object.entries(options.params)) {
      if (v !== undefined && v !== null && v !== "") qs.append(k, String(v));
    }
    const s = qs.toString();
    if (s) url += `?${s}`;
  }

  const headers: Record<string, string> = { Accept: "application/json" };
  if (options.body !== undefined) headers["Content-Type"] = "application/json";
  if (UNSAFE.has(method)) {
    const token = getCookie("csrftoken");
    if (token) headers["X-CSRFToken"] = token;
  }

  const resp = await fetch(url, {
    method,
    headers,
    credentials: "same-origin",
    body: options.body !== undefined ? JSON.stringify(options.body) : undefined,
  });

  if (resp.status === 204) return undefined as T;

  const isJson = resp.headers.get("content-type")?.includes("application/json");
  const data = isJson ? await resp.json() : await resp.text();
  if (!resp.ok) throw new ApiError(resp.status, data);
  return data as T;
}

// Multipart upload (files): let the browser set the Content-Type boundary.
export async function apiUpload<T = unknown>(path: string, form: FormData): Promise<T> {
  const url = path.startsWith("/api") ? path : `/api${path}`;
  const headers: Record<string, string> = {};
  const token = getCookie("csrftoken");
  if (token) headers["X-CSRFToken"] = token;

  const resp = await fetch(url, { method: "POST", headers, credentials: "same-origin", body: form });
  const isJson = resp.headers.get("content-type")?.includes("application/json");
  const data = isJson ? await resp.json() : await resp.text();
  if (!resp.ok) throw new ApiError(resp.status, data);
  return data as T;
}
