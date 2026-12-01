const BASE = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

export async function api<T>(path: string, init: RequestInit = {}): Promise<T> {
  const token = typeof window !== "undefined" ? localStorage.getItem("token") : null;
  const res = await fetch(`${BASE}${path}`, {
    ...init,
    headers: {
      ...(init.body instanceof FormData ? {} : { "Content-Type": "application/json" }),
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
      ...init.headers,
    },
  });
  if (res.status === 401 && typeof window !== "undefined" && path !== "/auth/login") {
    localStorage.removeItem("token");
    // eslint-disable-next-line @next/next/no-location-assign-relative-destination -- not a component; hard redirect resets state
    window.location.href = "/login";
  }
  if (!res.ok) throw new Error((await res.text()) || res.statusText);
  return res.json();
}

export async function login(password: string) {
  const { access_token } = await api<{ access_token: string }>("/auth/login", {
    method: "POST",
    body: JSON.stringify({ password }),
  });
  localStorage.setItem("token", access_token);
}
