import { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import {
  LayoutDashboard,
  BriefcaseBusiness,
  FileText,
  Target,
  Bookmark,
  UserRound,
  LogOut,
  ArrowUpRight,
  Search,
  Bell,
  Sparkles,
  CalendarClock,
  Gauge,
  ListChecks,
} from "lucide-react";

import api from "../api/axios";
import MatchBadge from "../components/MatchBadge";
import { useAuth } from "../context/useAuth";
import "./Dashboard.css";

const PRIORITY_CLASS = { High: "high", Medium: "medium", Low: "low" };

function timeAgo(value) {
  if (!value) return "";

  const days = Math.floor((Date.now() - new Date(value).getTime()) / 86400000);

  if (days <= 0) return "today";
  if (days === 1) return "yesterday";
  if (days < 30) return `${days} days ago`;

  return `${Math.floor(days / 30)} month(s) ago`;
}

function formatDateTime(value) {
  if (!value) return "";

  return new Date(value).toLocaleString("en-IN", {
    day: "numeric",
    month: "short",
    hour: "numeric",
    minute: "2-digit",
  });
}

export default function Dashboard() {
  const { user, logout } = useAuth();
  const navigate = useNavigate();

  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    let cancelled = false;

    api
      .get("/dashboard/")
      .then((response) => {
        if (!cancelled) setData(response.data);
      })
      .catch(() => {
        if (!cancelled) {
          setError("Unable to load your dashboard. Please try again.");
        }
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });

    return () => {
      cancelled = true;
    };
  }, []);

  const handleLogout = async () => {
    await logout();
    navigate("/login", { replace: true });
  };

  const username = user?.username || "Candidate";
  const displayName = user?.first_name || username;

  const profile = data?.profile;
  const resume = data?.resume;
  const applications = data?.applications;
  const practice = data?.practice;

  const hasPractice =
    practice &&
    (practice.assessments.attempts > 0 || practice.interviews.sessions > 0);

  return (
    <div className="crestline-layout">
      <aside className="sidebar">
        <Link to="/dashboard" className="sidebar-brand">
          crestline<span>.</span>
        </Link>

        <p className="sidebar-label">WORKSPACE</p>

        <nav className="sidebar-nav">
          <Link to="/dashboard" className="sidebar-link active">
            <LayoutDashboard size={19} />
            Dashboard
          </Link>

          <Link to="/jobs" className="sidebar-link">
            <BriefcaseBusiness size={19} />
            Find Jobs
          </Link>

          <Link to="/job-tracking" className="sidebar-link">
            <Bookmark size={19} />
            Job Tracking
          </Link>

          <Link to="/resumes" className="sidebar-link">
            <FileText size={19} />
            Resumes
          </Link>

          <Link to="/assessments" className="sidebar-link">
            <ListChecks size={19} />
            Practice Tests
          </Link>

          <Link to="/profile" className="sidebar-link">
            <UserRound size={19} />
            Profile
          </Link>

          <Link to="/interviews" className="sidebar-link">
            <Target size={19} />
            Interview Prep
          </Link>
        </nav>

        <div className="sidebar-bottom">
          <Link to="/profile" className="sidebar-user">
            <div className="user-avatar">
              {username.charAt(0).toUpperCase()}
            </div>
            <div className="user-info">
              <strong>{username}</strong>
              <span>Candidate</span>
            </div>
          </Link>

          <button className="sidebar-logout" onClick={handleLogout}>
            <LogOut size={18} />
            Logout
          </button>
        </div>
      </aside>

      <main className="dashboard-main">
        <header className="topbar">
          <div>
            <span className="topbar-heading">Workspace</span>
            <span className="topbar-subheading"> / Dashboard</span>
          </div>

          <div className="topbar-actions">
            <button className="icon-button" aria-label="Search">
              <Search size={19} />
            </button>
            <button className="icon-button" aria-label="Notifications">
              <Bell size={19} />
            </button>
            <Link to="/profile" className="topbar-avatar">
              {username.charAt(0).toUpperCase()}
            </Link>
          </div>
        </header>

        <div className="dashboard-content">
          <section className="welcome-section">
            <div>
              <p className="welcome-eyebrow">
                <Sparkles size={15} /> YOUR CAREER WORKSPACE
              </p>
              <h1>Welcome back, {displayName}!</h1>
              <p>
                {data?.next_actions?.length
                  ? "Here is what will move your search forward today."
                  : "Your next opportunity starts with one small step."}
              </p>
            </div>

            <Link to="/jobs" className="primary-action">
              Explore jobs <ArrowUpRight size={18} />
            </Link>
          </section>

          {loading && <p className="dash-muted">Loading your dashboard...</p>}
          {error && <p className="dash-error">{error}</p>}

          {data && (
            <>
              <section className="overview-section">
                <div className="section-heading">
                  <div>
                    <h2>Your overview</h2>
                    <p>Your career progress at a glance</p>
                  </div>
                </div>

                <div className="overview-grid">
                  <article className="overview-card">
                    <div className="overview-icon purple">
                      <Gauge size={21} />
                    </div>
                    <span>Profile completion</span>
                    <strong>{profile.completion}%</strong>
                    <div className="dash-progress" aria-hidden="true">
                      <div style={{ width: `${profile.completion}%` }} />
                    </div>
                    <Link to="/profile">
                      {profile.completion < 100 ? "Complete profile" : "View profile"}{" "}
                      <ArrowUpRight size={15} />
                    </Link>
                  </article>

                  <article className="overview-card">
                    <div className="overview-icon orange">
                      <FileText size={21} />
                    </div>
                    <span>Resume</span>
                    <strong>
                      {resume.primary ? `${resume.primary.skills_count} skills` : "None yet"}
                    </strong>
                    <p>
                      {resume.primary
                        ? resume.primary.title
                        : "Upload one to unlock job match scores"}
                    </p>
                    <Link to="/resumes">
                      {resume.primary ? "Manage resumes" : "Upload resume"}{" "}
                      <ArrowUpRight size={15} />
                    </Link>
                  </article>

                  <article className="overview-card">
                    <div className="overview-icon blue">
                      <Bookmark size={21} />
                    </div>
                    <span>Applications tracked</span>
                    <strong>{applications.total}</strong>
                    <p>
                      {applications.active} active ·{" "}
                      {applications.by_status.saved} saved
                    </p>
                    <Link to="/job-tracking">
                      Open tracker <ArrowUpRight size={15} />
                    </Link>
                  </article>

                  <article className="overview-card">
                    <div className="overview-icon green">
                      <CalendarClock size={21} />
                    </div>
                    <span>Upcoming interviews</span>
                    <strong>{applications.upcoming_interviews.length}</strong>
                    <p>
                      {applications.upcoming_interviews[0]
                        ? formatDateTime(
                            applications.upcoming_interviews[0].interview_date
                          )
                        : "None scheduled"}
                    </p>
                    <Link to="/job-tracking">
                      View schedule <ArrowUpRight size={15} />
                    </Link>
                  </article>
                </div>
              </section>

              <section className="bottom-grid">
                <article className="profile-panel">
                  <div className="panel-heading">
                    <div>
                      <h2>Recommended for you</h2>
                      <p>
                        Recent jobs that fit your resume
                        {profile.target_roles.length > 0 && ", your target roles first"}
                      </p>
                    </div>
                  </div>

                  {data.needs_resume ? (
                    <p className="dash-muted">
                      <Link to="/resumes">Upload your resume</Link> to see
                      personalised job recommendations.
                    </p>
                  ) : data.recommended_jobs.length === 0 ? (
                    <p className="dash-muted">
                      No new matches right now. Try syncing more jobs or
                      checking the <Link to="/jobs">job list</Link>.
                    </p>
                  ) : (
                    <ul className="dash-list">
                      {data.recommended_jobs.map((job) => (
                        <li key={job.id} className="dash-job">
                          <div>
                            <strong>{job.title}</strong>
                            <span>
                              {[job.company_name, job.location]
                                .filter(Boolean)
                                .join(" · ") || "Details on the job page"}
                              {job.posted_at ? ` · ${timeAgo(job.posted_at)}` : ""}
                            </span>
                            {job.missing_skills.length > 0 && (
                              <span className="dash-missing">
                                Missing: {job.missing_skills.join(", ")}
                              </span>
                            )}
                          </div>
                          <MatchBadge
                            match={{ score: job.score, confidence: job.confidence }}
                          />
                        </li>
                      ))}
                    </ul>
                  )}

                  {data.recommended_jobs.length > 0 && (
                    <Link to="/jobs" className="dash-more">
                      See all jobs <ArrowUpRight size={15} />
                    </Link>
                  )}
                </article>

                <article className="profile-panel">
                  <div className="panel-heading">
                    <div>
                      <h2>Next actions</h2>
                      <p>Based on your profile and applications</p>
                    </div>
                  </div>

                  {data.next_actions.length === 0 ? (
                    <p className="dash-muted">
                      You are all caught up. Keep exploring new jobs.
                    </p>
                  ) : (
                    <ul className="dash-list">
                      {data.next_actions.map((action) => (
                        <li key={action.key} className="dash-action">
                          <div>
                            <strong>{action.title}</strong>
                            <span>{action.description}</span>
                          </div>
                          <Link to={action.link} aria-label={action.title}>
                            <ArrowUpRight size={17} />
                          </Link>
                        </li>
                      ))}
                    </ul>
                  )}
                </article>
              </section>

              <section className="bottom-grid">
                <article className="profile-panel">
                  <div className="panel-heading">
                    <div>
                      <h2>Skills to build</h2>
                      <p>
                        {data.skill_gaps.skills.length > 0
                          ? `Most often missing in your ${data.skill_gaps.based_on_jobs} best-matching jobs`
                          : "Skill gaps appear once your resume is matched with jobs"}
                      </p>
                    </div>
                  </div>

                  {data.skill_gaps.skills.length > 0 && (
                    <ul className="dash-list">
                      {data.skill_gaps.skills.map((gap) => (
                        <li key={gap.skill} className="dash-action">
                          <div>
                            <strong>
                              {gap.skill}{" "}
                              <span
                                className={`dash-chip ${PRIORITY_CLASS[gap.priority]}`}
                              >
                                {gap.priority}
                              </span>
                            </strong>
                            <span>
                              In {gap.jobs_count} of{" "}
                              {data.skill_gaps.based_on_jobs} jobs ·{" "}
                              {gap.topics.join(", ")}
                            </span>
                            <span>Project idea: {gap.project}</span>
                          </div>
                        </li>
                      ))}
                    </ul>
                  )}
                </article>

                <article className="profile-panel">
                  <div className="panel-heading">
                    <div>
                      <h2>Coming up</h2>
                      <p>Interviews and follow-ups</p>
                    </div>
                  </div>

                  {applications.upcoming_interviews.length === 0 &&
                  applications.follow_ups_due.length === 0 ? (
                    <p className="dash-muted">
                      Nothing scheduled. Add interview dates and reminders in
                      your <Link to="/job-tracking">tracker</Link>.
                    </p>
                  ) : (
                    <ul className="dash-list">
                      {applications.upcoming_interviews.map((item) => (
                        <li key={`i-${item.id}`} className="dash-action">
                          <div>
                            <strong>Interview: {item.job_title}</strong>
                            <span>
                              {item.company_name} ·{" "}
                              {formatDateTime(item.interview_date)}
                            </span>
                          </div>
                        </li>
                      ))}
                      {applications.follow_ups_due.map((item) => (
                        <li key={`f-${item.id}`} className="dash-action">
                          <div>
                            <strong>Follow up: {item.job_title}</strong>
                            <span>
                              {item.company_name} ·{" "}
                              {formatDateTime(item.next_follow_up)}
                            </span>
                          </div>
                        </li>
                      ))}
                    </ul>
                  )}

                  <div className="dash-practice">
                    <h3>Practice</h3>
                    {hasPractice ? (
                      <p className="dash-muted">
                        Assessments: {practice.assessments.attempts} taken
                        {practice.assessments.average_score != null &&
                          `, average ${practice.assessments.average_score}%`}
                        {" · "}Mock interviews: {practice.interviews.sessions}
                        {practice.interviews.average_score != null &&
                          `, average ${practice.interviews.average_score}`}{" "}
                        <Link to="/assessments">Practise tests</Link> ·{" "}
                        <Link to="/interviews">Mock interviews</Link>
                      </p>
                    ) : (
                      <p className="dash-muted">
                        No practice sessions yet.{" "}
                        <Link to="/assessments">Take a practice test</Link> or{" "}
                        <Link to="/interviews">start a mock interview</Link>.
                      </p>
                    )}
                  </div>
                </article>
              </section>
            </>
          )}
        </div>
      </main>
    </div>
  );
}
