
import { useEffect, useState } from "react";
import {
  FileText,
  Upload,
  Download,
  Trash2,
  Star,
  CheckCircle2,
  AlertCircle,
  LoaderCircle,
  Sparkles,
  Check,
} from "lucide-react";

import api from "../api/axios";
import "./Dashboard.css";
import "./Resume.css";

function formatDate(value) {
  if (!value) return "Date unavailable";

  const date = new Date(value);

  if (Number.isNaN(date.getTime())) return "Date unavailable";

  return date.toLocaleDateString("en-IN", {
    day: "numeric",
    month: "short",
    year: "numeric",
  });
}

const MAX_FILE_SIZE = 5 * 1024 * 1024;

function validateResumeFile(file) {
  if (!/\.(pdf|docx)$/i.test(file.name)) {
    return "Only PDF and DOCX files are allowed.";
  }

  if (file.size > MAX_FILE_SIZE) {
    return "Resume size cannot exceed 5 MB.";
  }

  return "";
}

function getApiError(err, fallback) {
  const data = err.response?.data;

  return (
    data?.file?.[0] ||
    data?.title?.[0] ||
    data?.detail ||
    data?.non_field_errors?.[0] ||
    fallback
  );
}

export default function Resume() {
  const [resumes, setResumes] = useState([]);
  const [title, setTitle] = useState("");
  const [file, setFile] = useState(null);

  const [loading, setLoading] = useState(true);
  const [uploading, setUploading] = useState(false);
  const [actionId, setActionId] = useState(null);

  const [error, setError] = useState("");
  const [message, setMessage] = useState("");

  const [refreshKey, setRefreshKey] = useState(0);
  const [analyzingId, setAnalyzingId] = useState(null);

  const refreshResumes = () => setRefreshKey((key) => key + 1);

  useEffect(() => {
    let cancelled = false;

    const loadResumes = async () => {
      try {
        const response = await api.get("/resumes/");

        if (cancelled) return;

        const data = response.data;
        setResumes(Array.isArray(data) ? data : data.results || []);
      } catch (err) {
        if (cancelled) return;

        setError(
          err.response?.data?.detail ||
            "Unable to load your resumes. Please try again."
        );
      } finally {
        if (!cancelled) {
          setLoading(false);
        }
      }
    };

    loadResumes();

    return () => {
      cancelled = true;
    };
  }, [refreshKey]);

  const handleUpload = async (event) => {
    event.preventDefault();

    if (!file) {
      setError("Please select a PDF or DOCX file.");
      return;
    }

    const fileError = validateResumeFile(file);

    if (fileError) {
      setError(fileError);
      return;
    }

    const formData = new FormData();

    if (title.trim()) {
      formData.append("title", title.trim());
    }

    formData.append("file", file);

    try {
      setUploading(true);
      setError("");
      setMessage("");

      const response = await api.post("/resumes/", formData, {
        headers: {
          "Content-Type": "multipart/form-data",
        },
      });

      setTitle("");
      setFile(null);

      const fileInput = document.getElementById("resume-file");
      if (fileInput) fileInput.value = "";

      const skills = response.data?.extracted_skills || [];
      const analysis = response.data?.analysis;

      if (analysis) {
        setMessage(
          `Resume uploaded. ATS score: ${analysis.overall_score}/100. Found ${
            skills.length
          } skill${skills.length === 1 ? "" : "s"} on your resume.`
        );
      } else {
        setMessage(
          "Resume uploaded. The ATS review could not be generated right now; use Re-analyze to try again."
        );
      }
      refreshResumes();
    } catch (err) {
      setError(getApiError(err, "Resume upload failed. Please try again."));
    } finally {
      setUploading(false);
    }
  };

  const handleSetPrimary = async (resumeId) => {
    try {
      setActionId(resumeId);
      setError("");
      setMessage("");

      await api.post(`/resumes/${resumeId}/set-primary/`);

      setMessage("Primary resume updated successfully.");
      refreshResumes();
    } catch (err) {
      setError(
        err.response?.data?.detail ||
          "Unable to update the primary resume."
      );
    } finally {
      setActionId(null);
    }
  };

  const handleDelete = async (resumeId) => {
    const confirmed = window.confirm(
      "Are you sure you want to delete this resume?"
    );

    if (!confirmed) return;

    try {
      setActionId(resumeId);
      setError("");
      setMessage("");

      await api.delete(`/resumes/${resumeId}/`);

      setMessage("Resume deleted successfully.");
      refreshResumes();
    } catch (err) {
      setError(
        err.response?.data?.detail ||
          "Unable to delete this resume."
      );
    } finally {
      setActionId(null);
    }
  };

  const handleAnalyze = async (resumeId) => {
    if (analyzingId !== null) return;

    try {
      setAnalyzingId(resumeId);
      setError("");
      setMessage("");

      const response = await api.post(`/resumes/${resumeId}/analyze/`);

      setResumes((previous) =>
        previous.map((item) =>
          item.id === resumeId
            ? { ...item, analysis: response.data }
            : item
        )
      );
      setMessage("ATS review is ready.");
    } catch (err) {
      setError(
        getApiError(
          err,
          "Unable to review this resume right now. Please try again."
        )
      );
    } finally {
      setAnalyzingId(null);
    }
  };

  const handleDownload = async (resume) => {
    try {
      setActionId(resume.id);
      setError("");
      setMessage("");

      // Files are private, so they are fetched with the login token and
      // saved from memory instead of opening a public link.
      const response = await api.get(`/resumes/${resume.id}/download/`, {
        responseType: "blob",
      });

      const url = URL.createObjectURL(response.data);
      const link = document.createElement("a");

      link.href = url;
      link.download =
        resume.original_filename ||
        `${resume.title}.${resume.file_type || "pdf"}`;

      document.body.appendChild(link);
      link.click();
      link.remove();

      URL.revokeObjectURL(url);
    } catch {
      setError("Unable to download this resume.");
    } finally {
      setActionId(null);
    }
  };

  const handleReplace = async (resumeId, newFile) => {
    if (!newFile) return;

    const fileError = validateResumeFile(newFile);

    if (fileError) {
      setError(fileError);
      return;
    }

    const formData = new FormData();
    formData.append("file", newFile);

    try {
      setActionId(resumeId);
      setError("");
      setMessage("");

      const response = await api.patch(`/resumes/${resumeId}/`, formData, {
        headers: {
          "Content-Type": "multipart/form-data",
        },
      });

      setMessage(
        response.data?.analysis
          ? "Resume replaced successfully. A new ATS review has been generated."
          : "Resume replaced successfully. The ATS review could not be generated right now; use Analyze resume to try again."
      );
      refreshResumes();
    } catch (err) {
      setError(getApiError(err, "Unable to replace this resume."));
    } finally {
      setActionId(null);
    }
  };

  return (
    <div className="crestline-layout">
      <aside className="sidebar">
        <a href="/dashboard" className="sidebar-brand">
          crestline<span>.</span>
        </a>

        <p className="sidebar-label">WORKSPACE</p>

        <nav className="sidebar-nav">
          <a href="/dashboard" className="sidebar-link">
            Dashboard
          </a>

          <a href="/jobs" className="sidebar-link">
            Find Jobs
          </a>

          <a href="/job-tracking" className="sidebar-link">
            Job Tracking
          </a>

          <a href="/resumes" className="sidebar-link active">
            <FileText size={19} />
            Resumes
          </a>
        </nav>
      </aside>

      <main className="dashboard-main">
        <header className="topbar">
          <div>
            <span className="topbar-heading">Workspace</span>
            <span className="topbar-subheading"> / Resumes</span>
          </div>
        </header>

        <div className="dashboard-content resume-content">
          <section className="resume-heading">
            <div>
              <p className="resume-eyebrow">YOUR CAREER PROFILE</p>
              <h1>Your resumes</h1>
              <p>
                Upload and manage your resumes. Crestline reads your PDF or
                DOCX, shows every skill it finds, gives each resume an ATS
                score, and suggests what to improve. Your newest upload always
                appears first.
              </p>
            </div>
          </section>

          {error && (
            <div className="resume-alert error">
              <AlertCircle size={18} />
              {error}
            </div>
          )}

          {message && (
            <div className="resume-alert success">
              <CheckCircle2 size={18} />
              {message}
            </div>
          )}

          <section className="resume-upload-card">
            <div className="resume-section-title">
              <div className="resume-section-icon">
                <Upload size={21} />
              </div>

              <div>
                <h2>Upload a resume</h2>
                <p>
                  PDF or DOCX · Maximum file size 5 MB · Scanned PDFs work
                  when OCR is enabled on this server
                </p>
              </div>
            </div>

            <form onSubmit={handleUpload}>
              <label className="resume-form-label">
                Resume title (optional)
                <input
                  type="text"
                  value={title}
                  onChange={(event) => setTitle(event.target.value)}
                  placeholder="Defaults to the file name"
                  maxLength={255}
                />
              </label>

              <label className="resume-form-label">
                Select PDF or DOCX file
                <input
                  id="resume-file"
                  type="file"
                  accept=".pdf,.docx,application/pdf,application/vnd.openxmlformats-officedocument.wordprocessingml.document"
                  onChange={(event) =>
                    setFile(event.target.files?.[0] || null)
                  }
                />
              </label>

              {file && (
                <p className="selected-resume-file">
                  Selected: {file.name}
                </p>
              )}

              <button
                type="submit"
                className="resume-upload-button"
                disabled={uploading}
              >
                {uploading ? (
                  <>
                    <LoaderCircle size={17} className="resume-spinner" />
                    Uploading...
                  </>
                ) : (
                  <>
                    <Upload size={17} />
                    Upload resume
                  </>
                )}
              </button>
            </form>
          </section>

          <section className="resume-list-section">
            <div className="resume-list-heading">
              <div>
                <h2>Your resumes</h2>
                <p>{resumes.length} resume(s) uploaded</p>
              </div>
            </div>

            {loading && (
              <div className="resume-empty-state">
                Loading your resumes...
              </div>
            )}

            {!loading && resumes.length === 0 && (
              <div className="resume-empty-state">
                <FileText size={35} />
                <h3>No resumes uploaded yet</h3>
                <p>Upload your first PDF or DOCX resume to get started.</p>
              </div>
            )}

            {!loading &&
              resumes.map((resume) => (
                <article className="resume-card" key={resume.id}>
                  <div className="resume-card-main">
                    <div className="resume-file-icon">
                      <FileText size={23} />
                    </div>

                    <div className="resume-card-info">
                      <div className="resume-title-row">
                        <h3>{resume.title}</h3>

                        {resume.used_ocr && (
                          <span className="ocr-resume-badge">
                            Read with OCR
                          </span>
                        )}

                        {resume.is_primary && (
                          <span className="primary-resume-badge">
                            <Star size={13} />
                            Primary
                          </span>
                        )}
                      </div>

                      <p>
                        {resume.original_filename} · Uploaded{" "}
                        {formatDate(resume.uploaded_at)}
                      </p>

                      <div className="resume-skills">
                        <strong>
                          Skills found
                          {resume.extracted_skills?.length > 0
                            ? ` (${resume.extracted_skills.length})`
                            : ""}
                        </strong>

                        {resume.extracted_skills?.length > 0 ? (
                          <div className="resume-skill-tags">
                            {resume.extracted_skills.map((skill) => (
                              <span key={skill}>{skill}</span>
                            ))}
                          </div>
                        ) : (
                          <span className="no-skills">
                            No known skills were found in this resume.
                          </span>
                        )}
                      </div>
                    </div>
                  </div>

                  {resume.analysis && (
                    <div className="resume-analysis">
                      <div className="resume-analysis-head">
                        <div className="resume-score-badge">
                          <strong>{resume.analysis.overall_score}</strong>
                          <span>ATS / 100</span>
                        </div>

                        <div>
                          <span className="resume-analysis-label">
                            ATS score ·{" "}
                            {resume.analysis.provider === "gemini"
                              ? "Gemini AI review"
                              : "Built-in resume review"}
                          </span>
                          <p className="resume-analysis-summary">
                            {resume.analysis.summary}
                          </p>
                        </div>
                      </div>

                      {(resume.analysis.strengths?.length > 0 ||
                        resume.analysis.improvements?.length > 0) && (
                        <div className="resume-analysis-grid">
                          {resume.analysis.strengths?.length > 0 && (
                            <div>
                              <h4>Strengths</h4>
                              <ul className="resume-points good">
                                {resume.analysis.strengths.map((item) => (
                                  <li key={item}>
                                    <Check size={14} />
                                    {item}
                                  </li>
                                ))}
                              </ul>
                            </div>
                          )}

                          {resume.analysis.improvements?.length > 0 && (
                            <div>
                              <h4>Suggestions to improve</h4>
                              <ul className="resume-points improve">
                                {resume.analysis.improvements.map((item) => (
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

                      {(resume.analysis.suggested_roles?.length > 0 ||
                        resume.analysis.missing_keywords?.length > 0) && (
                        <div className="resume-analysis-meta">
                          {resume.analysis.suggested_roles?.length > 0 && (
                            <div>
                              <span>Suggested roles</span>
                              <div className="resume-skill-tags">
                                {resume.analysis.suggested_roles.map(
                                  (role) => (
                                    <span key={role}>{role}</span>
                                  )
                                )}
                              </div>
                            </div>
                          )}

                          {resume.analysis.missing_keywords?.length > 0 && (
                            <div>
                              <span>Missing keywords</span>
                              <div className="resume-skill-tags missing">
                                {resume.analysis.missing_keywords.map(
                                  (keyword) => (
                                    <span key={keyword}>{keyword}</span>
                                  )
                                )}
                              </div>
                            </div>
                          )}
                        </div>
                      )}
                    </div>
                  )}

                  <div className="resume-card-actions">
                    <button
                      type="button"
                      className="resume-action-button resume-analyze-button"
                      disabled={
                        actionId === resume.id ||
                        analyzingId === resume.id ||
                        analyzingId !== null
                      }
                      onClick={() => handleAnalyze(resume.id)}
                    >
                      {analyzingId === resume.id ? (
                        <>
                          <LoaderCircle
                            size={16}
                            className="resume-spinner"
                          />
                          Reviewing...
                        </>
                      ) : (
                        <>
                          <Sparkles size={16} />
                          {resume.analysis ? "Re-analyze" : "Analyze resume"}
                        </>
                      )}
                    </button>

                    <button
                      type="button"
                      className="resume-action-button"
                      disabled={actionId === resume.id}
                      onClick={() => handleDownload(resume)}
                    >
                      <Download size={16} />
                      Download
                    </button>

                    <label className="resume-action-button">
                      <Upload size={16} />
                      Replace
                      <input
                        type="file"
                        hidden
                        accept=".pdf,.docx,application/pdf,application/vnd.openxmlformats-officedocument.wordprocessingml.document"
                        disabled={actionId === resume.id}
                        onChange={(event) => {
                          handleReplace(resume.id, event.target.files?.[0]);
                          event.target.value = "";
                        }}
                      />
                    </label>

                    {!resume.is_primary && (
                      <button
                        type="button"
                        className="resume-action-button"
                        disabled={actionId === resume.id}
                        onClick={() => handleSetPrimary(resume.id)}
                      >
                        <Star size={16} />
                        Set primary
                      </button>
                    )}

                    <button
                      type="button"
                      className="resume-delete-button"
                      disabled={actionId === resume.id}
                      onClick={() => handleDelete(resume.id)}
                    >
                      <Trash2 size={16} />
                      Delete
                    </button>
                  </div>
                </article>
              ))}
          </section>
        </div>
      </main>
    </div>
  );
}
