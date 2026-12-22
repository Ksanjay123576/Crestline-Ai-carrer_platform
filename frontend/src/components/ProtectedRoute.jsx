import { useEffect, useState } from "react";
import { Navigate, Outlet } from "react-router-dom";
import { useAuth } from "../context/useAuth";

export default function ProtectedRoute() {
  const { user, loading } = useAuth();
  const [slow, setSlow] = useState(false);

  useEffect(() => {
    if (!loading) return undefined;

    const timer = window.setTimeout(() => setSlow(true), 5000);
    return () => window.clearTimeout(timer);
  }, [loading]);

  if (loading) {
    return (
      <div className="loading-screen">
        <div className="loading-box">
          <p>Loading Crestline...</p>
          {slow && (
            <p className="loading-hint">
              Waking up the server. On the free plan this can take up to a
              minute.
            </p>
          )}
        </div>
      </div>
    );
  }

  return user ? <Outlet /> : <Navigate to="/login" replace />;
}
