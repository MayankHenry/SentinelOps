const API_URL = import.meta.env.VITE_API_URL || "http://localhost:8000";

const TOKEN_KEY = "sentinelops_token";

export function getToken(): string | null {
  return localStorage.getItem(TOKEN_KEY);
}

export function setToken(token: string): void {
  localStorage.setItem(TOKEN_KEY, token);
}

export function clearToken(): void {
  localStorage.removeItem(TOKEN_KEY);
}

export function wsUrl(path: string): string {
  const token = getToken() || "";
  const base = API_URL.replace(/^http/, "ws");
  return `${base}${path}?token=${encodeURIComponent(token)}`;
}

async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  const token = getToken();
  const headers: Record<string, string> = {
    ...(options.headers as Record<string, string> | undefined),
  };
  if (token) headers["Authorization"] = `Bearer ${token}`;

  const res = await fetch(`${API_URL}${path}`, { ...options, headers });

  if (!res.ok) {
    const body = await res.text();
    throw new Error(`${res.status}: ${body}`);
  }
  if (res.status === 204 || res.status === 202) {
    return {} as T;
  }
  return res.json();
}

export async function login(email: string, password: string): Promise<string> {
  const body = new URLSearchParams();
  body.set("username", email);
  body.set("password", password);

  const res = await fetch(`${API_URL}/auth/login`, {
    method: "POST",
    headers: { "Content-Type": "application/x-www-form-urlencoded" },
    body,
  });

  if (!res.ok) {
    throw new Error("Invalid email or password");
  }

  const data = await res.json();
  setToken(data.access_token);
  return data.access_token;
}

export async function signup(email: string, password: string, role: "viewer" | "on_call"): Promise<void> {
  await request("/auth/signup", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ email, password, role }),
  });
}

export async function fetchIncidents(): Promise<{ incidents: import("./types").Incident[] }> {
  return request("/incidents?limit=100");
}

export async function fetchActions(incidentId: string) {
  return request(`/incidents/${incidentId}/actions`);
}

export async function approveAction(incidentId: string, actionId: string) {
  return request(`/incidents/${incidentId}/actions/${actionId}/approve`, { method: "POST" });
}

export async function rejectAction(incidentId: string, actionId: string) {
  return request(`/incidents/${incidentId}/actions/${actionId}/reject`, { method: "POST" });
}

export async function fetchSteps(incidentId: string) {
  return request(`/incidents/${incidentId}/steps`);
}
