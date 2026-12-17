import { useEffect, useState } from "react";
import { Link } from "react-router-dom";

import api from "../api/axios";
import "./Match.css";

const LEVEL_LABELS = {
  fresher: "Fresher",
  entry: "Entry level",
  mid: "Mid level",
  senior: "Senior",
  not_specified: "Not stated",
};

const CONFIDENCE_LABELS = {
  none: "Not enough information",
  low: "Low confidence",
  medium: "Medium confidence",
  high: "High confidence",
};

export default function MatchBreakdown({ jobId }) {
  const [state, setState] = useState({
    status: "loading",
    data: null,
  });

  useEffect(() => {
    let cancelled = false;

    api
      .get(`/jobs/${jobId}/match/`)
      .then((response) => {
        if (!cancelled) {
          setState({ status: "ready", data: response.data });
        }
      })
      .catch((error) => {
        if (cancelled) return;

        const code = error.response?.data?.code;

        setState({
          status: code === "no_resume" ? "no_resume" : "error",
          data: null,
        });
      });

    return () => {
      cancelled = true;
    };
  }, [jobId]);

  const { status, data } = state;

  if (status === "loading") {
    return (
      <section className="match-breakdown">
        <h3>Your match</h3>
        <p className="match-breakdown-muted">Calculating your match...</p>
      </section>
    );
  }

  if (status === "no_resume") {
    return (
      <section className="match-breakdown">
        <h3>Your match</h3>
        <p className="match-breakdown-muted">
          <Link to="/resumes">Upload your resume</Link> to see how well you
          match this job.
        </p>
      </section>
    );
  }

  if (status === "error") {
    return (
      <section className="match-breakdown">
        <h3>Your match</h3>
        <p className="match-breakdown-muted">
          Unable to calculate your match right now.
        </p>
      </section>
    );
  }

  const fit = data.experience.fit;

  return (
    <section className="match-breakdown">
      <h3>Your match</h3>

      <div className="match-score-row">
        <span className="match-score-number">
          {data.score == null ? "n/a" : `${Math.round(data.score)}%`}
        </span>
        <span className="match-breakdown-muted">
          {CONFIDENCE_LABELS[data.confidence]}
        </span>
      </div>

      {data.score == null ? (
        <p className="match-breakdown-muted">
          This job's text does not mention skills we can compare yet.
        </p>
      ) : (
        <p className="match-breakdown-muted">
          Skills: {Math.round(data.skills_score)}% · Experience fit:{" "}
          {fit == null
            ? "job level not stated"
            : `${Math.round(fit * 100)}% (${LEVEL_LABELS[data.experience.job_level]} job, you: ${LEVEL_LABELS[data.experience.your_level]})`}
        </p>
      )}

      {data.based_on_preview && (
        <p className="match-breakdown-muted">
          Based on a short preview of the job, so some skills may not be
          visible yet.
        </p>
      )}

      {data.matched_skills.length > 0 && (
        <>
          <h4>Skills you have</h4>
          <div className="match-chips">
            {data.matched_skills.map((item) => (
              <span
                key={item.skill}
                className="match-chip match-chip--good"
                title={
                  item.covered_by ? `Covered by ${item.covered_by}` : undefined
                }
              >
                {item.skill}
              </span>
            ))}
          </div>
        </>
      )}

      {data.similar_skills.length > 0 && (
        <>
          <h4>Close to what you know</h4>
          <div className="match-chips">
            {data.similar_skills.map((item) => (
              <span
                key={item.skill}
                className="match-chip match-chip--similar"
                title="Half credit: a similar skill is on your resume"
              >
                {item.skill} ≈ {item.similar_to}
              </span>
            ))}
          </div>
        </>
      )}

      {data.missing_skills.length > 0 && (
        <>
          <h4>Skills to add or learn</h4>
          <div className="match-chips">
            {data.missing_skills.map((item) => (
              <span
                key={item.skill}
                className="match-chip match-chip--missing"
              >
                {item.skill} · {item.priority}
              </span>
            ))}
          </div>
        </>
      )}

      {data.recommendations.length > 0 && (
        <>
          <h4>What to learn first</h4>
          <ol className="match-learn-list">
            {data.recommendations.slice(0, 4).map((item) => (
              <li key={item.skill}>
                <strong>{item.skill}</strong> ({item.priority}):{" "}
                {item.topics.slice(0, 4).join(", ")}. Project: {item.project}
              </li>
            ))}
          </ol>
        </>
      )}

      <p className="match-fineprint">
        {data.method} {data.disclaimer}
      </p>
    </section>
  );
}
