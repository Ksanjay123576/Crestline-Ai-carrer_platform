import { useEffect, useState } from "react";
import {
  Bookmark,
  BriefcaseBusiness,
  MapPin,
  Trash2,
  ExternalLink,
  ArrowLeft,
  ChevronDown,
  ChevronUp,
  Plus,
} from "lucide-react";
import { Link } from "react-router-dom";

import api from "../api/axios";
import { clearSavedJobs, getSavedJobs } from "../utils/jobStorage";
import "./JobTracking.css";

const STATUSES = [
  { value: "saved", label: "Saved" },
  { value: "applied", label: "Applied" },
  { value: "assessment", label: "Assessment" },
  { value: "interview", label: "Interview" },
  { value: "selected", label: "Selected" },
  { value: "rejected", label: "Rejected" },
  { value: "withdrawn", label: "Withdrawn" },
];

const STATUS_LABELS = Object.fromEntries(
  STATUSES.map((status) => [status.value, status.label])
);

// Older browser-only saves used these labels.
const LEGACY_STATUS_VALUES = {
  Saved: "saved",
  Applied: "applied",
  Interview: "interview",
  Selected: "selected",
  Rejected: "rejected",
};

const EMPTY_FORM = {
  company_name: "",
  job_title: "",
  job_url: "",
  status: "applied",
};

function formatSalary(details) {
  if (!details || (details.salary_min == null && details.salary_max == null)) {
    return "Salary not disclosed";
  }

  const currency = details.currency || "INR";

  const formatAmount = (amount) =>
    currency === "INR"
      ? `₹${(Number(amount) / 100000).toFixed(2).replace(/\.?0+$/, "")} LPA`
      : `${currency} ${Number(amount).toLocaleString()}`;

  let text;

  if (details.salary_min != null && details.salary_max != null) {
    text = `${formatAmount(details.salary_min)} – ${formatAmount(details.salary_max)}`;
  } else if (details.salary_min != null) {
    text = `From ${formatAmount(details.salary_min)}`;
  } else {
    text = `Up to ${formatAmount(details.salary_max)}`;
  }

  return details.salary_is_estimated ? `${text} (estimated)` : text;
}

function formatDate(value) {
  if (!value) return "";

  return new Date(value).toLocaleDateString("en-IN", {
    day: "numeric",
    month: "short",
    year: "numeric",
  });
}

function formatDateTime(value) {
  if (!value) return "";

  return new Date(value).toLocaleString("en-IN", {
    day: "numeric",
    month: "short",
    year: "numeric",
    hour: "numeric",
    minute: "2-digit",
  });
}

// <input type="datetime-local"> works with local "YYYY-MM-DDTHH:mm" text.
function toInputValue(value) {
  if (!value) return "";

  const date = new Date(value);
  const offsetMs = date.getTimezoneOffset() * 60000;

  return new Date(date.getTime() - offsetMs).toISOString().slice(0, 16);
}

function fromInputValue(value) {
  return value ? new Date(value).toISOString() : null;
}

function getApiError(err, fallback) {
  const data = err.response?.data;

  if (!data) return fallback;
  if (typeof data.detail === "string") return data.detail;

  const first = Object.values(data)[0];

  if (Array.isArray(first) && typeof first[0] === "string") return first[0];
  if (typeof first === "string") return first;

  return fallback;
}

function DetailsPanel({ application, busy, onSave }) {
  const [notes, setNotes] = useState(application.notes || "");
  const [interviewDate, setInterviewDate] = useState(
    toInputValue(application.interview_date)
  );
  const [followUp, setFollowUp] = useState(
    toInputValue(application.next_follow_up)
  );

  return (
    <div className="tracking-details">
      <div className="tracking-field-row">
        <label className="tracking-field">
          Interview date and time
          <input
            type="datetime-local"
            value={interviewDate}
            onChange={(event) => setInterviewDate(event.target.value)}
          />
        </label>

        <label className="tracking-field">
          Follow-up reminder
          <input
            type="datetime-local"
            value={followUp}
            onChange={(event) => setFollowUp(event.target.value)}
          />
        </label>
      </div>

      <label className="tracking-field">
        Notes
        <textarea
          rows={3}
          value={notes}
          maxLength={5000}
          placeholder="Contacts, questions to prepare, what was said..."
          onChange={(event) => setNotes(event.target.value)}
        />
      </label>

      <button
        type="button"
        className="tracking-save"
        disabled={busy}
        onClick={() =>
          onSave(application, {
            notes,
            interview_date: fromInputValue(interviewDate),
            next_follow_up: fromInputValue(followUp),
          })
        }
      >
        Save details
      </button>

      {application.status_history?.length > 0 && (
        <div className="tracking-history">
          <h4>History</h4>
          <ul>
            {application.status_history.map((entry) => (
              <li key={entry.id}>
                {formatDateTime(entry.changed_at)} ·{" "}
                {entry.previous_status
                  ? `${STATUS_LABELS[entry.previous_status] || entry.previous_status} → `
                  : ""}
                {STATUS_LABELS[entry.new_status] || entry.new_status}
              </li>
            ))}
          </ul>
        </div>
      )}
    </div>
  );
}

