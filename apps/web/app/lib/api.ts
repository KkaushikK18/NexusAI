export class ApiError extends Error {
  status: number;

  constructor(message: string, status: number) {
    super(message);
    this.name = "ApiError";
    this.status = status;
  }
}

type RequestOptions = {
  method?: "GET" | "POST" | "PUT" | "DELETE";
  body?: unknown;
  signal?: AbortSignal;
};

export function spacePath(space: string, suffix = ""): string {
  return `/api/v1/workspaces/${space}${suffix}`;
}

export const SESSION_EXPIRED = "nexus:session-expired";

export async function sessionFetch(
  path: string,
  options?: RequestInit,
): Promise<Response> {
  const response = await fetch(path, { cache: "no-store", ...options });
  if (response.status === 401) window.dispatchEvent(new Event(SESSION_EXPIRED));
  return response;
}

export async function request<T>(
  path: string,
  { method = "GET", body, signal }: RequestOptions = {},
): Promise<T> {
  const response = await sessionFetch(path, {
    method,
    headers: {
      ...(body === undefined ? {} : { "Content-Type": "application/json" }),
    },
    body: body === undefined ? undefined : JSON.stringify(body),
    signal,
    cache: "no-store",
  });
  if (!response.ok) {
    const payload = (await response.json().catch(() => null)) as {
      detail?: unknown;
    } | null;
    throw new ApiError(
      typeof payload?.detail === "string"
        ? payload.detail
        : `Request failed (HTTP ${response.status}).`,
      response.status,
    );
  }
  return (response.status === 204 ? undefined : await response.json()) as T;
}

export function errorText(error: unknown, fallback: string): string {
  if (error instanceof ApiError) return error.message;
  if (error instanceof Error && error.message) return error.message;
  return fallback;
}

/**
 * Reads a server-sent event stream of JSON frames and hands each parsed frame
 * to the caller. Used by the investigation and chat endpoints.
 */
export async function streamJson<T>(
  path: string,
  options: RequestOptions & { onEvent: (event: T) => void },
): Promise<void> {
  const { body, signal, onEvent } = options;
  const response = await sessionFetch(path, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
    },
    body: JSON.stringify(body ?? {}),
    signal,
  });
  if (!response.ok || !response.body) {
    const payload = (await response.json().catch(() => null)) as {
      detail?: unknown;
    } | null;
    throw new ApiError(
      typeof payload?.detail === "string"
        ? payload.detail
        : "Could not start the stream. Check workspace access.",
      response.status,
    );
  }
  const reader = response.body.pipeThrough(new TextDecoderStream()).getReader();
  let buffer = "";
  while (true) {
    const { value, done } = await reader.read();
    if (done) break;
    buffer += value;
    let boundary = buffer.indexOf("\n\n");
    while (boundary >= 0) {
      const frame = buffer.slice(0, boundary);
      buffer = buffer.slice(boundary + 2);
      const data = frame.split("\n").find((line) => line.startsWith("data: "));
      if (data) onEvent(JSON.parse(data.slice(6)) as T);
      boundary = buffer.indexOf("\n\n");
    }
  }
}
