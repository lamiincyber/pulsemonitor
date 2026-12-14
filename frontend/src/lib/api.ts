import axios, { AxiosError } from "axios";

const TOKEN_KEY = "pulsemonitor.token";

export const tokenStorage = {
  get: () => localStorage.getItem(TOKEN_KEY),
  set: (token: string) => localStorage.setItem(TOKEN_KEY, token),
  clear: () => localStorage.removeItem(TOKEN_KEY),
};

/**
 * Base URL of the backend API.
 * - Development: unset → "/api", proxied by the Vite dev server (vite.config.ts).
 * - Docker: unset → "/api", proxied by Nginx (nginx.conf).
 * - Vercel or any host without a proxy: VITE_API_URL=https://<backend-host>/api (build-time).
 * An empty value counts as unset, and a trailing slash is ignored.
 */
export const API_BASE_URL = (import.meta.env.VITE_API_URL?.trim() || "/api").replace(/\/+$/, "");

if (import.meta.env.PROD && API_BASE_URL === "/api" && !import.meta.env.VITE_API_URL) {
  console.warn(
    "[PulseMonitor] VITE_API_URL não definida: as chamadas vão para /api neste mesmo domínio. " +
      "Isso só funciona com um proxy (Nginx/Docker). Na Vercel, defina VITE_API_URL e faça um novo deploy.",
  );
}

export const http = axios.create({
  baseURL: API_BASE_URL,
  timeout: 40_000,
});

http.interceptors.request.use((config) => {
  const token = tokenStorage.get();
  if (token) config.headers.Authorization = `Bearer ${token}`;
  return config;
});

let onUnauthorized: (() => void) | null = null;
export function setUnauthorizedHandler(handler: () => void) {
  onUnauthorized = handler;
}

http.interceptors.response.use(
  (response) => response,
  (error: AxiosError) => {
    const isAuthCall = error.config?.url?.startsWith("/auth/");
    if (error.response?.status === 401 && !isAuthCall && tokenStorage.get()) {
      tokenStorage.clear();
      onUnauthorized?.();
    }
    return Promise.reject(error);
  },
);

interface ApiErrorBody {
  error?: { code: string; message: string; details?: { field: string; message: string }[] | unknown };
}

export function getErrorMessage(error: unknown, fallback = "Algo deu errado. Tente novamente."): string {
  if (axios.isAxiosError<ApiErrorBody>(error)) {
    if (!error.response) return "Não foi possível conectar ao servidor.";
    const message = error.response.data?.error?.message;
    if (message) return message;
    // A 404 without the API's error envelope comes from the host (e.g. Vercel), not from the API:
    // the frontend is calling the wrong address.
    if (error.response.status === 404) return "Servidor da API não encontrado. Verifique a configuração VITE_API_URL.";
    return fallback;
  }
  return fallback;
}
