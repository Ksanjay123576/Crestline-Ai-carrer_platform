import { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import {
  ArrowLeft,
  ArrowRight,
  MessageSquare,
  Play,
  Sparkles,
  Target,
} from "lucide-react";

import api from "../api/axios";
import { useAuth } from "../context/useAuth";
import "./Practice.css";
import "./Interview.css";

const DEFAULT_ROLES = [
  "Python Developer",
  "Django Developer",
  "Technical Support Engineer",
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

function formatDate(value) {
  if (!value) return "";

  return new Date(value).toLocaleDateString("en-IN", {
    day: "numeric",
    month: "short",
    year: "numeric",
  });
}

function formatScore(value) {
  if (value == null) return null;

  const number = Number(value);
  return Number.isFinite(number) ? number.toFixed(1) : null;
}

function statusFor(session) {
  if (session.status === "pending") {
    return { label: "Ready to start", tone: "ready", action: "Start" };
  }

  if (session.status === "in_progress") {
    return { label: "In progress", tone: "progress", action: "Continue" };
  }

  if (session.evaluation_status === "completed") {
    return { label: "Report ready", tone: "done", action: "View report" };
  }

  if (session.evaluation_status === "failed") {
    return { label: "Evaluation failed", tone: "failed", action: "Open" };
  }

  return { label: "Awaiting evaluation", tone: "progress", action: "Open" };
}

export default function Interviews() {
  const { user } = useAuth();
  const navigate = useNavigate();

  const targetRoles = Array.isArray(user?.target_roles) ? user.target_roles : [];
  const suggestions = [...new Set([...targetRoles, ...DEFAULT_ROLES])].slice(0, 5);

  const [jobRole, setJobRole] = useState(targetRoles[0] || "");
  const [sessions, setSessions] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [createError, setCreateError] = useState("");
  const [creating, setCreating] = useState(false);

  useEffect(() => {
    let cancelled = false;

    api
      .get("/interviews/sessions/")
      .then((response) => {
        if (cancelled) return;

        const data = response.data;
        setSessions(Array.isArray(data) ? data : data.results || []);
      })
      .catch(() => {
        if (!cancelled) {
          setError("Unable to load your mock interviews. Please try again.");
        }
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });

    return () => {
      cancelled = true;
    };
  }, []);

  const handleStart = async (event) => {
    event.preventDefault();

    const role = jobRole.trim();

    if (!role) {
      setCreateError("Enter the job role you want to practise for.");
      return;
    }

    setCreating(true);
    setCreateError("");

    try {
      const response = await api.post("/interviews/sessions/create/", {
        job_role: role,
      });

      navigate(`/interviews/${response.data.session.id}`);
    } catch (err) {
      setCreateError(getApiError(err, "Unable to start a new mock interview."));
    } finally {
      setCreating(false);
    }
  };

  return (
    <div className="pt-page">
      <header className="pt-header">
        <Link to="/dashboard" className="pt-brand">
          crestline<span>.</span>
        </Link>

        <Link to="/dashboard" className="pt-back">
          <ArrowLeft size={17} />
          Dashboard
        </Link>
      </header>

      <main className="pt-content">
        <p className="pt-eyebrow">MOCK INTERVIEWS</p>
        <h1>Interview practice</h1>
        <p className="pt-intro">
          Answer 50 realistic technical, HR and behavioral questions in writing
          or with voice input. Every new interview draws a fresh set from the
          question bank. Each answer gets a score out of 10 with specific
          feedback, strengths, improvements and a model answer.
        </p>

        <section className="pt-card iv-start-card">
          <div className="iv-start-head">
            <div className="iv-start-icon">
              <MessageSquare size={24} />
            </div>
            <div>
              <h2>Start a new mock interview</h2>
              <p className="pt-muted">
                Enter the role you are preparing for. You will answer 50
                questions, drawn fresh each time, one at a time. You can leave
                and resume later.
              </p>
            </div>
          </div>

          <form className="iv-form" onSubmit={handleStart}>
            <label htmlFor="interview-role">Job role</label>
            <div className="iv-role-row">
              <input
                id="interview-role"
                type="text"
                value={jobRole}
                maxLength={150}
                placeholder="e.g. Python Developer"
                onChange={(event) => setJobRole(event.target.value)}
                disabled={creating}
              />
              <button type="submit" className="pt-button" disabled={creating}>
                <Play size={16} />
                {creating ? "Preparing..." : "Start interview"}
              </button>
            </div>

            {suggestions.length > 0 && (
              <div className="iv-chips" aria-label="Suggested roles">
                {suggestions.map((role) => (
                  <button
                    key={role}
                    type="button"
                    className="iv-chip"
                    onClick={() => setJobRole(role)}
                    disabled={creating}
                  >
                    <Target size={13} />
                    {role}
                  </button>
                ))}
              </div>
            )}

            {createError && (
              <div className="pt-message pt-message-error">{createError}</div>
            )}
          </form>

          <div className="iv-tips">
            <span>
              <Sparkles size={15} /> Mix of technical, HR and behavioral questions
            </span>
            <span>
              <Sparkles size={15} /> Detailed report at the end
            </span>
          </div>
        </section>

        <section className="pt-card">
          <h2>Your mock interviews</h2>

          {error && <div className="pt-message pt-message-error">{error}</div>}
          {loading && <p className="pt-muted">Loading your interviews...</p>}

          {!loading && !error && sessions.length === 0 && (
            <p className="pt-muted">
              No mock interviews yet. Choose a role above and start your first
              one.
            </p>
          )}

          {!loading && !error && sessions.length > 0 && (
            <ul className="iv-session-list">
              {sessions.map((session) => {
                const status = statusFor(session);
                const score = formatScore(session.overall_score);

                return (
                  <li key={session.id} className="iv-session-row">
                    <div className="iv-session-main">
                      <strong>{session.job_role}</strong>
                      <span>
                        {formatDate(session.created_at)}
                        {session.response_count > 0 &&
                          ` · ${session.response_count} question${
                            session.response_count === 1 ? "" : "s"
                          }`}
                        {score != null && ` · ${score}/10`}
                      </span>
                    </div>

                    <span className={`iv-status ${status.tone}`}>
                      {status.label}
                    </span>

                    <Link
                      to={`/interviews/${session.id}`}
                      className="pt-button secondary iv-session-link"
                    >
                      {status.action}
                      <ArrowRight size={15} />
                    </Link>
                  </li>
                );
              })}
            </ul>
          )}
        </section>
      </main>
    </div>
  );
}
