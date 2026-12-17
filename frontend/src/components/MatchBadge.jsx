import "./Match.css";

function levelFor(score) {
  if (score >= 70) return "high";
  if (score >= 40) return "medium";
  return "low";
}

export default function MatchBadge({ match }) {
  if (!match) return null;

  if (match.score == null) {
    return (
      <span
        className="match-badge match-badge--none"
        title="This job's text has no skills we can compare with your resume."
      >
        Match n/a
      </span>
    );
  }

  const estimate = match.confidence === "low" ? "~" : "";

  return (
    <span
      className={`match-badge match-badge--${levelFor(match.score)}`}
      title={`Estimated match (${match.confidence} confidence). Open the job for details.`}
    >
      {estimate}
      {Math.round(match.score)}% match
    </span>
  );
}
