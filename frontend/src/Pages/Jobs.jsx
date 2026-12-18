
import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  BriefcaseBusiness,
  MapPin,
  Search,
  ExternalLink,
  X,
  CalendarDays,
  Building2,
  Eye,
} from "lucide-react";

import api from "../api/axios";
import MatchBadge from "../components/MatchBadge";
import MatchBreakdown from "../components/MatchBreakdown";
import SaveJobButton from "../components/SaveJobButton";

import "./Jobs.css";

const SOURCE_LABELS = {
  adzuna: "Adzuna",
  jooble: "Jooble",
  jobicy: "Jobicy",
};

// The jobs API accepts up to 50 ids per match request and page size 50.
const PAGE_SIZE = 50;

function sourceLabel(source) {
  return SOURCE_LABELS[source] || source;
}

function timeAgo(date) {
  if (!date) return "";

  const parsedDate = new Date(date);

  if (Number.isNaN(parsedDate.getTime())) return "";

  const days = Math.floor((Date.now() - parsedDate.getTime()) / 86400000);

  if (days <= 0) return "today";
  if (days === 1) return "yesterday";
  if (days < 30) return `${days} days ago`;

  const months = Math.floor(days / 30);

  return months === 1 ? "1 month ago" : `${months} months ago`;
}

function formatSalary(min, max, currency = "INR", estimated = false) {
  const text = formatSalaryRange(min, max, currency);

  return estimated && text !== "Salary not disclosed"
    ? `${text} (estimated)`
    : text;
}

function formatSalaryRange(min, max, currency = "INR") {
  if (min == null && max == null) {
    return "Salary not disclosed";
  }

  const formatAmount = (amount) => {
    if (currency === "INR") {
      return `₹${(Number(amount) / 100000)
        .toFixed(2)
        .replace(/\.?0+$/, "")} LPA`;
    }

    return `${currency} ${Number(amount).toLocaleString()}`;
  };

  if (min != null && max != null) {
    return `${formatAmount(min)} – ${formatAmount(max)}`;
  }

  if (min != null) return `From ${formatAmount(min)}`;

  return `Up to ${formatAmount(max)}`;
}

