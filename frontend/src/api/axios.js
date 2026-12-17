import axios from "axios";

export const API_BASE_URL =
  import.meta.env.VITE_API_BASE_URL || "http://127.0.0.1:8000/api";

const api = axios.create({
  baseURL: API_BASE_URL,
  headers: {
    "Content-Type": "application/json",
  },
});

api.interceptors.request.use((config) => {
  const token = localStorage.getItem("crestline_access");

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
      originalRequest._retry ||
      originalRequest.url?.includes("/users/login/") ||
      originalRequest.url?.includes("/users/register/") ||
      originalRequest.url?.includes("/users/token/refresh/")
    ) {
      return Promise.reject(error);
    }

    const refresh = localStorage.getItem("crestline_refresh");

    if (!refresh) {
      localStorage.removeItem("crestline_access");
      return Promise.reject(error);
    }

    originalRequest._retry = true;

    try {
      if (!refreshPromise) {
        refreshPromise = axios
          .post(`${API_BASE_URL}/users/token/refresh/`, { refresh })
          .then(({ data }) => {
            localStorage.setItem("crestline_access", data.access);

            if (data.refresh) {
              localStorage.setItem("crestline_refresh", data.refresh);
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
      localStorage.removeItem("crestline_access");
      localStorage.removeItem("crestline_refresh");
      window.location.href = "/login";

      return Promise.reject(refreshError);
    }
  }
);

export default api;