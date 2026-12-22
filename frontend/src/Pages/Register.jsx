import { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { useAuth } from "../context/useAuth";

export default function Register() {
  const { register, resetSession } = useAuth();
  const navigate = useNavigate();

  // Opening sign-up always starts a fresh session. A previous user's tokens
  // must never stay behind to reopen their account after registering.
  useEffect(() => {
    resetSession();
  }, [resetSession]);

  const [form, setForm] = useState({
    username: "",
    email: "",
    password: "",
    phone: "",
    location: "",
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
      await register(form);
      navigate("/login", {
        replace: true,
        state: { message: "Account created successfully. Please sign in." },
      });
    } catch (err) {
      const data = err.response?.data;

      if (err.code === "ECONNABORTED" || err.code === "ETIMEDOUT") {
        setError(
          "The server is taking too long to respond. Please try again in a moment."
        );
      } else if (!err.response) {
        setError(
          "Cannot reach the server. Check your connection and try again."
        );
      } else {
        setError(
          data
            ? Object.entries(data)
                .map(([field, messages]) =>
                  `${field}: ${Array.isArray(messages) ? messages.join(", ") : messages}`
                )
                .join(" | ")
            : "Registration failed. Please try again."
        );
      }
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <main className="auth-page">
      <section className="auth-card register-card">
        <Link to="/" className="brand">
          crestline<span>.</span>
        </Link>

        <h1>Create your account</h1>
        <p className="auth-subtitle">
          Start your journey towards career readiness.
        </p>

        <form onSubmit={handleSubmit}>
          <label>Username</label>
          <input
            name="username"
            value={form.username}
            onChange={handleChange}
            placeholder="Choose a username"
            autoComplete="username"
            required
          />

          <label>Email</label>
          <input
            type="email"
            name="email"
            value={form.email}
            onChange={handleChange}
            placeholder="you@example.com"
            autoComplete="email"
            required
          />

          <label>Password</label>
          <input
            type="password"
            name="password"
            value={form.password}
            onChange={handleChange}
            placeholder="Minimum 8 characters"
            autoComplete="new-password"
            minLength={8}
            required
          />

          <label>Phone</label>
          <input
            type="tel"
            name="phone"
            value={form.phone}
            onChange={handleChange}
            placeholder="Enter phone number"
          />

          <label>Location</label>
          <input
            name="location"
            value={form.location}
            onChange={handleChange}
            placeholder="City, Country"
          />

          {error && <p className="form-error">{error}</p>}

          <button className="primary-button" disabled={submitting}>
            {submitting ? "Creating account..." : "Create account"}
          </button>
        </form>

        <p className="auth-footer">
          Already registered? <Link to="/login">Sign in</Link>
        </p>
      </section>
    </main>
  );
}