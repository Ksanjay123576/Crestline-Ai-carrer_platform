import { Bookmark, BookmarkCheck } from "lucide-react";
import { Link } from "react-router-dom";

const STATUS_LABELS = {
  applied: "Applied",
  assessment: "Assessment",
  interview: "Interview",
  selected: "Selected",
  rejected: "Rejected",
  withdrawn: "Withdrawn",
};

// `tracked` is {id, status} when the job is in the user's tracker.
export default function SaveJobButton({ tracked, busy, onToggle }) {
  // Once a job moves past "saved", the tracker owns it.
  if (tracked && tracked.status !== "saved") {
    return (
      <Link
        to="/job-tracking"
        className="job-details-button job-saved-button"
        title="Open your job tracker"
      >
        <BookmarkCheck size={15} />
        {STATUS_LABELS[tracked.status] || tracked.status}
      </Link>
    );
  }

  const saved = Boolean(tracked);

  return (
    <button
      type="button"
      className={`job-details-button ${saved ? "job-saved-button" : ""}`}
      disabled={busy}
      onClick={onToggle}
    >
      {saved ? <BookmarkCheck size={15} /> : <Bookmark size={15} />}
      {busy ? "Please wait..." : saved ? "Saved" : "Save Job"}
    </button>
  );
}
