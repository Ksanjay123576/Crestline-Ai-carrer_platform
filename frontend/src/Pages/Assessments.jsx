import { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { ArrowLeft, Clock, ListChecks, Trophy } from "lucide-react";

import api from "../api/axios";
import "./Practice.css";

const DIFFICULTY_LABELS = { easy: "Easy", medium: "Medium", hard: "Hard" };

function formatDate(value) {
  return new Date(value).toLocaleDateString("en-IN", {
    day: "numeric",
    month: "short",
  });
}

export default function Assessments() {
  const navigate = useNavigate();

  const [tests, setTests] = useState([]);
  const [performance, setPerformance] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const [category, setCategory] = useState("all");
  const [difficulty, setDifficulty] = useState("all");

  useEffect(() => {
    let cancelled = false;

    Promise.all([
      api.get("/assessments/"),
      api.get("/assessments/performance/"),
    ])
      .then(([testsResponse, performanceResponse]) => {
        if (cancelled) return;

        const data = testsResponse.data;

        setTests(Array.isArray(data) ? data : data.results || []);
        setPerformance(performanceResponse.data);
      })
      .catch(() => {
        if (!cancelled) {
          setError("Unable to load the practice tests. Please try again.");
        }
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });

    return () => {
      cancelled = true;
    };
  }, []);

  const categories = [...new Set(tests.map((test) => test.category))].sort();

  const visible = tests.filter(
    (test) =>
      (category === "all" || test.category === category) &&
      (difficulty === "all" ||
        (test.difficulty_levels || [test.difficulty]).includes(difficulty))
  );

  const weakTopics = performance?.topics?.filter((topic) => topic.percentage < 70) || [];

  const startTest = (testId, level) => {
    if (!level) return;

    navigate(`/assessments/${testId}/take?difficulty=${level}`);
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
        <p className="pt-eyebrow">PRACTICE</p>
        <h1>Practice tests</h1>
        <p className="pt-intro">
          Every topic has three separate tests: Easy, Medium and Hard. Pick a
          level to get 25 questions at exactly that level, with explanations
          for every answer. Retakes draw a fresh set of questions.
        </p>

        {error && <div className="pt-message pt-message-error">{error}</div>}
        {loading && <p className="pt-muted">Loading practice tests...</p>}

        {!loading && !error && (
          <>
            {performance && performance.attempts_completed > 0 && (
              <section className="pt-card">
                <h2>Your performance</h2>

                <div className="pt-stats">
                  <div>
                    <span>Tests taken</span>
                    <strong>{performance.attempts_completed}</strong>
                  </div>
                  <div>
                    <span>Average score</span>
                    <strong>{performance.average_percentage}%</strong>
                  </div>
                  <div>
                    <span>Best score</span>
                    <strong>{performance.best_percentage}%</strong>
                  </div>
                </div>

                {weakTopics.length > 0 && (
                  <>
                    <h3>Topics to practise</h3>
                    <ul className="pt-bars">
                      {weakTopics.slice(0, 5).map((topic) => (
                        <li key={topic.topic}>
                          <div className="pt-bar-label">
                            <span>{topic.topic}</span>
                            <span>
                              {topic.correct}/{topic.total} · {topic.percentage}%
                            </span>
                          </div>
                          <div className="pt-bar">
                            <div style={{ width: `${topic.percentage}%` }} />
                          </div>
                        </li>
                      ))}
                    </ul>
                  </>
                )}

                {performance.recent.length > 0 && (
                  <>
                    <h3>Recent attempts</h3>
                    <ul className="pt-recent">
                      {performance.recent.slice(0, 5).map((attempt) => (
                        <li key={attempt.attempt_id}>
                          <Link to={`/assessments/results/${attempt.attempt_id}`}>
                            {attempt.assessment_title}
                          </Link>
                          <span>
                            {attempt.percentage}% · {formatDate(attempt.completed_at)}
                          </span>
                        </li>
                      ))}
                    </ul>
                  </>
                )}
              </section>
            )}

            <div className="pt-filters">
              <label>
                Category
                <select
                  value={category}
                  onChange={(event) => setCategory(event.target.value)}
                >
                  <option value="all">All categories</option>
                  {categories.map((name) => (
                    <option key={name} value={name}>
                      {name}
                    </option>
                  ))}
                </select>
              </label>

              <label>
                Difficulty
                <select
                  value={difficulty}
                  onChange={(event) => setDifficulty(event.target.value)}
                >
                  <option value="all">Any difficulty</option>
                  {Object.entries(DIFFICULTY_LABELS).map(([value, label]) => (
                    <option key={value} value={value}>
                      {label}
                    </option>
                  ))}
                </select>
              </label>
            </div>

            {tests.length === 0 ? (
              <p className="pt-muted">No practice tests are available yet.</p>
            ) : visible.length === 0 ? (
              <p className="pt-muted">No tests match these filters.</p>
            ) : (
              <div className="pt-grid">
                {visible.map((test) => (
                  <article className="pt-test" key={test.id}>
                    <div className="pt-tags">
                      <span className="pt-tag">{test.category}</span>
                      <span className={`pt-tag level-${test.difficulty}`}>
                        {test.difficulty_levels?.length > 1
                          ? `${test.difficulty_levels.length} levels`
                          : DIFFICULTY_LABELS[test.difficulty]}
                      </span>
                    </div>

                    <h3>{test.title}</h3>
                    <p>{test.description}</p>

                    {test.difficulty_levels?.length > 0 && (
                      <>
                        <div className="pt-level-heading">Choose a level</div>
                        <div
                          className="pt-levels"
                          aria-label={`Start ${test.title} at a difficulty level`}
                        >
                          {test.difficulty_levels.map((level) => (
                            <button
                              key={level}
                              type="button"
                              className={`pt-level-button level-${level}`}
                              onClick={() => startTest(test.id, level)}
                              aria-label={`Start ${DIFFICULTY_LABELS[level]} test with ${test.difficulty_counts?.[level] ?? 0} questions`}
                            >
                              {DIFFICULTY_LABELS[level]}
                              <small>
                                {Math.min(
                                  test.difficulty_counts?.[level] ?? 0,
                                  25
                                )}{" "}
                                Qs
                              </small>
                            </button>
                          ))}
                        </div>
                      </>
                    )}

                    <div className="pt-meta">
                      <span>
                        <ListChecks size={15} /> {test.question_count} questions
                      </span>
                      <span>
                        <Clock size={15} /> {test.duration_minutes} min
                      </span>
                      {test.my_best_percentage != null && (
                        <span>
                          <Trophy size={15} /> Best {test.my_best_percentage}% ·{" "}
                          {test.my_attempts} attempt{test.my_attempts === 1 ? "" : "s"}
                        </span>
                      )}
                    </div>
                  </article>
                ))}
              </div>
            )}
          </>
        )}
      </main>
    </div>
  );
}
