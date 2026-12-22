import { useState } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { useAuth } from "../context/useAuth";
import { LockKeyhole, UserRound } from "lucide-react";

function loginErrorMessage(err) {
  if (err.code === "ECONNABORTED" || err.code === "ETIMEDOUT") {
    return "The server is taking too long to respond. Please try again in a moment.";
  }

  if (!err.response) {
    return "Cannot reach the server. Check your connection and try again.";
  }

  if (err.response.status === 401) {
    return "Incorrect username or password. If you just signed up, use the exact username and password you registered with.";
  }

  return err.response.data?.detail || "Unable to log in. Please try again.";
}

export default function Login() {
  const { login } = useAuth();
  const location = useLocation();
  const navigate = useNavigate();
  const notice = location.state?.message || "";

  const [form, setForm] = useState({
    username: "",
    password: "",
  });
  const [error, setError] = useState("");
  const [submitting, setSubmitting] = useState(false);

  const handleChange = (event) => {
    setForm({ ...form, [event.target.name]: event.target.value });
  };

  const handleSubmit = async (event) => {
    event.preventDefault();
    setError("");
    setSubmitting(true);

    try {
      await login(form);
      navigate("/dashboard", { replace: true });
    } catch (err) {
      setError(loginErrorMessage(err));
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <main className="auth-page">
      <section className="auth-card">
        <Link to="/" className="brand">
          crestline<span>.</span>
        </Link>

        <h1>Welcome back</h1>
        <p className="auth-subtitle">
          Sign in and continue building your career.
        </p>

        {notice && <p className="form-success">{notice}</p>}

        <form onSubmit={handleSubmit}>
          <label>Username</label>
          <div className="input-wrap">
            <UserRound size={18} />
            <input
              name="username"
              value={form.username}
              onChange={handleChange}
              placeholder="Enter your username"
              autoComplete="username"
              required
            />
          </div>

          <label>Password</label>
          <div className="input-wrap">
            <LockKeyhole size={18} />
            <input
              type="password"
              name="password"
              value={form.password}
              onChange={handleChange}
              placeholder="Enter your password"
              autoComplete="current-password"
              required
            />
          </div>

          {error && <p className="form-error">{error}</p>}

          <button className="primary-button" disabled={submitting}>
            {submitting ? "Signing in..." : "Sign in"}
          </button>
        </form>

        <p className="auth-footer">
          Don't have an account? <Link to="/register">Create account</Link>
        </p>
      </section>
    </main>
  );
}