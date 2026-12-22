import { useCallback, useEffect, useRef, useState } from "react";
import axios from "axios";
import api, {
  ACCESS_TOKEN_KEY,
  API_BASE_URL,
  REFRESH_TOKEN_KEY,
  REQUEST_TIMEOUT_MS,
  clearStoredTokens,
  setStoredTokens,
} from "../api/axios";
import { AuthContext } from "./useAuth";

function readStoredSession() {
  return {
    access: localStorage.getItem(ACCESS_TOKEN_KEY),
    refresh: localStorage.getItem(REFRESH_TOKEN_KEY),
  };
}

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  // Only wait for a profile request when a stored session exists.
  const [loading, setLoading] = useState(() => {
    const { access, refresh } = readStoredSession();
    return Boolean(access && refresh);
  });

  // Bumped whenever the session is replaced or cleared. Responses that
  // belong to an older session are ignored, so an old profile request can
  // never overwrite a new user's account.
  const sessionVersion = useRef(0);

  const resetSession = useCallback(() => {
    sessionVersion.current += 1;
    clearStoredTokens();
    setUser(null);
    // Any stored-session bootstrap is now finished or irrelevant.
    setLoading(false);
  }, []);

  const fetchProfile = useCallback(async () => {
    const version = sessionVersion.current;
    const { data } = await api.get("/users/profile/");

    if (version === sessionVersion.current) {
      setUser(data);
    }

    return data;
  }, []);

  useEffect(() => {
    let cancelled = false;
    const version = sessionVersion.current;
    const { access, refresh } = readStoredSession();

    if (!access || !refresh) {
      // Clear half-written sessions from an interrupted login/logout.
      if (access || refresh) clearStoredTokens();
      return undefined;
    }

    api
      .get("/users/profile/")
      .then(({ data }) => {
        if (!cancelled && version === sessionVersion.current) {
          setUser(data);
        }
      })
      .catch(() => {
        // Only clear the stored tokens if this is still the same session.
        // Registering or signing in while this request was in flight must
        // not delete the new user's tokens.
        if (!cancelled && version === sessionVersion.current) {
          clearStoredTokens();
          setUser(null);
        }
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });

    return () => {
      cancelled = true;
    };
  }, []);

  const login = async (credentials) => {
    // Drop any previous user's session before sending the login request.
    resetSession();
    const version = sessionVersion.current;

    const { data } = await axios.post(
      `${API_BASE_URL}/users/login/`,
      credentials,
      { timeout: REQUEST_TIMEOUT_MS }
    );

    if (version !== sessionVersion.current) {
      throw new Error("Login was interrupted by another session change.");
    }

    setStoredTokens({ access: data.access, refresh: data.refresh });

    try {
      const { data: profile } = await api.get("/users/profile/");

      if (version !== sessionVersion.current) {
        throw new Error("Session changed while loading the profile.");
      }

      setUser(profile);
    } catch (error) {
      if (version === sessionVersion.current) resetSession();
      throw error;
    }

    return data;
  };

  const register = async (details) => {
    // A new account must never inherit the previous user's tokens.
    resetSession();

    const { data } = await axios.post(
      `${API_BASE_URL}/users/register/`,
      details,
      { timeout: REQUEST_TIMEOUT_MS }
    );

    return data;
  };

  const logout = async () => {
    const access = localStorage.getItem(ACCESS_TOKEN_KEY);
    const refresh = localStorage.getItem(REFRESH_TOKEN_KEY);

    // Sign out locally first so the UI never waits on a sleeping API.
    resetSession();

    if (access && refresh) {
      // Best-effort server logout to blacklist the refresh token.
      axios
        .post(
          `${API_BASE_URL}/users/logout/`,
          { refresh },
          {
            headers: { Authorization: `Bearer ${access}` },
            timeout: 10_000,
          }
        )
        .catch(() => {});
    }
  };

  return (
    <AuthContext.Provider
      value={{
        user,
        loading,
        login,
        register,
        logout,
        fetchProfile,
        resetSession,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}
