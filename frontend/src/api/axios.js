import axios from "axios";

export const API_BASE_URL =
  import.meta.env.VITE_API_BASE_URL || "http://127.0.0.1:8000/api";

export const ACCESS_TOKEN_KEY = "crestline_access";
export const REFRESH_TOKEN_KEY = "crestline_refresh";
const LEGACY_SAVED_JOBS_KEY = "crestline_saved_jobs";

// A free Render API can take up to a minute to wake up. An explicit timeout
// makes sure the UI never stays stuck on "Loading..." forever.
export const REQUEST_TIMEOUT_MS = 90_000;

const AUTH_PATHS_WITHOUT_TOKEN = [
  "/users/login/",
  "/users/register/",
  "/users/token/refresh/",
];

function isPublicAuthRequest(url = "") {
  return AUTH_PATHS_WITHOUT_TOKEN.some((path) => url.includes(path));
}

export function setStoredTokens({ access, refresh } = {}) {
  if (access) localStorage.setItem(ACCESS_TOKEN_KEY, access);
  if (refresh) localStorage.setItem(REFRESH_TOKEN_KEY, refresh);
}

export function clearStoredTokens() {
  localStorage.removeItem(ACCESS_TOKEN_KEY);
  localStorage.removeItem(REFRESH_TOKEN_KEY);
  // Browser-only saves from the old app belong to the previous user too.
  localStorage.removeItem(LEGACY_SAVED_JOBS_KEY);
}

const api = axios.create({
  baseURL: API_BASE_URL,
  timeout: REQUEST_TIMEOUT_MS,
  headers: {
    "Content-Type": "application/json",
  },
});

api.interceptors.request.use((config) => {
  // Never attach a previous user's token to login/register/refresh calls.
  if (isPublicAuthRequest(config.url)) {
    return config;
  }

  const token = localStorage.getItem(ACCESS_TOKEN_KEY);

  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }

  return config;
});

let refreshPromise = null;

api.interceptors.response.use(
  (response) => response,
  async (error) => {
    const originalRequest = error.config;

    if (
      error.response?.status !== 401 ||
      !originalRequest ||
      originalRequest._retry ||
      isPublicAuthRequest(originalRequest.url)
    ) {
      return Promise.reject(error);
    }

    const refresh = localStorage.getItem(REFRESH_TOKEN_KEY);

    if (!refresh) {
      clearStoredTokens();
      return Promise.reject(error);
    }

    originalRequest._retry = true;

    try {
      if (!refreshPromise) {
        refreshPromise = axios
          .post(
            `${API_BASE_URL}/users/token/refresh/`,
            { refresh },
            { timeout: REQUEST_TIMEOUT_MS }
          )
          .then(({ data }) => {
            // The user may have logged out or signed in as someone else
            // while the refresh request was in flight. Never write the old
            // user's rotated tokens over the new session.
            if (localStorage.getItem(REFRESH_TOKEN_KEY) !== refresh) {
              throw new Error("Session changed during token refresh.");
            }

            localStorage.setItem(ACCESS_TOKEN_KEY, data.access);

            if (data.refresh) {
              localStorage.setItem(REFRESH_TOKEN_KEY, data.refresh);
            }

            return data.access;
          })
          .finally(() => {
            refreshPromise = null;
          });
      }

      const newAccessToken = await refreshPromise;

      originalRequest.headers.Authorization = `Bearer ${newAccessToken}`;

      return api(originalRequest);
    } catch (refreshError) {
      // Only clear the session if it is still the same one that failed.
      if (localStorage.getItem(REFRESH_TOKEN_KEY) === refresh) {
        clearStoredTokens();
        window.location.href = "/login";
      }

      return Promise.reject(refreshError);
    }
  }
);

export default api;
