import type { Job, JobEvent, ServerInfo } from "./types";

async function read<T>(response: Response): Promise<T> {
  if (!response.ok) {
    const detail = await response.text();
    throw new Error(detail || `Request failed (${response.status})`);
  }
  return (await response.json()) as T;
}

export async function getInfo(): Promise<ServerInfo> {
  return read<ServerInfo>(await fetch("/api/info", { credentials: "same-origin" }));
}

export async function createJob(form: FormData): Promise<{ job_id: string }> {
  return read(await fetch("/api/jobs", { method: "POST", body: form, credentials: "same-origin" }));
}

export async function getJob(id: string): Promise<Job> {
  return read<Job>(await fetch(`/api/jobs/${encodeURIComponent(id)}`, { credentials: "same-origin" }));
}

export function downloadUrl(id: string, format: string): string {
  return `/api/jobs/${encodeURIComponent(id)}/download?format=${encodeURIComponent(format)}`;
}

export function zipUrl(id: string): string {
  return `/api/jobs/${encodeURIComponent(id)}/zip`;
}

export async function getSocketToken(): Promise<string> {
  const result = await read<{ token: string }>(
    await fetch("/api/auth/token", { method: "POST", credentials: "same-origin" }),
  );
  return result.token;
}

/** Subscribe to live job events. Returns an unsubscribe function. */
export async function subscribe(
  id: string,
  onEvent: (event: JobEvent) => void,
  onDisconnect: () => void,
): Promise<() => void> {
  let token = "";
  try {
    token = await getSocketToken();
  } catch {
    // Without auth configured the endpoint still answers; if it does not,
    // polling in the caller takes over.
  }
  const scheme = window.location.protocol === "https:" ? "wss" : "ws";
  const url = `${scheme}://${window.location.host}/ws/jobs/${encodeURIComponent(id)}${
    token ? `?token=${encodeURIComponent(token)}` : ""
  }`;
  const socket = new WebSocket(url);
  socket.onmessage = (event) => {
    try {
      onEvent(JSON.parse(event.data as string) as JobEvent);
    } catch {
      // Ignore malformed frames; REST polling remains authoritative.
    }
  };
  socket.onclose = onDisconnect;
  socket.onerror = onDisconnect;
  return () => {
    socket.onclose = null;
    socket.close();
  };
}
