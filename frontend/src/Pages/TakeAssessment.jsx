import { useEffect, useRef, useState } from "react";
import { Link, Navigate, useNavigate, useParams, useSearchParams } from "react-router-dom";
import { ArrowLeft, ArrowRight, Clock } from "lucide-react";

import api from "../api/axios";
import "./Practice.css";

const draftKey = (attemptId) => `crestline_attempt_${attemptId}`;

const DIFFICULTY_LABELS = { easy: "Easy", medium: "Medium", hard: "Hard" };

function loadDraft(attemptId) {
  try {
    const saved = JSON.parse(sessionStorage.getItem(draftKey(attemptId)));
    return saved && typeof saved === "object" ? saved : {};
  } catch {
    return {};
  }
}

function formatClock(totalSeconds) {
  const minutes = Math.floor(totalSeconds / 60);
  const seconds = totalSeconds % 60;

  return `${String(minutes).padStart(2, "0")}:${String(seconds).padStart(2, "0")}`;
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

export default function TakeAssessment() {
  const { assessmentId } = useParams();
  const [searchParams] = useSearchParams();
  const navigate = useNavigate();

  const requestedLevel = searchParams.get("difficulty") || "";
  const level = ["easy", "medium", "hard"].includes(requestedLevel)
    ? requestedLevel
    : "";

  const [attempt, setAttempt] = useState(null);
  const [answers, setAnswers] = useState({});
  const [index, setIndex] = useState(0);
  const [secondsLeft, setSecondsLeft] = useState(null);
  const [startError, setStartError] = useState("");
  const [submitError, setSubmitError] = useState("");
  const [confirming, setConfirming] = useState(false);
  const [submitting, setSubmitting] = useState(false);

  const endsAt = useRef(null);
  const submittedRef = useRef(false);

  // Start (or resume) the attempt at the chosen level.
  useEffect(() => {
    if (!level) return undefined;

    let cancelled = false;

    api
      .post(`/assessments/${assessmentId}/start/`, { difficulty: level })
      .then((response) => {
        if (cancelled) return;

        const data = response.data;

        // Count down from the server's clock, not the computer's.
        endsAt.current = Date.now() + data.remaining_seconds * 1000;

        setAnswers(loadDraft(data.attempt_id));
        setSecondsLeft(data.remaining_seconds);
        setAttempt(data);
      })
      .catch((err) => {
        if (!cancelled) {
          setStartError(getApiError(err, "Unable to start this test."));
        }
      });

    return () => {
      cancelled = true;
    };
  }, [assessmentId, level]);

  const attemptId = attempt?.attempt_id;
  const questions = attempt?.questions || [];

  const submit = async () => {
    if (submittedRef.current || !attempt) return;

    submittedRef.current = true;
    setSubmitting(true);
    setSubmitError("");

    const payload = Object.entries(answers).map(([questionId, selected]) => ({
      question_id: Number(questionId),
      selected_answer: selected,
    }));

    try {
      await api.post(`/assessments/attempts/${attemptId}/submit/`, {
        answers: payload,
      });

      sessionStorage.removeItem(draftKey(attemptId));
      navigate(`/assessments/results/${attemptId}`, { replace: true });
    } catch (err) {
      submittedRef.current = false;
      setSubmitting(false);
      setSubmitError(getApiError(err, "Unable to submit your answers."));
    }
  };

  // Keep the latest submit() for the timer without restarting it.
  const submitRef = useRef(submit);

  useEffect(() => {
    submitRef.current = submit;
  });

  // Countdown. At 00:00 the answers are submitted automatically.
  useEffect(() => {
    if (!attemptId) return undefined;

    const timer = setInterval(() => {
      const left = Math.max(
        0,
        Math.ceil((endsAt.current - Date.now()) / 1000)
      );

      setSecondsLeft(left);

      if (left === 0) {
        clearInterval(timer);
        submitRef.current();
      }
    }, 1000);

    return () => clearInterval(timer);
  }, [attemptId]);

  // Warn before leaving the page mid-test.
  useEffect(() => {
    if (!attemptId) return undefined;

    const warn = (event) => {
      if (!submittedRef.current) {
        event.preventDefault();
        event.returnValue = "";
      }
    };

    window.addEventListener("beforeunload", warn);

    return () => window.removeEventListener("beforeunload", warn);
  }, [attemptId]);

  const choose = (questionId, option) => {
    const next = { ...answers, [questionId]: option };

    setAnswers(next);
    sessionStorage.setItem(draftKey(attemptId), JSON.stringify(next));
  };

  const clearAnswer = (questionId) => {
    const next = { ...answers };

    delete next[questionId];
    setAnswers(next);
    sessionStorage.setItem(draftKey(attemptId), JSON.stringify(next));
  };

  if (!level) {
    return <Navigate to="/assessments" replace />;
  }

  if (startError) {
    return (
      <div className="pt-page">
        <main className="pt-content">
          <div className="pt-message pt-message-error">{startError}</div>
          <Link to="/assessments" className="pt-back">
            <ArrowLeft size={17} /> Back to practice tests
          </Link>
        </main>
      </div>
    );
  }

  if (!attempt) {
    return (
      <div className="pt-page">
        <main className="pt-content">
          <p className="pt-muted">Preparing your test...</p>
        </main>
      </div>
    );
  }

  const question = questions[index];

  if (!question) {
    return (
      <div className="pt-page">
        <main className="pt-content">
          <div className="pt-message pt-message-error">
            This test has no questions yet.
          </div>
          <Link to="/assessments" className="pt-back">
            <ArrowLeft size={17} /> Back to practice tests
          </Link>
        </main>
      </div>
    );
  }

  const answeredCount = questions.filter((item) => answers[item.id]).length;
  const unanswered = questions.length - answeredCount;
  const lowTime = secondsLeft !== null && secondsLeft <= 60;

  return (
    <div className="pt-page">
      <header className="pt-test-bar">
        <div>
          <strong>{attempt.assessment_title}</strong>
          <span>
            {DIFFICULTY_LABELS[attempt.difficulty] || DIFFICULTY_LABELS[level]} level
            {" · "}
            {answeredCount} of {questions.length} answered
            {attempt.resumed ? " · resumed" : ""}
          </span>
        </div>

        <div className={`pt-timer ${lowTime ? "low" : ""}`} aria-live="off">
          <Clock size={17} />
          {formatClock(secondsLeft ?? 0)}
        </div>
      </header>

      <main className="pt-content pt-take">
        <section className="pt-card">
          <div className="pt-question-head">
            <span>
              Question {index + 1} of {questions.length}
            </span>
            {question.topic && <span className="pt-tag">{question.topic}</span>}
            {question.difficulty && (
              <span className={`pt-tag level-${question.difficulty}`}>
                {DIFFICULTY_LABELS[question.difficulty]}
              </span>
            )}
          </div>

          <p className="pt-question-text">{question.question_text}</p>

          <div className="pt-options" role="radiogroup" aria-label="Answer options">
            {question.options.map((option) => (
              <label
                key={option}
                className={`pt-option ${answers[question.id] === option ? "selected" : ""}`}
              >
                <input
                  type="radio"
                  name={`question-${question.id}`}
                  checked={answers[question.id] === option}
                  onChange={() => choose(question.id, option)}
                  disabled={submitting}
                />
                <span>{option}</span>
              </label>
            ))}
          </div>

          <div className="pt-nav">
            <button
              type="button"
              className="pt-button secondary"
              onClick={() => setIndex(index - 1)}
              disabled={index === 0}
            >
              <ArrowLeft size={16} /> Previous
            </button>

            {answers[question.id] && (
              <button
                type="button"
                className="pt-link-button"
                onClick={() => clearAnswer(question.id)}
              >
                Clear answer
              </button>
            )}

            <button
              type="button"
              className="pt-button secondary"
              onClick={() => setIndex(index + 1)}
              disabled={index === questions.length - 1}
            >
              Next <ArrowRight size={16} />
            </button>
          </div>
        </section>

        <aside className="pt-card pt-sidebar">
          <h3>Questions</h3>

          <div className="pt-navigator">
            {questions.map((item, position) => (
              <button
                key={item.id}
                type="button"
                aria-label={`Question ${position + 1}${answers[item.id] ? ", answered" : ", not answered"}`}
                className={`${answers[item.id] ? "answered" : ""} ${position === index ? "current" : ""}`}
                onClick={() => setIndex(position)}
              >
                {position + 1}
              </button>
            ))}
          </div>

          {submitError && (
            <div className="pt-message pt-message-error">
              {submitError}{" "}
              <Link to="/assessments">Back to tests</Link>
            </div>
          )}

          {confirming ? (
            <div className="pt-confirm">
              <p>
                {unanswered > 0
                  ? `You have ${unanswered} unanswered question${unanswered === 1 ? "" : "s"}. They will count as wrong.`
                  : "You have answered every question."}{" "}
                Submit your test?
              </p>
              <div>
                <button
                  type="button"
                  className="pt-button"
                  disabled={submitting}
                  onClick={submit}
                >
                  {submitting ? "Submitting..." : "Yes, submit"}
                </button>
                <button
                  type="button"
                  className="pt-button secondary"
                  disabled={submitting}
                  onClick={() => setConfirming(false)}
                >
                  Keep going
                </button>
              </div>
            </div>
          ) : (
            <button
              type="button"
              className="pt-button wide"
              disabled={submitting}
              onClick={() => setConfirming(true)}
            >
              Submit test
            </button>
          )}
        </aside>
      </main>
    </div>
  );
}
