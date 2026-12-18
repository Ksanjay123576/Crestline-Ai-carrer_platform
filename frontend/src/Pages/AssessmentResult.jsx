import { useEffect, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { ArrowLeft, Check, X } from "lucide-react";

import api from "../api/axios";
import "./Practice.css";

const DIFFICULTY_LABELS = { easy: "Easy", medium: "Medium", hard: "Hard" };

function verdict(percentage) {
  if (percentage >= 80) return "Excellent work";
  if (percentage >= 60) return "Good job";
  if (percentage >= 40) return "Keep practising";
  return "Needs more practice";
}

function formatDuration(totalSeconds) {
  if (totalSeconds == null) return "-";

  const minutes = Math.floor(totalSeconds / 60);
  const seconds = totalSeconds % 60;

  return `${minutes}m ${String(seconds).padStart(2, "0")}s`;
}

export default function AssessmentResult() {
  const { attemptId } = useParams();
  const navigate = useNavigate();

  const [result, setResult] = useState(null);
  const [error, setError] = useState("");
  const [filter, setFilter] = useState("all");

  useEffect(() => {
    let cancelled = false;

    api
      .get(`/assessments/attempts/${attemptId}/result/`)
      .then((response) => {
        if (!cancelled) setResult(response.data);
      })
      .catch(() => {
        if (!cancelled) setError("We could not find this result.");
      });

    return () => {
      cancelled = true;
    };
  }, [attemptId]);

  if (error) {
    return (
      <div className="pt-page">
        <main className="pt-content">
          <div className="pt-message pt-message-error">{error}</div>
          <Link to="/assessments" className="pt-back">
            <ArrowLeft size={17} /> Back to practice tests
          </Link>
        </main>
      </div>
    );
  }

  if (!result) {
    return (
      <div className="pt-page">
        <main className="pt-content">
          <p className="pt-muted">Loading your result...</p>
        </main>
      </div>
    );
  }

  const percentage = Number(result.percentage);
  const wrongCount = result.review.filter(
    (item) => item.answered && !item.is_correct
  ).length;

  const shown = result.review.filter((item) => {
    if (filter === "wrong") return item.answered && !item.is_correct;
    if (filter === "unanswered") return !item.answered;

    return true;
  });

  const expired = result.status === "expired";

  return (
    <div className="pt-page">
      <header className="pt-header">
        <Link to="/dashboard" className="pt-brand">
          crestline<span>.</span>
        </Link>

        <Link to="/assessments" className="pt-back">
          <ArrowLeft size={17} />
          Practice tests
        </Link>
      </header>

      <main className="pt-content">
        <p className="pt-eyebrow">RESULT</p>
        <h1>{result.assessment_title}</h1>
        {result.difficulty && (
          <p className="pt-muted">
            {DIFFICULTY_LABELS[result.difficulty] || result.difficulty} level
          </p>
        )}

        <section className="pt-card pt-summary">
          <div className="pt-score">
            <strong>{percentage}%</strong>
            <span>{expired ? "Time ran out" : verdict(percentage)}</span>
          </div>

          <div className="pt-stats">
            <div>
              <span>Score</span>
              <strong>
                {result.score}/{result.total_points}
              </strong>
            </div>
            <div>
              <span>Correct</span>
              <strong>
                {result.correct_count}/{result.question_count}
              </strong>
            </div>
            <div>
              <span>Unanswered</span>
              <strong>{result.unanswered_count}</strong>
            </div>
            <div>
              <span>Time</span>
              <strong>
                {formatDuration(result.time_taken_seconds)} of {result.duration_minutes}m
              </strong>
            </div>
          </div>

          <div className="pt-actions">
            {result.difficulty ? (
              <button
                type="button"
                className="pt-button"
                onClick={() =>
                  navigate(
                    `/assessments/${result.assessment}/take?difficulty=${result.difficulty}`
                  )
                }
              >
                Retake {DIFFICULTY_LABELS[result.difficulty] || result.difficulty}
              </button>
            ) : (
              <Link to="/assessments" className="pt-button">
                Choose a level
              </Link>
            )}
            <Link to="/assessments" className="pt-button secondary">
              All tests
            </Link>
          </div>
        </section>

        {result.topic_breakdown.length > 0 && (
          <section className="pt-card">
            <h2>Score by topic</h2>
            <ul className="pt-bars">
              {result.topic_breakdown.map((topic) => (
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
            <p className="pt-muted">Topics are listed weakest first.</p>
          </section>
        )}

        <section className="pt-card">
          <h2>Review your answers</h2>

          <div className="pt-tabs">
            {[
              ["all", `All (${result.review.length})`],
              ["wrong", `Wrong (${wrongCount})`],
              ["unanswered", `Unanswered (${result.unanswered_count})`],
            ].map(([value, label]) => (
              <button
                key={value}
                type="button"
                className={filter === value ? "active" : ""}
                onClick={() => setFilter(value)}
              >
                {label}
              </button>
            ))}
          </div>

          {shown.length === 0 && (
            <p className="pt-muted">Nothing to show here.</p>
          )}

          {shown.map((item) => (
            <article className="pt-review" key={item.question_id}>
              <div className="pt-question-head">
                <span>
                  Question {item.order}
                  {!item.answered && " · not answered"}
                </span>
                {item.topic && <span className="pt-tag">{item.topic}</span>}
                {item.difficulty && (
                  <span className={`pt-tag level-${item.difficulty}`}>
                    {DIFFICULTY_LABELS[item.difficulty]}
                  </span>
                )}
              </div>

              <p className="pt-question-text">{item.question_text}</p>

              <ul className="pt-review-options">
                {item.options.map((option) => {
                  const isCorrect = option === item.correct_answer;
                  const isYours = option === item.selected_answer;

                  return (
                    <li
                      key={option}
                      className={
                        isCorrect ? "correct" : isYours ? "wrong" : ""
                      }
                    >
                      {isCorrect && <Check size={15} />}
                      {!isCorrect && isYours && <X size={15} />}
                      <span>{option}</span>
                      {isCorrect && <em>Correct answer</em>}
                      {isYours && !isCorrect && <em>Your answer</em>}
                    </li>
                  );
                })}
              </ul>

              {item.explanation && (
                <p className="pt-explanation">{item.explanation}</p>
              )}
            </article>
          ))}
        </section>
      </main>
    </div>
  );
}
