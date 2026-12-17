import { useEffect, useRef, useState } from "react";
import { Link, useParams } from "react-router-dom";
import {
  ArrowLeft,
  ArrowRight,
  Award,
  Check,
  LoaderCircle,
  Mic,
  Play,
  Sparkles,
  Square,
} from "lucide-react";

import api from "../api/axios";
import "./Practice.css";
import "./Interview.css";

const CATEGORY_LABELS = {
  technical: "Technical",
  hr: "HR",
  behavioral: "Behavioral",
};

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
  if (value == null) return "-";

  const number = Number(value);
  return Number.isFinite(number) ? number.toFixed(1) : "-";
}

function normalizeSession(data) {
  return {
    ...data,
    responses: [...(data.responses || [])].sort((a, b) => a.id - b.id),
  };
}

function firstUnansweredIndex(responses) {
  const index = responses.findIndex((response) => !response.user_answer);
  return index === -1 ? 0 : index;
}

const MAX_VOICE_AUDIO_BYTES = 10 * 1024 * 1024;

function difficultyClass(value) {
  return String(value || "").toLowerCase();
}

function getSpeechRecognition() {
  if (typeof window === "undefined") return null;

  return window.SpeechRecognition || window.webkitSpeechRecognition || null;
}

function canRecordAudio() {
  return (
    typeof navigator !== "undefined" &&
    Boolean(navigator.mediaDevices?.getUserMedia) &&
    typeof window !== "undefined" &&
    typeof window.MediaRecorder !== "undefined"
  );
}

function speechErrorMessage(code) {
  switch (code) {
    case "not-allowed":
    case "service-not-allowed":
      return "Microphone access was blocked. Allow microphone access in your browser and try again.";
    case "audio-capture":
      return "No microphone was found. Check your microphone and try again.";
    case "no-speech":
      return "No speech was detected. Press the voice button and try again.";
    case "network":
      return "Voice typing needs a network connection. Check your connection or type your answer.";
    case "language-not-supported":
      return "Voice typing is not available for this language. Please type your answer.";
    default:
      return "Voice input stopped unexpectedly. Please try again or type your answer.";
  }
}

function appendDictation(existing, spoken) {
  const addition = spoken.trim();
  if (!addition) return existing;

  const current = existing.trim();
  return current ? `${current} ${addition}` : addition;
}

function recordingExtension(mimeType) {
  if (mimeType.includes("mp4")) return "m4a";
  if (mimeType.includes("ogg")) return "ogg";
  if (mimeType.includes("wav")) return "wav";
  return "webm";
}

