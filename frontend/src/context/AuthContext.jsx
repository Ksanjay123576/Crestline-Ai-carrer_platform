import { useCallback, useEffect, useState } from "react";
import axios from "axios";
import api, { API_BASE_URL } from "../api/axios";
import { AuthContext } from "./useAuth";

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [loading, setLoading] = useState(true);

  const fetchProfile = useCallback(async () => {
    const { data } = await api.get("/users/profile/");
    setUser(data);
    return data;
  }, []);

  useEffect(() => {
    const initializeAuth = async () => {
      const access = localStorage.getItem("crestline_access");
      const refresh = localStorage.getItem("crestline_refresh");

      if (!access || !refresh) {
        setLoading(false);
        return;
      }

      try {
        await fetchProfile();
      } catch {
        localStorage.removeItem("crestline_access");
        localStorage.removeItem("crestline_refresh");
        setUser(null);
      } finally {
        setLoading(false);
      }
    };

    initializeAuth();
  }, [fetchProfile]);

  const login = async (credentials) => {
    const { data } = await axios.post(
      `${API_BASE_URL}/users/login/`,
      credentials
    );

    localStorage.setItem("crestline_access", data.access);
    localStorage.setItem("crestline_refresh", data.refresh);

    try {
      await fetchProfile();
    } catch (error) {
      localStorage.removeItem("crestline_access");
      localStorage.removeItem("crestline_refresh");
      setUser(null);
      throw error;
    }

    return data;
  };

  const register = async (details) => {
    const { data } = await api.post("/users/register/", details);
    return data;
  };

  const logout = async () => {
    const refresh = localStorage.getItem("crestline_refresh");

    try {
      if (refresh) {
        await api.post("/users/logout/", { refresh });
      }
    } finally {
      localStorage.removeItem("crestline_access");
      localStorage.removeItem("crestline_refresh");
      setUser(null);
    }
  };

  return (
    <AuthContext.Provider
      value={{ user, loading, login, register, logout, fetchProfile }}
    >
      {children}
    </AuthContext.Provider>
  );
}
