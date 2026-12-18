# Crestline

**An AI-assisted job search and career-preparation platform for freshers in India.**
Crestline gathers current openings from Adzuna, Jooble and Jobicy, compares them with your
resume, shows the skills you are missing, and tracks every application in one place.

> Status: working end to end locally; free-tier deployment is prepared
> (see [DEPLOYMENT.md](DEPLOYMENT.md)).

## What works today

| Area | Details |
|---|---|
| **Live jobs** | Daily sync from **Adzuna**, **Jooble** and **Jobicy** across software, data, QA, business, marketing, HR, support and operations roles; Jobicy listings are filtered to roles open to India. Duplicates are merged, old postings are skipped, and jobs that disappear are hidden. Every job is shown as a card with its source and date, and "Apply" opens the provider's page. |
| **Resumes** | Upload PDF or DOCX, replace, delete, choose a primary one. Real file checks (not just the extension), a size limit, private storage, owner-only download. Every resume gets an ATS score out of 100 with a summary, strengths, suggestions to improve, suggested roles and missing keywords; replacing the file generates a fresh review, and the newest upload is always listed first. Scanned PDFs are read with Gemini OCR when `RESUME_OCR_PROVIDER=gemini` and `GEMINI_API_KEY` are set; otherwise they are refused with a clear message. |
| **Match score** | An explainable estimate for every job: 80% skills + 20% experience fit. Title skills count more, "preferred" skills count less, and related skills earn partial credit (for example MySQL covers SQL). |
| **Skill gaps** | The dashboard lists the skills most often missing in your best-matching jobs, with topics and a project idea. |
| **Application tracker** | Saved, Applied, Assessment, Interview, Selected, Rejected, Withdrawn. Notes, interview dates, follow-up reminders, status history, search, filters, and statistics. One application per job. |
| **Practice tests** | 9 timed multiple-choice tests (1,350-question bank, 50 easy/50 medium/50 hard questions per test) in Python, SQL, Django, JavaScript and React, algorithms, aptitude and IT support. Choose Easy, Medium or Hard to start a 25-question test at exactly that level; retaking a level draws a fresh set of 25 questions that does not repeat the previous attempt. Every answer is explained; results show a score per topic and a review of each question. A test survives a page refresh, and it submits itself when time runs out. |
| **Mock interviews** | Role-based interviews with 50 technical, HR and behavioral questions, drawn fresh from a 100-question bank for every session. Answers can be typed or dictated by voice in supported browsers; where the browser cannot dictate, recorded audio can be transcribed by Gemini (`VOICE_TRANSCRIPTION_PROVIDER=gemini`). Answers save as you go and you can resume later; the report gives a score out of 10, feedback, strengths, improvements and a suggested answer per question. The question bank loads from a management command; the mock evaluator is used by default and Gemini can be enabled in `.env`. |
| **Dashboard & profile** | Everything comes from your own data: profile completion, recommendations (target roles first), upcoming interviews, next actions. |
| **Security** | JWT with refresh rotation and logout blacklist, password strength rules, rate limiting on login/sign-up/password change, owner-only data access, no secrets in the code, private resume files. |

**Optional AI features:** interview feedback, scanned-PDF OCR and server-side
voice transcription all work through Gemini and are off (or use the built-in
evaluator) by default, so the app runs without any AI key. See
`backend/.env.example` for the provider switches.

## How the match score works

```
score = 0.8 x skills + 0.2 x experience fit        (skills only, if the job states no level)

skills          weight 3 if in the job title, 1 in the description, 0.5 if "preferred"
                credit 1 = you have it (or a skill that implies it), 0.5 = a close alternative, 0 = missing
experience fit  your level (from your profile) compared with the job's level
```

It is an **estimate** based on the text available. Job sites share only a short
preview of each posting, so scores are labelled with a confidence level.

## Tech stack

- **Backend:** Python 3.12, Django 5.2, Django REST Framework, SimpleJWT (with token blacklist)
- **Database:** MySQL (PyMySQL)
- **Frontend:** React 19, Vite, React Router, Axios
- **Integrations:** Adzuna API, Jooble API, Jobicy API (public, no key), optional Gemini (interview feedback, OCR, voice transcription; off or mock by default)
- **Hosting plan:** Render (API + static site), TiDB Cloud (MySQL-compatible), GitHub Actions (daily sync)

```
 React (Vite) ──HTTPS──> Django REST API ──> MySQL
                              │
         GitHub Actions ──> manage.py sync_jobs ──> Adzuna / Jooble / Jobicy
```

## API overview

| Group | Endpoints |
|---|---|
| Account | `POST /api/users/register/` `login/` `token/refresh/` `logout/` `change-password/` — `GET/PATCH /api/users/profile/` |
| Jobs | `GET /api/jobs/` (search, filter, sort, paginate) `/api/jobs/<id>/` — `GET /api/jobs/<id>/match/` `/api/jobs/matches/?ids=1,2` |
| Resumes | `GET/POST /api/resumes/` (newest first) `GET/PATCH/DELETE /api/resumes/<id>/` `…/download/` `…/set-primary/` `…/analyze/` `…/analysis/` |
| Tracker | `/api/applications/` (CRUD, `?status=` `?search=` `?ordering=`) `…/stats/` |
| Practice tests | `GET /api/assessments/` `POST …/<id>/start/` `POST …/attempts/<id>/submit/` `GET …/attempts/<id>/result/` `GET …/performance/` |
| Mock interviews | `GET /api/interviews/questions/` `GET /api/interviews/sessions/` `POST /api/interviews/sessions/create/` `POST …/<id>/start/` `POST …/<id>/responses/<response_id>/submit/` `POST …/<id>/responses/<response_id>/transcribe/` `POST …/<id>/complete/` `POST …/<id>/evaluate/` `GET …/<id>/` |
| Dashboard | `GET /api/dashboard/` |

## Run it locally (Windows / PowerShell)

```powershell
# Backend
cd backend
python -m venv venv
.\venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
copy .env.example .env        # then fill in the values (database, keys, DEBUG=True)
python manage.py migrate
python manage.py seed_assessments   # loads the practice-test questions
python manage.py seed_interview_questions   # loads the mock-interview bank
python manage.py runserver

# Frontend (second window)
cd frontend
copy .env.example .env
npm ci
npm run dev

# Fetch jobs (Adzuna and Jooble keys in backend\.env; Jobicy needs no key)
python manage.py sync_jobs
```

## Tests

```powershell
cd backend
python manage.py test        # 479 tests
cd ..\frontend
npm run lint ; npm run build
```

The backend tests cover authentication, permissions, uploads (including fake and
oversized files), provider errors with mocked responses, deduplication, expiry,
the scoring rules, the tracker, the dashboard, rate limiting, resume OCR and
review, and voice-answer transcription.

## Design decisions worth knowing

- **No fake data.** Numbers on screen come from the database; empty states say so.
- **Provider links stay as given.** The apply link is the provider's page; it is never replaced or invented.
- **Resumes live in the database on the free host**, because its disk is wiped on every restart.
- **Errors never contain secrets.** Provider failures are reported without the request URL, which contains API keys.

## Screenshots

Add images to `docs/screenshots/` and link them here: landing page, jobs with
match scores, job match breakdown, dashboard, tracker.