export default function InterviewSession() {
  const { sessionId } = useParams();

  const [session, setSession] = useState(null);
  const [activeIndex, setActiveIndex] = useState(0);
  const [drafts, setDrafts] = useState({});
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState("");
  const [actionError, setActionError] = useState("");
  const [busy, setBusy] = useState("");

  const [voiceState, setVoiceState] = useState("idle");
  const [voiceError, setVoiceError] = useState("");
  const [interimText, setInterimText] = useState("");
  const recognitionRef = useRef(null);
  const recorderRef = useRef(null);
  const streamRef = useRef(null);
  const audioChunksRef = useRef([]);
  const voiceTokenRef = useRef(0);

  useEffect(() => {
    return () => {
      voiceTokenRef.current += 1;

      if (recognitionRef.current) {
        recognitionRef.current.onresult = null;
        recognitionRef.current.onerror = null;
        recognitionRef.current.onend = null;
        try {
          recognitionRef.current.stop();
        } catch {
          // It was already stopped.
        }
        recognitionRef.current = null;
      }

      if (recorderRef.current) {
        recorderRef.current.onstop = null;
        try {
          if (recorderRef.current.state !== "inactive") {
            recorderRef.current.stop();
          }
        } catch {
          // It was already stopped.
        }
        recorderRef.current = null;
      }

      audioChunksRef.current = [];

      if (streamRef.current) {
        streamRef.current.getTracks().forEach((track) => track.stop());
        streamRef.current = null;
      }
    };
  }, []);

  useEffect(() => {
    let cancelled = false;

    api
      .get(`/interviews/sessions/${sessionId}/`)
      .then((response) => {
        if (cancelled) return;

        const data = normalizeSession(response.data);
        setSession(data);
        setActiveIndex(firstUnansweredIndex(data.responses));
      })
      .catch((err) => {
        if (!cancelled) {
          setLoadError(
            getApiError(err, "We could not load this mock interview.")
          );
        }
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });

    return () => {
      cancelled = true;
    };
  }, [sessionId]);

  const status = session?.status;

  // Warn before leaving an active interview.
  useEffect(() => {
    if (status !== "in_progress") return undefined;

    const warn = (event) => {
      event.preventDefault();
      event.returnValue = "";
    };

    window.addEventListener("beforeunload", warn);
    return () => window.removeEventListener("beforeunload", warn);
  }, [status]);

  const refreshSession = async () => {
    const { data } = await api.get(`/interviews/sessions/${sessionId}/`);
    const normalized = normalizeSession(data);
    setSession(normalized);
    return normalized;
  };

  const handleStart = async () => {
    setBusy("starting");
    setActionError("");

    try {
      await api.post(`/interviews/sessions/${sessionId}/start/`);
      const data = await refreshSession();
      setActiveIndex(firstUnansweredIndex(data.responses));
    } catch (err) {
      setActionError(
        getApiError(err, "Unable to start this interview. Please try again.")
      );
    } finally {
      setBusy("");
    }
  };

  const handleSaveAnswer = async () => {
    const current = session?.responses?.[activeIndex];
    if (!current || busy || voiceState !== "idle") return;

    const answer = (drafts[current.id] || "").trim();

    if (!answer) {
      setActionError("Write an answer before saving.");
      return;
    }

    setBusy("saving");
    setActionError("");
    setVoiceError("");

    try {
      const response = await api.post(
        `/interviews/sessions/${sessionId}/responses/${current.id}/submit/`,
        { answer }
      );

      const saved = response.data.response;
      const updatedResponses = session.responses.map((item) =>
        item.id === saved.id ? { ...item, ...saved } : item
      );
      const nextIndex = updatedResponses.findIndex(
        (item) => !item.user_answer
      );

      setSession({ ...session, responses: updatedResponses });
      setDrafts((previous) => {
        const next = { ...previous };
        delete next[current.id];
        return next;
      });

      if (nextIndex !== -1) setActiveIndex(nextIndex);
    } catch (err) {
      setActionError(
        getApiError(err, "Unable to save your answer. Please try again.")
      );
    } finally {
      setBusy("");
    }
  };

  const handleFinish = async () => {
    if (!session || busy) return;

    setBusy("evaluating");
    setActionError("");

    try {
      await api.post(`/interviews/sessions/${sessionId}/complete/`);
      await api.post(`/interviews/sessions/${sessionId}/evaluate/`);
      await refreshSession();
    } catch (err) {
      try {
        await refreshSession();
      } catch {
        // Keep the current screen if the refresh also fails.
      }

      setActionError(
        getApiError(
          err,
          "Unable to finish and evaluate this interview. Your answers are saved, so you can try again."
        )
      );
    } finally {
      setBusy("");
    }
  };

  const handleEvaluate = async () => {
    if (busy) return;

    setBusy("evaluating");
    setActionError("");

    try {
      await api.post(`/interviews/sessions/${sessionId}/evaluate/`);
      await refreshSession();
    } catch (err) {
      try {
        await refreshSession();
      } catch {
        // Keep the current screen if the refresh also fails.
      }

      setActionError(
        getApiError(err, "Unable to evaluate this interview. Please try again.")
      );
    } finally {
      setBusy("");
    }
  };

  if (loadError) {
    return (
      <div className="pt-page">
        <main className="pt-content">
          <div className="pt-message pt-message-error">{loadError}</div>
          <Link to="/interviews" className="pt-back">
            <ArrowLeft size={17} /> Back to mock interviews
          </Link>
        </main>
      </div>
    );
  }

  if (loading || !session) {
    return (
      <div className="pt-page">
        <main className="pt-content">
          <p className="pt-muted">Loading your interview...</p>
        </main>
      </div>
    );
  }

  // ---------------- Pending: start screen ----------------
  if (session.status === "pending") {
    return (
      <div className="pt-page">
        <header className="pt-header">
          <Link to="/dashboard" className="pt-brand">
            crestline<span>.</span>
          </Link>

          <Link to="/interviews" className="pt-back">
            <ArrowLeft size={17} />
            Mock interviews
          </Link>
        </header>

        <main className="pt-content">
          <p className="pt-eyebrow">MOCK INTERVIEW</p>
          <h1>{session.job_role}</h1>

          <section className="pt-card iv-pending-card">
            <div className="iv-start-head">
              <div className="iv-start-icon">
                <Sparkles size={24} />
              </div>
              <div>
                <h2>Ready when you are</h2>
                <p className="pt-muted">
                  This interview has up to 10 questions covering technical, HR
                  and behavioral topics. Answer in your own words and explain
                  with examples where you can.
                </p>
              </div>
            </div>

            <ul className="iv-list iv-plain">
              <li>Each answer is saved as soon as you submit it.</li>
              <li>
                You can type your answer or use voice input where your browser
                supports it.
              </li>
              <li>You can leave and resume the interview later.</li>
              <li>
                After the last answer you will get a score out of 10 with
                feedback and a suggested answer for every question.
              </li>
            </ul>

            {actionError && (
              <div className="pt-message pt-message-error">{actionError}</div>
            )}

            <div className="pt-actions">
              <button
                type="button"
                className="pt-button"
                onClick={handleStart}
                disabled={busy === "starting"}
              >
                <Play size={16} />
                {busy === "starting" ? "Preparing questions..." : "Start interview"}
              </button>
              <Link to="/interviews" className="pt-button secondary">
                Back to mock interviews
              </Link>
            </div>
          </section>
        </main>
      </div>
    );
  }

  // ---------------- Completed: report or evaluation retry ----------------
  if (session.status === "completed") {
    const responses = session.responses;

    if (session.evaluation_status !== "completed") {
      return (
        <div className="pt-page">
          <header className="pt-header">
            <Link to="/dashboard" className="pt-brand">
              crestline<span>.</span>
            </Link>

            <Link to="/interviews" className="pt-back">
              <ArrowLeft size={17} />
              Mock interviews
            </Link>
          </header>

          <main className="pt-content">
            <p className="pt-eyebrow">INTERVIEW COMPLETE</p>
            <h1>{session.job_role}</h1>

            <section className="pt-card">
              <h2>
                {session.evaluation_status === "failed"
                  ? "Evaluation did not finish"
                  : "Ready for your report"}
              </h2>
              <p className="pt-muted">
                Your answers are saved. Evaluate them to see your score,
                strengths, areas to improve and model answers.
              </p>

              {actionError && (
                <div className="pt-message pt-message-error">{actionError}</div>
              )}

              <div className="pt-actions">
                <button
                  type="button"
                  className="pt-button"
                  onClick={handleEvaluate}
                  disabled={busy === "evaluating"}
                >
                  {busy === "evaluating"
                    ? "Evaluating your answers..."
                    : session.evaluation_status === "failed"
                      ? "Try evaluation again"
                      : "Evaluate my answers"}
                </button>
                <Link to="/interviews" className="pt-button secondary">
                  Back to mock interviews
                </Link>
              </div>
            </section>
          </main>
        </div>
      );
    }

    const overallScore = formatScore(session.overall_score);
    const strengths = session.overall_strengths || [];
    const improvements = session.overall_improvements || [];

    return (
      <div className="pt-page">
        <header className="pt-header">
          <Link to="/dashboard" className="pt-brand">
            crestline<span>.</span>
          </Link>

          <Link to="/interviews" className="pt-back">
            <ArrowLeft size={17} />
            Mock interviews
          </Link>
        </header>

        <main className="pt-content">
          <p className="pt-eyebrow">INTERVIEW REPORT</p>
          <h1>{session.job_role}</h1>

          <section className="pt-card pt-summary">
            <div className="pt-score">
              <strong>{overallScore}</strong>
              <span>/ 10 overall</span>
            </div>

            {session.overall_feedback && (
              <p className="iv-overall-feedback">{session.overall_feedback}</p>
            )}

            <div className="pt-stats">
              <div>
                <span>Questions</span>
                <strong>{responses.length}</strong>
              </div>
              <div>
                <span>Completed</span>
                <strong>{formatDate(session.completed_at)}</strong>
              </div>
              <div>
                <span>Status</span>
                <strong>Evaluated</strong>
              </div>
            </div>

            <div className="pt-actions">
              <Link to="/interviews" className="pt-button">
                <Award size={16} />
                Practise another interview
              </Link>
              <Link to="/dashboard" className="pt-button secondary">
                Back to dashboard
              </Link>
            </div>
          </section>

          {(strengths.length > 0 || improvements.length > 0) && (
            <div className="iv-report-grid">
              <section className="pt-card">
                <h2>Strengths</h2>
                {strengths.length === 0 ? (
                  <p className="pt-muted">No strengths recorded yet.</p>
                ) : (
                  <ul className="iv-list iv-good">
                    {strengths.map((item) => (
                      <li key={item}>
                        <Check size={15} />
                        {item}
                      </li>
                    ))}
                  </ul>
                )}
              </section>

              <section className="pt-card">
                <h2>Areas to improve</h2>
                {improvements.length === 0 ? (
                  <p className="pt-muted">No improvement areas recorded.</p>
                ) : (
                  <ul className="iv-list iv-improve">
                    {improvements.map((item) => (
                      <li key={item}>
                        <Sparkles size={15} />
                        {item}
                      </li>
                    ))}
                  </ul>
                )}
              </section>
            </div>
          )}

          <section className="pt-card">
            <h2>Question review</h2>

            {responses.map((response, index) => (
              <article className="pt-review" key={response.id}>
                <div className="pt-question-head">
                  <span>Question {index + 1}</span>
                  <div className="pt-tags">
                    {response.category && (
                      <span className="pt-tag">
                        {CATEGORY_LABELS[response.category] || response.category}
                      </span>
                    )}
                    {response.difficulty && (
                      <span
                        className={`pt-tag level-${difficultyClass(
                          response.difficulty
                        )}`}
                      >
                        {response.difficulty}
                      </span>
                    )}
                  </div>
                </div>

                <p className="pt-question-text">{response.question_text}</p>

                <div className="iv-answer-box">
                  <span>Your answer</span>
                  <p>{response.user_answer}</p>
                </div>

                <div className="iv-score-row">
                  <strong>Score: {formatScore(response.score)} / 10</strong>
                  {response.skill && <span>{response.skill}</span>}
                </div>

                {response.feedback && (
                  <p className="iv-feedback">{response.feedback}</p>
                )}

                {(response.strengths?.length > 0 ||
                  response.improvements?.length > 0) && (
                  <div className="iv-report-grid iv-response-lists">
                    {response.strengths?.length > 0 && (
                      <div>
                        <h3>Strengths</h3>
                        <ul className="iv-list iv-good">
                          {response.strengths.map((item) => (
                            <li key={item}>
                              <Check size={14} />
                              {item}
                            </li>
                          ))}
                        </ul>
                      </div>
                    )}
                    {response.improvements?.length > 0 && (
                      <div>
                        <h3>Improvements</h3>
                        <ul className="iv-list iv-improve">
                          {response.improvements.map((item) => (
                            <li key={item}>
                              <Sparkles size={14} />
                              {item}
                            </li>
                          ))}
                        </ul>
                      </div>
                    )}
                  </div>
                )}

                {response.suggested_answer && (
                  <div className="iv-suggested">
                    <span>Suggested answer</span>
                    <p>{response.suggested_answer}</p>
                  </div>
                )}
              </article>
            ))}
          </section>
        </main>
      </div>
    );
  }

  // ---------------- In progress ----------------
  const responses = session.responses;
  const answeredCount = responses.filter((item) => item.user_answer).length;
  const allAnswered = responses.length > 0 && answeredCount === responses.length;
  const current = responses[activeIndex] || responses[0];
  const currentDraft = current ? drafts[current.id] || "" : "";
  const evaluating = busy === "evaluating";

  if (!current) {
    return (
      <div className="pt-page">
        <main className="pt-content">
          <div className="pt-message pt-message-error">
            This interview has no questions.
          </div>
          <Link to="/interviews" className="pt-back">
            <ArrowLeft size={17} /> Back to mock interviews
          </Link>
        </main>
      </div>
    );
  }

  const voiceBusy = voiceState !== "idle";
  const speechSupported = Boolean(getSpeechRecognition());
  const recordingSupported = canRecordAudio();
  const voiceSupported = speechSupported || recordingSupported;

  const goToQuestion = (index) => {
    if (voiceBusy) return;
    setVoiceError("");
    setInterimText("");
    setActiveIndex(index);
  };

  const startSpeechRecognition = () => {
    const SpeechRecognition = getSpeechRecognition();
    if (!SpeechRecognition || !current) return;

    const targetId = current.id;
    let recognition;

    try {
      recognition = new SpeechRecognition();
    } catch {
      setVoiceError(
        "Voice typing is not supported in this browser. Please type your answer."
      );
      return;
    }

    recognition.lang = "en-IN";
    recognition.continuous = true;
    recognition.interimResults = true;
    recognition.maxAlternatives = 1;

    const token = voiceTokenRef.current + 1;
    voiceTokenRef.current = token;

    recognition.onresult = (event) => {
      if (token !== voiceTokenRef.current) return;

      let finalText = "";
      let interim = "";

      for (
        let index = event.resultIndex;
        index < event.results.length;
        index += 1
      ) {
        const piece = event.results[index][0]?.transcript || "";

        if (event.results[index].isFinal) {
          finalText += piece;
        } else {
          interim += piece;
        }
      }

      if (finalText.trim()) {
        setDrafts((previous) => ({
          ...previous,
          [targetId]: appendDictation(
            previous[targetId] || "",
            finalText
          ),
        }));
      }

      setInterimText(interim.trim());
    };

    recognition.onerror = (event) => {
      if (token !== voiceTokenRef.current) return;
      if (event.error === "aborted") return;

      setVoiceError(speechErrorMessage(event.error));
    };

    recognition.onend = () => {
      if (token !== voiceTokenRef.current) return;

      recognitionRef.current = null;
      setInterimText("");
      setVoiceState("idle");
    };

    recognitionRef.current = recognition;
    setVoiceState("listening");

    try {
      recognition.start();
    } catch {
      recognitionRef.current = null;
      setVoiceState("idle");
      setVoiceError(
        "Voice typing could not start. Please try again or type your answer."
      );
    }
  };

  const startRecording = async () => {
    if (!current) return;

    if (!canRecordAudio()) {
      setVoiceError(
        "Voice input is not supported in this browser. Please type your answer."
      );
      return;
    }

    const targetId = current.id;
    let stream;

    try {
      stream = await navigator.mediaDevices.getUserMedia({ audio: true });
    } catch (err) {
      if (
        err?.name === "NotAllowedError" ||
        err?.name === "SecurityError"
      ) {
        setVoiceError(
          "Microphone access was blocked. Allow microphone access in your browser and try again."
        );
      } else if (err?.name === "NotFoundError") {
        setVoiceError(
          "No microphone was found. Check your microphone and try again."
        );
      } else {
        setVoiceError(
          "Unable to access your microphone. Check your browser settings or type your answer."
        );
      }
      return;
    }

    let recorder;

    try {
      recorder = new window.MediaRecorder(stream);
    } catch {
      stream.getTracks().forEach((track) => track.stop());
      setVoiceError(
        "Audio recording is not supported in this browser. Please type your answer."
      );
      return;
    }

    const token = voiceTokenRef.current + 1;
    voiceTokenRef.current = token;
    audioChunksRef.current = [];
    streamRef.current = stream;
    recorderRef.current = recorder;

    recorder.ondataavailable = (event) => {
      if (event.data && event.data.size > 0) {
        audioChunksRef.current.push(event.data);
      }
    };

    recorder.onerror = () => {
      if (token !== voiceTokenRef.current) return;

      voiceTokenRef.current += 1;
      audioChunksRef.current = [];
      recorderRef.current = null;

      if (streamRef.current) {
        streamRef.current.getTracks().forEach((track) => track.stop());
        streamRef.current = null;
      }

      setVoiceError(
        "Audio recording failed. Please try again or type your answer."
      );
      setVoiceState("idle");
    };

    recorder.onstop = async () => {
      const chunks = audioChunksRef.current;
      audioChunksRef.current = [];
      recorderRef.current = null;

      if (streamRef.current) {
        streamRef.current.getTracks().forEach((track) => track.stop());
        streamRef.current = null;
      }

      if (token !== voiceTokenRef.current) return;

      const mimeType = (
        recorder.mimeType ||
        chunks[0]?.type ||
        "audio/webm"
      ).split(";")[0];
      const blob = new Blob(chunks, { type: mimeType });

      if (!blob.size) {
        setVoiceState("idle");
        setVoiceError("No audio was recorded. Please try again.");
        return;
      }

      if (blob.size > MAX_VOICE_AUDIO_BYTES) {
        setVoiceState("idle");
        setVoiceError(
          "That recording is too long. Keep voice answers under 10 MB or type your answer."
        );
        return;
      }

      const formData = new FormData();
      formData.append(
        "audio",
        blob,
        `answer.${recordingExtension(mimeType)}`
      );

      setVoiceState("transcribing");

      try {
        const response = await api.post(
          `/interviews/sessions/${sessionId}/responses/${targetId}/transcribe/`,
          formData,
          { headers: { "Content-Type": "multipart/form-data" } }
        );

        if (token !== voiceTokenRef.current) return;

        const transcript = (response.data?.transcript || "").trim();

        if (transcript) {
          setDrafts((previous) => ({
            ...previous,
            [targetId]: appendDictation(
              previous[targetId] || "",
              transcript
            ),
          }));
          setVoiceError("");
        } else {
          setVoiceError(
            "No speech was detected in the recording. Please try again or type your answer."
          );
        }
      } catch (err) {
        if (token !== voiceTokenRef.current) return;

        setVoiceError(
          getApiError(
            err,
            "Unable to transcribe your recording. Please try again or type your answer."
          )
        );
      } finally {
        if (token === voiceTokenRef.current) {
          setVoiceState("idle");
        }
      }
    };

    try {
      recorder.start();
      setVoiceState("recording");
    } catch {
      streamRef.current = null;
      recorderRef.current = null;
      stream.getTracks().forEach((track) => track.stop());
      setVoiceError(
        "Audio recording could not start. Please try again or type your answer."
      );
    }
  };

  const stopListening = () => {
    if (!recognitionRef.current) return;

    try {
      recognitionRef.current.stop();
    } catch {
      recognitionRef.current = null;
      setInterimText("");
      setVoiceState("idle");
    }
  };

  const stopRecording = () => {
    const recorder = recorderRef.current;

    if (!recorder || recorder.state === "inactive") {
      setVoiceState("idle");
      return;
    }

    try {
      recorder.stop();
    } catch {
      recorderRef.current = null;
      setVoiceError(
        "Audio recording could not be stopped. Please try again or type your answer."
      );
      setVoiceState("idle");
    }
  };

  const handleVoiceToggle = () => {
    if (busy === "saving" || evaluating) return;

    if (voiceState === "listening") {
      stopListening();
      return;
    }

    if (voiceState === "recording") {
      stopRecording();
      return;
    }

    if (voiceState !== "idle") return;

    setVoiceError("");
    setInterimText("");

    if (speechSupported) {
      startSpeechRecognition();
    } else {
      startRecording();
    }
  };

  return (
    <div className="pt-page">
      <header className="pt-test-bar">
        <div>
          <strong>{session.job_role}</strong>
          <span>
            {answeredCount} of {responses.length} answered · Mock interview
          </span>
        </div>

        <Link to="/interviews" className="pt-back">
          <ArrowLeft size={17} />
          Exit
        </Link>
      </header>

      <main className="pt-content pt-take">
        <section className="pt-card">
          <div className="pt-question-head">
            <span>
              Question {activeIndex + 1} of {responses.length}
            </span>
            <div className="pt-tags">
              {current.category && (
                <span className="pt-tag">
                  {CATEGORY_LABELS[current.category] || current.category}
                </span>
              )}
              {current.difficulty && (
                <span
                  className={`pt-tag level-${difficultyClass(
                    current.difficulty
                  )}`}
                >
                  {current.difficulty}
                </span>
              )}
              {current.skill && <span className="pt-tag">{current.skill}</span>}
            </div>
          </div>

          <p className="pt-question-text">{current.question_text}</p>

          {current.user_answer ? (
            <>
              <div className="iv-answer-box">
                <span>Your saved answer</span>
                <p>{current.user_answer}</p>
              </div>

              <div className="pt-nav">
                <button
                  type="button"
                  className="pt-button secondary"
                  onClick={() => goToQuestion(activeIndex - 1)}
                  disabled={activeIndex === 0 || voiceBusy}
                >
                  <ArrowLeft size={16} /> Previous
                </button>

                <span className="pt-muted">Answer saved</span>

                <button
                  type="button"
                  className="pt-button secondary"
                  onClick={() => goToQuestion(activeIndex + 1)}
                  disabled={
                    activeIndex === responses.length - 1 || voiceBusy
                  }
                >
                  Next <ArrowRight size={16} />
                </button>
              </div>
            </>
          ) : (
            <>
              <label className="iv-label" htmlFor="interview-answer">
                Your answer
              </label>
              <textarea
                id="interview-answer"
                className="iv-textarea"
                rows={9}
                value={currentDraft}
                placeholder="Explain your reasoning clearly and include a practical example."
                onChange={(event) =>
                  setDrafts((previous) => ({
                    ...previous,
                    [current.id]: event.target.value,
                  }))
                }
                disabled={
                  busy === "saving" || voiceState === "transcribing"
                }
              />

              <div className="iv-voice">
                {voiceSupported ? (
                  <>
                    <button
                      type="button"
                      className={`iv-voice-button ${
                        voiceBusy ? "active" : ""
                      }`}
                      onClick={handleVoiceToggle}
                      disabled={
                        busy === "saving" ||
                        voiceState === "transcribing"
                      }
                      aria-pressed={
                        voiceState === "listening" ||
                        voiceState === "recording"
                      }
                    >
                      {voiceState === "transcribing" ? (
                        <LoaderCircle
                          size={17}
                          className="iv-voice-spin"
                        />
                      ) : voiceState === "listening" ||
                        voiceState === "recording" ? (
                        <Square size={15} />
                      ) : (
                        <Mic size={17} />
                      )}
                      {voiceState === "listening"
                        ? "Stop listening"
                        : voiceState === "recording"
                          ? "Stop recording"
                          : voiceState === "transcribing"
                            ? "Transcribing..."
                            : speechSupported
                              ? "Speak answer"
                              : "Record answer"}
                    </button>

                    <p className="iv-voice-hint">
                      {speechSupported
                        ? "Speak your answer and it will be typed here. Review and edit it before saving."
                        : "Your browser does not support live speech typing. Record your answer and it will be transcribed for you to review."}
                    </p>
                  </>
                ) : (
                  <p className="iv-voice-hint">
                    Voice input is not supported in this browser. Please type
                    your answer.
                  </p>
                )}

                {voiceState === "listening" && (
                  <p className="iv-voice-live">
                    <span className="iv-voice-dot" />
                    <span>
                      Listening... speak your answer, then press Stop.
                      {interimText && <em> {interimText}</em>}
                    </span>
                  </p>
                )}

                {voiceState === "recording" && (
                  <p className="iv-voice-live">
                    <span className="iv-voice-dot" />
                    <span>
                      Recording your answer. Press Stop when you finish.
                    </span>
                  </p>
                )}

                {voiceError && (
                  <div className="pt-message pt-message-error" role="alert">
                    {voiceError}
                  </div>
                )}
              </div>

              <div className="iv-answer-meta">
                <span>{currentDraft.trim().length} characters</span>
                <span>Clear structure and examples improve your score.</span>
              </div>

              <div className="pt-nav">
                <button
                  type="button"
                  className="pt-button secondary"
                  onClick={() => goToQuestion(activeIndex - 1)}
                  disabled={activeIndex === 0 || busy === "saving" || voiceBusy}
                >
                  <ArrowLeft size={16} /> Previous
                </button>

                <button
                  type="button"
                  className="pt-button"
                  onClick={handleSaveAnswer}
                  disabled={
                    busy === "saving" ||
                    voiceBusy ||
                    !currentDraft.trim()
                  }
                >
                  {busy === "saving" ? "Saving..." : "Save answer"}
                </button>

                <button
                  type="button"
                  className="pt-button secondary"
                  onClick={() => goToQuestion(activeIndex + 1)}
                  disabled={
                    activeIndex === responses.length - 1 ||
                    busy === "saving" ||
                    voiceBusy
                  }
                >
                  Next <ArrowRight size={16} />
                </button>
              </div>
            </>
          )}
        </section>

        <aside className="pt-card pt-sidebar">
          <h3>Questions</h3>

          <div className="pt-navigator">
            {responses.map((item, position) => (
              <button
                key={item.id}
                type="button"
                aria-label={`Question ${position + 1}${
                  item.user_answer ? ", answered" : ", not answered"
                }`}
                className={`${item.user_answer ? "answered" : ""} ${
                  position === activeIndex ? "current" : ""
                }`}
                onClick={() => goToQuestion(position)}
                disabled={busy === "saving" || evaluating || voiceBusy}
              >
                {position + 1}
              </button>
            ))}
          </div>

          {actionError && (
            <div className="pt-message pt-message-error">{actionError}</div>
          )}

          <button
            type="button"
            className="pt-button wide"
            onClick={handleFinish}
            disabled={!allAnswered || busy === "saving" || evaluating || voiceBusy}
          >
            {evaluating
              ? "Evaluating your answers..."
              : allAnswered
                ? "Finish & get report"
                : "Answer all questions to finish"}
          </button>

          {!allAnswered && (
            <p className="pt-muted iv-sidebar-note">
              {responses.length - answeredCount} question
              {responses.length - answeredCount === 1 ? "" : "s"} remaining.
              Your saved answers are kept if you exit.
            </p>
          )}
        </aside>
      </main>
    </div>
  );
}
