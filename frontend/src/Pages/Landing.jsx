import { Link } from "react-router-dom";
import {
  BriefcaseBusiness,
  Gauge,
  GraduationCap,
  Bookmark,
  ListChecks,
  Upload,
  Sparkles,
  ArrowRight,
} from "lucide-react";

import { useAuth } from "../context/useAuth";
import "./Landing.css";

const FEATURES = [
  {
    icon: BriefcaseBusiness,
    title: "Real, current jobs",
    text: "Openings from Adzuna, Jooble and Jobicy, refreshed every day. Jobicy listings are filtered to roles open to India. Every job shows where it came from and when it was posted, and applying happens on the provider's page.",
  },
  {
    icon: Gauge,
    title: "A match score you can read",
    text: "See how your resume fits each job: the skills you have, the ones that are close, and the ones missing. The method is shown in the app, and it is an estimate, never a promise.",
  },
  {
    icon: GraduationCap,
    title: "What to learn next",
    text: "Crestline looks at the jobs that suit you best and shows the skills you are missing most often, with topics to study and a project idea for each.",
  },
  {
    icon: ListChecks,
    title: "Practice tests",
    text: "Timed multiple-choice tests in Python, SQL, Django, JavaScript, algorithms, aptitude and IT support. Choose Easy, Medium or Hard for 25 questions at that exact level, and every retake draws a fresh set. Every answer is explained, and you get a score for each topic.",
  },
  {
    icon: Bookmark,
    title: "One place for every application",
    text: "Save jobs, mark them applied, and follow each one through assessment, interview and offer. Keep notes, interview dates and follow-up reminders.",
  },
];

const STEPS = [
  {
    icon: Upload,
    title: "Upload your resume",
    text: "A PDF or DOCX, plus scanned PDFs when OCR is enabled. Crestline reads the skills on it.",
  },
  {
    icon: Sparkles,
    title: "See how you match",
    text: "Browse jobs with a match score and a plain breakdown for each.",
  },
  {
    icon: Bookmark,
    title: "Apply and track",
    text: "Save the good ones, apply, and keep your whole search organised.",
  },
];

export default function Landing() {
  const { user, loading } = useAuth();

  return (
    <div className="landing">
      <header className="landing-header">
        <Link to="/" className="landing-brand">
          crestline<span>.</span>
        </Link>

        <nav className="landing-nav">
          <a href="#features">Features</a>
          <a href="#how-it-works">How it works</a>
        </nav>

        <div className="landing-header-actions">
          {loading ? null : user ? (
            <Link to="/dashboard" className="landing-button primary">
              Open dashboard
            </Link>
          ) : (
            <>
              <Link to="/login" className="landing-link">
                Log in
              </Link>
              <Link to="/register" className="landing-button primary">
                Sign up
              </Link>
            </>
          )}
        </div>
      </header>

      <main>
        <section className="landing-hero">
          <p className="landing-eyebrow">
            <Sparkles size={15} /> BUILT FOR FRESHERS IN INDIA
          </p>

          <h1>
            Find real jobs. Know how well you fit.{" "}
            <span>Track every application.</span>
          </h1>

          <p className="landing-subtitle">
            Crestline gathers current openings, compares them with your
            resume, and shows the skills worth learning next, so you spend
            your time on the jobs you can actually get.
          </p>

          <div className="landing-cta">
            {loading ? null : user ? (
              <Link to="/dashboard" className="landing-button primary large">
                Go to your dashboard <ArrowRight size={18} />
              </Link>
            ) : (
              <>
                <Link to="/register" className="landing-button primary large">
                  Sign up free <ArrowRight size={18} />
                </Link>
                <Link to="/login" className="landing-button secondary large">
                  Log in
                </Link>
              </>
            )}
          </div>
        </section>

        <section id="features" className="landing-section">
          <h2>Everything for your job search, in one place</h2>

          <div className="landing-grid">
            {FEATURES.map(({ icon: Icon, title, text }) => (
              <article key={title} className="landing-card">
                <div className="landing-icon">
                  <Icon size={22} />
                </div>
                <h3>{title}</h3>
                <p>{text}</p>
              </article>
            ))}
          </div>
        </section>

        <section id="how-it-works" className="landing-section alt">
          <h2>How it works</h2>

          <ol className="landing-steps">
            {STEPS.map(({ icon: Icon, title, text }, index) => (
              <li key={title}>
                <span className="landing-step-number">{index + 1}</span>
                <div className="landing-icon small">
                  <Icon size={19} />
                </div>
                <h3>{title}</h3>
                <p>{text}</p>
              </li>
            ))}
          </ol>
        </section>

        <section className="landing-section">
          <div className="landing-notes">
            <h2>Good to know</h2>
            <ul>
              <li>
                Job sites share a short preview of each posting, so a match
                score is an estimate based on the text available.
              </li>
              <li>
                Apply buttons open the job on Adzuna, Jooble or Jobicy, where
                you finish the application.
              </li>
              <li>
                Scanned PDFs can be read when OCR is enabled on the server.
                Otherwise, use a text-based PDF or a DOCX.
              </li>
              <li>
                Mock interviews support typed and voice-dictated answers, using
                a built-in practice evaluator by default. AI feedback and OCR
                can be enabled with Gemini.
              </li>
            </ul>
          </div>
        </section>
      </main>

      <footer className="landing-footer">
        <span>
          crestline<span className="dot">.</span> A career-preparation project
          for freshers.
        </span>
        <span>
          Job listings are provided by Adzuna, Jooble and Jobicy.
        </span>
      </footer>
    </div>
  );
}
