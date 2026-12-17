import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { ArrowLeft, FileText, LogOut } from "lucide-react";

import api from "../api/axios";
import { useAuth } from "../context/useAuth";
import "./Profile.css";

const EXPERIENCE_LEVELS = [
  { value: "fresher", label: "Fresher (0-1 years)" },
  { value: "entry", label: "Entry level (1-3 years)" },
  { value: "mid", label: "Mid level (3-5 years)" },
  { value: "senior", label: "Senior (5+ years)" },
];

function getApiError(err, fallback) {
  const data = err.response?.data;

  if (!data) return fallback;
  if (typeof data.detail === "string") return data.detail;

  const first = Object.values(data)[0];

  if (Array.isArray(first) && typeof first[0] === "string") return first[0];
  if (typeof first === "string") return first;

  return fallback;
}

function splitList(text) {
  return text
    .split(",")
    .map((item) => item.trim())
    .filter(Boolean);
}

export default function Profile() {
  const { user, fetchProfile, logout } = useAuth();
  const navigate = useNavigate();

  const [form, setForm] = useState(() => ({
    first_name: user?.first_name || "",
    last_name: user?.last_name || "",
    phone: user?.phone || "",
    location: user?.location || "",
    education: user?.education || "",
    experience_level: user?.experience_level || "fresher",
    target_roles: (user?.target_roles || []).join(", "),
    preferred_locations: (user?.preferred_locations || []).join(", "),
  }));

  const [saving, setSaving] = useState(false);
  const [profileMessage, setProfileMessage] = useState("");
  const [profileError, setProfileError] = useState("");

  const [passwords, setPasswords] = useState({
    current_password: "",
    new_password: "",
    confirm_password: "",
  });
  const [changing, setChanging] = useState(false);
  const [passwordMessage, setPasswordMessage] = useState("");
  const [passwordError, setPasswordError] = useState("");

  const setField = (name) => (event) =>
    setForm((previous) => ({ ...previous, [name]: event.target.value }));

  const handleSave = async (event) => {
    event.preventDefault();

    const targetRoles = splitList(form.target_roles);
    const preferredLocations = splitList(form.preferred_locations);

    if (targetRoles.length > 5 || preferredLocations.length > 5) {
      setProfileError("You can list up to 5 target roles and 5 locations.");
      return;
    }

    try {
      setSaving(true);
      setProfileError("");
      setProfileMessage("");

      await api.patch("/users/profile/", {
        first_name: form.first_name.trim(),
        last_name: form.last_name.trim(),
        phone: form.phone.trim(),
        location: form.location.trim(),
        education: form.education.trim(),
        experience_level: form.experience_level,
        target_roles: targetRoles,
        preferred_locations: preferredLocations,
      });

      await fetchProfile();
      setProfileMessage("Profile saved.");
    } catch (err) {
      setProfileError(getApiError(err, "Unable to save your profile."));
    } finally {
      setSaving(false);
    }
  };

  const handleChangePassword = async (event) => {
    event.preventDefault();

    if (passwords.new_password !== passwords.confirm_password) {
      setPasswordError("The new passwords do not match.");
      return;
    }

    try {
      setChanging(true);
      setPasswordError("");
      setPasswordMessage("");

      const { data } = await api.post("/users/change-password/", {
        current_password: passwords.current_password,
        new_password: passwords.new_password,
      });

      // The server signed out every other device; keep this one signed in.
      localStorage.setItem("crestline_access", data.access);
      localStorage.setItem("crestline_refresh", data.refresh);

      setPasswords({
        current_password: "",
        new_password: "",
        confirm_password: "",
      });
      setPasswordMessage("Password changed. Other devices were signed out.");
    } catch (err) {
      setPasswordError(getApiError(err, "Unable to change your password."));
    } finally {
      setChanging(false);
    }
  };

  const handleLogout = async () => {
    await logout();
    navigate("/login", { replace: true });
  };

  return (
    <div className="profile-page">
      <header className="profile-header">
        <Link to="/dashboard" className="profile-brand">
          crestline<span>.</span>
        </Link>

        <Link to="/dashboard" className="profile-back">
          <ArrowLeft size={17} />
          Dashboard
        </Link>
      </header>

      <main className="profile-content">
        <p className="profile-eyebrow">YOUR ACCOUNT</p>
        <h1>Profile and settings</h1>

        <form className="profile-card" onSubmit={handleSave}>
          <h2>Personal details</h2>

          <div className="profile-grid">
            <label className="profile-field">
              Username
              <input value={user?.username || ""} disabled />
            </label>

            <label className="profile-field">
              Email
              <input value={user?.email || ""} disabled />
            </label>

            <label className="profile-field">
              First name
              <input
                value={form.first_name}
                maxLength={150}
                onChange={setField("first_name")}
              />
            </label>

            <label className="profile-field">
              Last name
              <input
                value={form.last_name}
                maxLength={150}
                onChange={setField("last_name")}
              />
            </label>

            <label className="profile-field">
              Phone
              <input
                value={form.phone}
                maxLength={15}
                placeholder="+91 98765 43210"
                onChange={setField("phone")}
              />
            </label>

            <label className="profile-field">
              Location
              <input
                value={form.location}
                maxLength={100}
                placeholder="Chennai"
                onChange={setField("location")}
              />
            </label>
          </div>

          <h2>Career preferences</h2>

          <div className="profile-grid">
            <label className="profile-field profile-wide">
              Education
              <input
                value={form.education}
                maxLength={255}
                placeholder="B.Tech in Computer Science, 2026"
                onChange={setField("education")}
              />
            </label>

            <label className="profile-field">
              Your experience level
              <select
                value={form.experience_level}
                onChange={setField("experience_level")}
              >
                {EXPERIENCE_LEVELS.map((level) => (
                  <option key={level.value} value={level.value}>
                    {level.label}
                  </option>
                ))}
              </select>
              <span className="profile-hint">
                Used to estimate how well each job fits you.
              </span>
            </label>

            <label className="profile-field">
              Target roles
              <input
                value={form.target_roles}
                placeholder="Technical Support Engineer, Python Developer"
                onChange={setField("target_roles")}
              />
              <span className="profile-hint">
                Separate with commas (up to 5). Jobs with these titles are
                recommended first.
              </span>
            </label>

            <label className="profile-field profile-wide">
              Preferred locations
              <input
                value={form.preferred_locations}
                placeholder="Chennai, Hyderabad, Remote"
                onChange={setField("preferred_locations")}
              />
              <span className="profile-hint">
                Separate with commas (up to 5).
              </span>
            </label>
          </div>

          {profileMessage && (
            <div className="profile-message">{profileMessage}</div>
          )}
          {profileError && (
            <div className="profile-message profile-message-error">
              {profileError}
            </div>
          )}

          <button type="submit" className="profile-button" disabled={saving}>
            {saving ? "Saving..." : "Save profile"}
          </button>
        </form>

        <section className="profile-card">
          <h2>Resume</h2>
          <p className="profile-hint">
            Your primary resume powers your job match scores.
          </p>
          <Link to="/resumes" className="profile-link-button">
            <FileText size={16} />
            Manage resumes
          </Link>
        </section>

        <form className="profile-card" onSubmit={handleChangePassword}>
          <h2>Change password</h2>

          <div className="profile-grid">
            <label className="profile-field profile-wide">
              Current password
              <input
                type="password"
                autoComplete="current-password"
                value={passwords.current_password}
                onChange={(event) =>
                  setPasswords({
                    ...passwords,
                    current_password: event.target.value,
                  })
                }
              />
            </label>

            <label className="profile-field">
              New password
              <input
                type="password"
                autoComplete="new-password"
                minLength={8}
                value={passwords.new_password}
                onChange={(event) =>
                  setPasswords({
                    ...passwords,
                    new_password: event.target.value,
                  })
                }
              />
            </label>

            <label className="profile-field">
              Confirm new password
              <input
                type="password"
                autoComplete="new-password"
                minLength={8}
                value={passwords.confirm_password}
                onChange={(event) =>
                  setPasswords({
                    ...passwords,
                    confirm_password: event.target.value,
                  })
                }
              />
            </label>
          </div>

          {passwordMessage && (
            <div className="profile-message">{passwordMessage}</div>
          )}
          {passwordError && (
            <div className="profile-message profile-message-error">
              {passwordError}
            </div>
          )}

          <button
            type="submit"
            className="profile-button"
            disabled={
              changing ||
              !passwords.current_password ||
              !passwords.new_password
            }
          >
            {changing ? "Changing..." : "Change password"}
          </button>
        </form>

        <section className="profile-card">
          <h2>Session</h2>
          <button
            type="button"
            className="profile-link-button profile-logout"
            onClick={handleLogout}
          >
            <LogOut size={16} />
            Log out
          </button>
        </section>
      </main>
    </div>
  );
}