export default function JobTracking() {
  const [applications, setApplications] = useState([]);
  const [stats, setStats] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");
  const [refreshKey, setRefreshKey] = useState(0);

  const [activeFilter, setActiveFilter] = useState("all");
  const [search, setSearch] = useState("");
  const [busyId, setBusyId] = useState(null);
  const [openId, setOpenId] = useState(null);

  const [showAdd, setShowAdd] = useState(false);
  const [form, setForm] = useState(EMPTY_FORM);

  const [legacyJobs, setLegacyJobs] = useState(() => getSavedJobs());

  const refresh = () => setRefreshKey((key) => key + 1);

  useEffect(() => {
    let cancelled = false;

    Promise.all([api.get("/applications/"), api.get("/applications/stats/")])
      .then(([listResponse, statsResponse]) => {
        if (cancelled) return;

        const data = listResponse.data;

        setApplications(Array.isArray(data) ? data : data.results || []);
        setStats(statsResponse.data);
        setError("");
      })
      .catch((err) => {
        if (cancelled) return;

        setError(getApiError(err, "Unable to load your applications."));
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });

    return () => {
      cancelled = true;
    };
  }, [refreshKey]);

  const update = async (application, changes, successMessage) => {
    try {
      setBusyId(application.id);
      setError("");
      setMessage("");

      await api.patch(`/applications/${application.id}/`, changes);

      setMessage(successMessage);
      refresh();
    } catch (err) {
      setError(getApiError(err, "Unable to update this application."));
    } finally {
      setBusyId(null);
    }
  };

  const handleStatusChange = (application, status) =>
    update(
      application,
      { status },
      `Moved to ${STATUS_LABELS[status]}.`
    );

  const handleSaveDetails = (application, changes) =>
    update(application, changes, "Details saved.");

  const handleRemove = async (application) => {
    if (!window.confirm(`Remove "${application.job_title}" from your tracker?`)) {
      return;
    }

    try {
      setBusyId(application.id);
      setError("");
      setMessage("");

      await api.delete(`/applications/${application.id}/`);

      setMessage("Removed from your tracker.");
      refresh();
    } catch (err) {
      setError(getApiError(err, "Unable to remove this application."));
    } finally {
      setBusyId(null);
    }
  };

  const handleAdd = async (event) => {
    event.preventDefault();

    if (!form.company_name.trim() || !form.job_title.trim()) {
      setError("Please enter the company and the job title.");
      return;
    }

    const payload = {
      company_name: form.company_name.trim(),
      job_title: form.job_title.trim(),
      status: form.status,
    };

    if (form.job_url.trim()) {
      payload.job_url = form.job_url.trim();
    }

    try {
      setError("");
      setMessage("");

      await api.post("/applications/", payload);

      setForm(EMPTY_FORM);
      setShowAdd(false);
      setMessage("Application added.");
      refresh();
    } catch (err) {
      setError(getApiError(err, "Unable to add this application."));
    }
  };

  const handleImportLegacy = async () => {
    let moved = 0;
    let skipped = 0;

    setError("");
    setMessage("");

    for (const job of legacyJobs) {
      try {
        await api.post("/applications/", {
          job: job.id,
          status: LEGACY_STATUS_VALUES[job.tracking_status] || "saved",
        });
        moved += 1;
      } catch {
        // Already tracked, or the job no longer exists.
        skipped += 1;
      }
    }

    clearSavedJobs();
    setLegacyJobs([]);
    setMessage(
      `Moved ${moved} job(s) to your account${skipped ? ` (${skipped} skipped)` : ""}.`
    );
    refresh();
  };

  const countFor = (status) => {
    if (!stats) return 0;

    return status === "all" ? stats.total : stats.by_status[status] || 0;
  };

  const needle = search.trim().toLowerCase();

  const visible = applications.filter((application) => {
    if (activeFilter !== "all" && application.status !== activeFilter) {
      return false;
    }

    if (!needle) return true;

    return [application.job_title, application.company_name, application.notes]
      .join(" ")
      .toLowerCase()
      .includes(needle);
  });

  const filters = [{ value: "all", label: "All" }, ...STATUSES];

  return (
    <div className="tracking-page">
      <header className="tracking-header">
        <Link to="/dashboard" className="tracking-brand">
          crestline<span>.</span>
        </Link>

        <Link to="/dashboard" className="tracking-back">
          <ArrowLeft size={17} />
          Dashboard
        </Link>
      </header>

      <main className="tracking-content">
        <div className="tracking-intro">
          <p className="tracking-eyebrow">CAREER WORKSPACE</p>
          <h1>Job Tracking</h1>
          <p>
            Keep your opportunities organised and follow your application
            journey.
          </p>
        </div>

        {legacyJobs.length > 0 && (
          <div className="tracking-banner">
            <span>
              {legacyJobs.length} job(s) were saved earlier in this browser
              only. Move them to your account so they are never lost.
            </span>
            <button type="button" onClick={handleImportLegacy}>
              Move to my account
            </button>
          </div>
        )}

        {message && <div className="tracking-message">{message}</div>}
        {error && <div className="tracking-message tracking-message-error">{error}</div>}

        <section className="tracking-stats">
          <article>
            <span>Total tracked</span>
            <strong>{countFor("all")}</strong>
          </article>
          <article>
            <span>Applied</span>
            <strong>{countFor("applied")}</strong>
          </article>
          <article>
            <span>Interviews</span>
            <strong>{countFor("interview")}</strong>
          </article>
          <article>
            <span>Selected</span>
            <strong>{countFor("selected")}</strong>
          </article>
        </section>

        {stats &&
          (stats.upcoming_interviews.length > 0 ||
            stats.follow_ups_due.length > 0) && (
            <section className="tracking-upcoming">
              {stats.upcoming_interviews.length > 0 && (
                <div>
                  <h3>Upcoming interviews</h3>
                  <ul>
                    {stats.upcoming_interviews.map((item) => (
                      <li key={item.id}>
                        <strong>{item.job_title}</strong> · {item.company_name}
                        <span>{formatDateTime(item.interview_date)}</span>
                      </li>
                    ))}
                  </ul>
                </div>
              )}

              {stats.follow_ups_due.length > 0 && (
                <div>
                  <h3>Follow-ups due soon</h3>
                  <ul>
                    {stats.follow_ups_due.map((item) => (
                      <li key={item.id}>
                        <strong>{item.job_title}</strong> · {item.company_name}
                        <span>{formatDateTime(item.next_follow_up)}</span>
                      </li>
                    ))}
                  </ul>
                </div>
              )}
            </section>
          )}

        <section className="tracking-list-section">
          <div className="tracking-list-heading">
            <div>
              <h2>Your applications</h2>
              <p>{visible.length} displayed</p>
            </div>

            <div className="tracking-heading-actions">
              <button
                type="button"
                className="tracking-find-jobs"
                onClick={() => setShowAdd((open) => !open)}
              >
                <Plus size={15} /> Add manually
              </button>

              <Link to="/jobs" className="tracking-find-jobs">
                Find more jobs
              </Link>
            </div>
          </div>

          {showAdd && (
            <form className="tracking-add-form" onSubmit={handleAdd}>
              <label className="tracking-field">
                Company
                <input
                  value={form.company_name}
                  maxLength={255}
                  onChange={(event) =>
                    setForm({ ...form, company_name: event.target.value })
                  }
                />
              </label>

              <label className="tracking-field">
                Job title
                <input
                  value={form.job_title}
                  maxLength={255}
                  onChange={(event) =>
                    setForm({ ...form, job_title: event.target.value })
                  }
                />
              </label>

              <label className="tracking-field">
                Job link (optional)
                <input
                  type="url"
                  placeholder="https://..."
                  value={form.job_url}
                  onChange={(event) =>
                    setForm({ ...form, job_url: event.target.value })
                  }
                />
              </label>

              <label className="tracking-field">
                Status
                <select
                  value={form.status}
                  onChange={(event) =>
                    setForm({ ...form, status: event.target.value })
                  }
                >
                  {STATUSES.map((status) => (
                    <option key={status.value} value={status.value}>
                      {status.label}
                    </option>
                  ))}
                </select>
              </label>

              <button type="submit" className="tracking-save">
                Add application
              </button>
            </form>
          )}

          <input
            className="tracking-search"
            type="search"
            placeholder="Search by job, company or notes"
            value={search}
            onChange={(event) => setSearch(event.target.value)}
          />

          <div className="tracking-filters">
            {filters.map((filter) => (
              <button
                key={filter.value}
                className={activeFilter === filter.value ? "active" : ""}
                onClick={() => setActiveFilter(filter.value)}
              >
                {filter.label}
                <span>{countFor(filter.value)}</span>
              </button>
            ))}
          </div>

          {loading ? (
            <div className="tracking-empty">
              <p>Loading your applications...</p>
            </div>
          ) : visible.length === 0 ? (
            <div className="tracking-empty">
              <Bookmark size={35} />
              <h3>
                {applications.length === 0
                  ? "No jobs saved yet"
                  : "Nothing matches"}
              </h3>
              <p>
                {applications.length === 0
                  ? "Explore opportunities and save jobs you want to track."
                  : "Try another status or a different search."}
              </p>
              {applications.length === 0 && (
                <Link to="/jobs" className="tracking-find-jobs">
                  Explore jobs
                </Link>
              )}
            </div>
          ) : (
            <div className="tracking-job-list">
              {visible.map((application) => {
                const details = application.job_details;
                const isOpen = openId === application.id;

                return (
                  <article className="tracking-job-card" key={application.id}>
                    <div className="tracking-job-top">
                      <div className="tracking-job-icon">
                        <BriefcaseBusiness size={22} />
                      </div>

                      <div className="tracking-job-title">
                        <h3>{application.job_title}</h3>
                        <p>{application.company_name || "Company not specified"}</p>
                      </div>

                      <span className={`tracking-status ${application.status}`}>
                        {STATUS_LABELS[application.status]}
                      </span>
                    </div>

                    <div className="tracking-job-meta">
                      <span>
                        <MapPin size={15} />
                        {details?.location || "Location not specified"}
                      </span>
                      <span>{formatSalary(details)}</span>
                      {application.applied_date && (
                        <span>Applied {formatDate(application.applied_date)}</span>
                      )}
                      {application.interview_date && (
                        <span>
                          Interview {formatDateTime(application.interview_date)}
                        </span>
                      )}
                      {details && details.is_active === false && (
                        <span>No longer listed</span>
                      )}
                    </div>

                    <div className="tracking-job-controls">
                      <label>
                        Application status
                        <select
                          value={application.status}
                          disabled={busyId === application.id}
                          onChange={(event) =>
                            handleStatusChange(application, event.target.value)
                          }
                        >
                          {STATUSES.map((status) => (
                            <option key={status.value} value={status.value}>
                              {status.label}
                            </option>
                          ))}
                        </select>
                      </label>

                      <div className="tracking-job-actions">
                        {application.job_url && (
                          <a
                            href={application.job_url}
                            target="_blank"
                            rel="noopener noreferrer"
                            className="tracking-apply"
                          >
                            View job <ExternalLink size={14} />
                          </a>
                        )}

                        <button
                          type="button"
                          className="tracking-apply"
                          onClick={() =>
                            setOpenId(isOpen ? null : application.id)
                          }
                        >
                          Details{" "}
                          {isOpen ? (
                            <ChevronUp size={14} />
                          ) : (
                            <ChevronDown size={14} />
                          )}
                        </button>

                        <button
                          type="button"
                          className="tracking-remove"
                          disabled={busyId === application.id}
                          onClick={() => handleRemove(application)}
                          aria-label={`Remove ${application.job_title}`}
                          title="Remove from tracker"
                        >
                          <Trash2 size={17} />
                        </button>
                      </div>
                    </div>

                    {isOpen && (
                      <DetailsPanel
                        key={`${application.id}-${application.updated_at}`}
                        application={application}
                        busy={busyId === application.id}
                        onSave={handleSaveDetails}
                      />
                    )}
                  </article>
                );
              })}
            </div>
          )}
        </section>
      </main>
    </div>
  );
}