function cleanDescription(description = "") {
  return description
    .replace(/<[^>]*>/g, " ")
    .replace(/&nbsp;/g, " ")
    .replace(/&amp;/g, "&")
    .replace(/&quot;/g, '"')
    .replace(/&#39;/g, "'")
    .replace(/\s+/g, " ")
    .trim();
}

function formatDate(date) {
  if (!date) return "Posting date unavailable";

  const parsedDate = new Date(date);

  if (Number.isNaN(parsedDate.getTime())) {
    return "Posting date unavailable";
  }

  return parsedDate.toLocaleDateString("en-IN", {
    day: "numeric",
    month: "short",
    year: "numeric",
  });
}

export default function Jobs() {
  const [jobs, setJobs] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [page, setPage] = useState(1);
  const [count, setCount] = useState(0);
  const [selectedJob, setSelectedJob] = useState(null);
  const [matches, setMatches] = useState({});
  const [matchStatus, setMatchStatus] = useState("idle");

  // Jobs in the user's tracker: {jobId: {id, status}}.
  const [tracked, setTracked] = useState({});
  const [trackingJobId, setTrackingJobId] = useState(null);
  const [trackerError, setTrackerError] = useState("");

  const [filters, setFilters] = useState({
    search: "",
    location: "",
    experience_level: "",
    employment_type: "",
  });

  const [appliedFilters, setAppliedFilters] = useState(filters);

  // Fetch jobs from Django API.
  useEffect(() => {
    let cancelled = false;

    const fetchJobs = async () => {
      try {
        setLoading(true);
        setError("");

        const params = {
          page,
          page_size: PAGE_SIZE,
          ...appliedFilters,
        };

        Object.keys(params).forEach((key) => {
          if (params[key] === "") {
            delete params[key];
          }
        });

        const response = await api.get("/jobs/", { params });

        if (cancelled) return;

        const data = response.data;
        const list = Array.isArray(data) ? data : data.results || [];

        setJobs(list);
        setCount(Array.isArray(data) ? data.length : data.count || 0);
        setMatches({});
        setLoading(false);

        // Saved/tracked state and match scores are loaded separately, so a
        // problem with either never hides the job list.
        if (list.length > 0) {
          try {
            const trackedResponse = await api.get("/applications/", {
              params: { jobs: list.map((job) => job.id).join(",") },
            });

            if (cancelled) return;

            const trackedData = trackedResponse.data;
            const rows = Array.isArray(trackedData)
              ? trackedData
              : trackedData.results || [];

            setTracked((previous) => {
              const next = { ...previous };

              list.forEach((job) => {
                delete next[job.id];
              });

              rows.forEach((row) => {
                next[row.job] = { id: row.id, status: row.status };
              });

              return next;
            });
          } catch {
            // The save buttons simply start as "Save Job".
          }

          try {
            const matchResponse = await api.get("/jobs/matches/", {
              params: { ids: list.map((job) => job.id).join(",") },
            });

            if (cancelled) return;

            const byJob = {};

            matchResponse.data.results.forEach((row) => {
              byJob[row.job_id] = row;
            });

            setMatches(byJob);
            setMatchStatus("ready");
          } catch (matchError) {
            if (cancelled) return;

            setMatchStatus(
              matchError.response?.data?.code === "no_resume"
                ? "no_resume"
                : "unavailable"
            );
          }
        }
      } catch (err) {
        if (cancelled) return;

        setError(
          err.response?.data?.detail ||
            "Unable to load jobs. Please try again."
        );
      } finally {
        if (!cancelled) {
          setLoading(false);
        }
      }
    };

    fetchJobs();

    return () => {
      cancelled = true;
    };
  }, [page, appliedFilters]);

  // Search and filter handlers.
  const handleFilterChange = (event) => {
    const { name, value } = event.target;

    setFilters((previous) => ({
      ...previous,
      [name]: value,
    }));
  };

  const handleSearch = (event) => {
    event.preventDefault();
    setPage(1);
    setAppliedFilters({ ...filters });
  };

  const handleReset = () => {
    const emptyFilters = {
      search: "",
      location: "",
      experience_level: "",
      employment_type: "",
    };

    setFilters(emptyFilters);
    setAppliedFilters(emptyFilters);
    setPage(1);
  };

  // Save a job to the tracker, or remove it again if it is only "saved".
  const handleSaveJob = async (job) => {
    const current = tracked[job.id];

    // Jobs already applied to (or further along) are managed in the tracker.
    if (current && current.status !== "saved") return;

    try {
      setTrackingJobId(job.id);
      setTrackerError("");

      if (current) {
        await api.delete(`/applications/${current.id}/`);

        setTracked((previous) => {
          const next = { ...previous };
          delete next[job.id];
          return next;
        });
      } else {
        const response = await api.post("/applications/", {
          job: job.id,
          status: "saved",
        });

        setTracked((previous) => ({
          ...previous,
          [job.id]: { id: response.data.id, status: response.data.status },
        }));
      }
    } catch (err) {
      setTrackerError(
        err.response?.data?.job?.[0] ||
          "Could not update your saved jobs. Please try again."
      );
    } finally {
      setTrackingJobId(null);
    }
  };

  const totalPages = Math.ceil(count / PAGE_SIZE);

  return (
    <div className="jobs-page">
      <header className="jobs-header">
        <a href="/dashboard" className="brand">
          crestline<span>.</span>
        </a>

        <a href="/dashboard" className="jobs-dashboard-link">
          Dashboard
        </a>
      </header>

      <main className="jobs-content">
        <p className="eyebrow">CAREER OPPORTUNITIES</p>

        <h1>Find your next opportunity</h1>

        <p className="jobs-subtitle">
          Discover opportunities that match your skills and career goals.
        </p>

        <form className="jobs-filter-card" onSubmit={handleSearch}>
          <div className="jobs-filter-grid">
            <label>
              Search jobs

              <div className="jobs-input-wrap">
                <Search size={18} />

                <input
                  name="search"
                  value={filters.search}
                  onChange={handleFilterChange}
                  placeholder="Search by job title, role or company"
                />
              </div>
            </label>

            <label>
              Location

              <div className="jobs-input-wrap">
                <MapPin size={18} />

                <input
                  name="location"
                  value={filters.location}
                  onChange={handleFilterChange}
                  placeholder="Hyderabad..."
                />
              </div>
            </label>

            <label>
              Experience level

              <select
                name="experience_level"
                value={filters.experience_level}
                onChange={handleFilterChange}
              >
                <option value="">All experience levels</option>
                <option value="fresher">Fresher</option>
                <option value="entry">Entry level</option>
                <option value="mid">Mid level</option>
                <option value="senior">Senior</option>
                <option value="not_specified">Not specified</option>
              </select>
            </label>

            <label>
              Employment type

              <input
                name="employment_type"
                value={filters.employment_type}
                onChange={handleFilterChange}
                placeholder="Full-time, Contract..."
              />
            </label>
          </div>

          <div className="jobs-filter-actions">
            <button
              type="button"
              className="jobs-reset-button"
              onClick={handleReset}
            >
              Reset
            </button>

            <button type="submit" className="jobs-search-button">
              <Search size={17} />
              Search jobs
            </button>
          </div>
        </form>

        <section className="jobs-results">
          <div className="jobs-results-heading">
            <div>
              <h2>Available jobs</h2>
              <p>{count} opportunities found</p>
            </div>
          </div>

          {trackerError && (
            <div className="jobs-message jobs-error">{trackerError}</div>
          )}

          {!loading && !error && matchStatus === "no_resume" && (
            <div className="match-banner">
              <span>
                See how well you match each job.
              </span>
              <Link to="/resumes">Upload your resume</Link>
            </div>
          )}

          {loading && (
            <div className="jobs-message">
              Loading opportunities...
            </div>
          )}

          {!loading && error && (
            <div className="jobs-message jobs-error">
              {error}
            </div>
          )}

          {!loading && !error && jobs.length === 0 && (
            <div className="jobs-message">
              <BriefcaseBusiness size={30} />
              <h3>No jobs found</h3>
              <p>Try changing your search or filters.</p>
            </div>
          )}

          {!loading && !error && jobs.length > 0 && (
            <div className="jobs-grid">
              {jobs.map((job) => (
                <article className="job-card" key={job.id}>
                  <div className="job-card-top">
                    <div className="job-icon">
                      <BriefcaseBusiness size={23} />
                    </div>

                    <div className="job-title-area">
                      <h3>{job.title}</h3>
                      <p>
                        {job.company_name || "Company not specified"}
                      </p>
                    </div>
                  </div>

                  <div className="job-card-badges">
                    <span className="job-source">
                      {sourceLabel(job.source)}
                    </span>

                    <MatchBadge match={matches[job.id]} />
                  </div>

                  <div className="job-meta">
                    <span>
                      <MapPin size={15} />
                      {job.location || "Location not specified"}
                    </span>

                    <span>
                      <BriefcaseBusiness size={15} />
                      {job.experience_level?.replace("_", " ") ||
                        "Not specified"}
                    </span>

                    {job.employment_type && (
                      <span>{job.employment_type}</span>
                    )}

                    {job.source_site && (
                      <span>via {job.source_site}</span>
                    )}
                  </div>

                  <p className="job-salary">
                    {formatSalary(
                      job.salary_min,
                      job.salary_max,
                      job.currency,
                      job.salary_is_estimated
                    )}
                  </p>

                  <p className="job-description">
                    {cleanDescription(job.description).slice(0, 220) ||
                      "No job description available."}

                    {cleanDescription(job.description).length > 220
                      ? "..."
                      : ""}
                  </p>

                  <div className="job-card-footer">
                    <span className="job-posted-date">
                      {job.posted_at
                        ? `Posted ${formatDate(job.posted_at)} · ${timeAgo(job.posted_at)}`
                        : "Posting date unavailable"}
                    </span>

                    <div className="job-card-actions">
                      <button
                        type="button"
                        className="job-details-button"
                        onClick={() => setSelectedJob(job)}
                      >
                        <Eye size={15} />
                        View Details
                      </button>

                      <SaveJobButton
                        tracked={tracked[job.id]}
                        busy={trackingJobId === job.id}
                        onToggle={() => handleSaveJob(job)}
                      />

                      {job.apply_url && (
                        <a
                          href={job.apply_url}
                          target="_blank"
                          rel="noopener noreferrer"
                          className="job-apply-button"
                        >
                          Apply on {sourceLabel(job.source)}{" "}
                          <ExternalLink size={15} />
                        </a>
                      )}
                    </div>
                  </div>
                </article>
              ))}
            </div>
          )}

          {!loading && !error && totalPages > 1 && (
            <div className="jobs-pagination">
              <button
                disabled={page === 1}
                onClick={() => setPage((current) => current - 1)}
              >
                Previous
              </button>

              <span>
                Page {page} of {totalPages}
              </span>

              <button
                disabled={page >= totalPages}
                onClick={() => setPage((current) => current + 1)}
              >
                Next
              </button>
            </div>
          )}
        </section>
      </main>

      {/* Job Details Modal */}
      {selectedJob && (
        <div
          className="job-modal-overlay"
          onClick={() => setSelectedJob(null)}
        >
          <section
            className="job-details-modal"
            role="dialog"
            aria-modal="true"
            aria-labelledby="job-modal-title"
            onClick={(event) => event.stopPropagation()}
          >
            <div className="job-modal-header">
              <div>
                <span className="job-modal-eyebrow">
                  JOB DETAILS
                </span>

                <h2 id="job-modal-title">
                  {selectedJob.title}
                </h2>

                <p>
                  {selectedJob.company_name || "Company not specified"}
                </p>
              </div>

              <button
                type="button"
                className="job-modal-close"
                onClick={() => setSelectedJob(null)}
                aria-label="Close job details"
              >
                <X size={21} />
              </button>
            </div>

            <div className="job-modal-meta">
              <span>
                <MapPin size={16} />
                {selectedJob.location || "Location not specified"}
              </span>

              <span>
                <BriefcaseBusiness size={16} />
                {selectedJob.experience_level?.replace("_", " ") ||
                  "Experience not specified"}
              </span>

              <span>
                <Building2 size={16} />
                {selectedJob.employment_type ||
                  "Employment type not specified"}
              </span>

              <span>
                <CalendarDays size={16} />
                {formatDate(selectedJob.posted_at)}
              </span>
            </div>

            <div className="job-modal-salary">
              <span>Salary</span>

              <strong>
                {formatSalary(
                  selectedJob.salary_min,
                  selectedJob.salary_max,
                  selectedJob.currency,
                  selectedJob.salary_is_estimated
                )}
              </strong>
            </div>

            <div className="job-modal-description">
              <h3>Job description</h3>

              <p>
                {cleanDescription(selectedJob.description) ||
                  "No job description is available for this opportunity."}
              </p>

              <p className="job-modal-note">
                This is a short preview supplied by{" "}
                {sourceLabel(selectedJob.source)}. The full description and
                the application are on their page.
              </p>
            </div>

            <MatchBreakdown key={selectedJob.id} jobId={selectedJob.id} />

            <div className="job-modal-footer">
              <span>
                Source: {sourceLabel(selectedJob.source)}
                {selectedJob.source_site
                  ? ` (via ${selectedJob.source_site})`
                  : ""}
              </span>

              <div className="job-card-actions">
                <SaveJobButton
                  tracked={tracked[selectedJob.id]}
                  busy={trackingJobId === selectedJob.id}
                  onToggle={() => handleSaveJob(selectedJob)}
                />

                {selectedJob.apply_url && (
                  <a
                    href={selectedJob.apply_url}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="job-apply-button"
                  >
                    Apply on {sourceLabel(selectedJob.source)}{" "}
                    <ExternalLink size={15} />
                  </a>
                )}
              </div>
            </div>
          </section>
        </div>
      )}
    </div>
  );
}
