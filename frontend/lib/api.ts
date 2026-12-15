// Typed fetch wrapper for the AI Lecturer backend.
// Configure the backend URL via NEXT_PUBLIC_API_BASE in .env.local.
// Default: port 2623. Port 8000 is reserved for the local Claude proxy.

const BASE =
  process.env.NEXT_PUBLIC_API_BASE ?? "http://localhost:2623/api/v1";

const TOKEN_KEY = "ail_token";

export function getToken(): string | null {
  if (typeof window === "undefined") return null;
  return window.localStorage.getItem(TOKEN_KEY);
}
export function setToken(token: string) {
  window.localStorage.setItem(TOKEN_KEY, token);
}
export function clearToken() {
  window.localStorage.removeItem(TOKEN_KEY);
}

export class ApiError extends Error {
  code: string;
  status: number;
  problems?: string[];
  constructor(status: number, code: string, message: string, problems?: string[]) {
    super(message);
    this.status = status;
    this.code = code;
    this.problems = problems;
  }
}

type Options = {
  method?: string;
  body?: unknown;
  headers?: Record<string, string>;
  raw?: boolean; // skip JSON parsing (for blobs)
};

async function request<T>(path: string, opts: Options = {}): Promise<T> {
  const headers: Record<string, string> = { ...(opts.headers ?? {}) };
  const token = getToken();
  if (token) headers["Authorization"] = `Bearer ${token}`;

  let body: BodyInit | undefined;
  if (opts.body instanceof FormData) {
    body = opts.body;
  } else if (opts.body !== undefined) {
    headers["Content-Type"] = "application/json";
    body = JSON.stringify(opts.body);
  }

  const res = await fetch(`${BASE}${path}`, {
    method: opts.method ?? (opts.body ? "POST" : "GET"),
    headers,
    body,
  });

  if (opts.raw) {
    if (!res.ok) await throwApiError(res);
    return res as unknown as T;
  }

  if (res.status === 204) return undefined as T;

  const data = await res.json().catch(() => null);
  if (!res.ok) {
    const err = data?.error ?? {};
    // a 401 means the session expired — drop the stale token
    if (res.status === 401) clearToken();
    throw new ApiError(
      res.status,
      err.code ?? "error",
      err.message ?? "Something went wrong.",
      err.problems
    );
  }
  return data as T;
}

async function throwApiError(res: Response): Promise<never> {
  const data = await res.json().catch(() => null);
  const err = data?.error ?? {};
  throw new ApiError(res.status, err.code ?? "error", err.message ?? "Request failed.");
}

export const api = {
  get: <T>(p: string) => request<T>(p),
  post: <T>(p: string, body?: unknown) => request<T>(p, { method: "POST", body }),
  patch: <T>(p: string, body?: unknown) => request<T>(p, { method: "PATCH", body }),
  put: <T>(p: string, body?: unknown) => request<T>(p, { method: "PUT", body }),
  del: <T>(p: string) => request<T>(p, { method: "DELETE" }),
  upload: <T>(p: string, file: File, fields: Record<string, string> = {}) => {
    const fd = new FormData();
    for (const [k, v] of Object.entries(fields)) fd.append(k, v);
    fd.append("file", file);
    return request<T>(p, { method: "POST", body: fd });
  },
  // download a file (CSV export) as a blob
  blob: async (p: string): Promise<Blob> => {
    const res = await request<Response>(p, { raw: true });
    return res.blob();
  },
  base: BASE,
};

/**
 * Stream a grounded AI answer over SSE. The backend emits `sources`, `delta`,
 * `error`, and `done` events. Returns a cancel function.
 */
export function streamChat(
  body: {
    chapter_id: number;
    session_id: string;
    slide_index: number;
    question: string;
  },
  handlers: {
    onSources?: (sources: string[]) => void;
    onDelta?: (text: string) => void;
    onError?: (message: string) => void;
    onDone?: () => void;
  }
): () => void {
  const controller = new AbortController();
  const token = getToken();

  (async () => {
    try {
      const res = await fetch(`${BASE}/chat/ask`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          ...(token ? { Authorization: `Bearer ${token}` } : {}),
        },
        body: JSON.stringify(body),
        signal: controller.signal,
      });

      if (!res.ok || !res.body) {
        const data = await res.json().catch(() => null);
        handlers.onError?.(
          data?.error?.message ?? "AI Q&A is temporarily unavailable."
        );
        return;
      }

      const reader = res.body.getReader();
      const decoder = new TextDecoder();
      let buffer = "";

      while (true) {
        const { done, value } = await reader.read();
        if (done) break;
        buffer += decoder.decode(value, { stream: true });

        // SSE frames are separated by a blank line
        const frames = buffer.split("\n\n");
        buffer = frames.pop() ?? "";
        for (const frame of frames) {
          const lines = frame.split("\n");
          let event = "message";
          let dataStr = "";
          for (const line of lines) {
            if (line.startsWith("event:")) event = line.slice(6).trim();
            else if (line.startsWith("data:")) dataStr += line.slice(5).trim();
          }
          if (!dataStr) continue;
          let parsed: unknown;
          try {
            parsed = JSON.parse(dataStr);
          } catch {
            continue;
          }
          if (event === "sources") handlers.onSources?.(parsed as string[]);
          else if (event === "delta") handlers.onDelta?.(parsed as string);
          else if (event === "error") handlers.onError?.(parsed as string);
          else if (event === "done") handlers.onDone?.();
        }
      }
      handlers.onDone?.();
    } catch (e) {
      if ((e as Error).name !== "AbortError") {
        handlers.onError?.("Connection lost. Please try again.");
      }
    }
  })();

  return () => controller.abort();
}
