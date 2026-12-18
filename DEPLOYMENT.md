# Deploying Crestline (free tier)

Crestline runs as three small pieces:

| Piece | Where | Cost |
|---|---|---|
| Website (React) | Render static site | free |
| API (Django) | Render web service | free (sleeps when idle) |
| Database (MySQL-compatible) | TiDB Cloud Starter | free allowance |
| Daily job sync | GitHub Actions | free for public repos |

Free-tier terms change. Before you start, read the current limits on
render.com/docs/free and the TiDB Cloud pricing page, and **never add a payment
card unless you accept being charged.**

---

## 0. What you need

- A GitHub account and a repository with this project (public makes the daily
  sync free).
- A Render account (render.com).
- A TiDB Cloud account (tidbcloud.com).
- Your Adzuna App ID/Key and Jooble key (Jobicy needs no key), and a Gemini key if you use one.

Make sure your repository's `.gitignore` contains at least:

```
.env
.env.*
!.env.example
venv/
node_modules/
dist/
media/
staticfiles/
db.sqlite3
*.log
```

Run `git status` and confirm **no `.env` file and no resume is listed** before you push.

## 1. Database: TiDB Cloud Starter

1. Create a **Starter** cluster (the free one).
2. Open *Connect* and note the **host**, **port (4000)**, **user** and **password**.
   The user name looks like `abc123.root`. Create a database called `crestline_db`
   (or use the default one and note its name).
3. **Test it from your own PC before deploying.** In PowerShell, from `backend`:

```powershell
$env:DB_HOST     = "gateway01.xxxx.prod.aws.tidbcloud.com"
$env:DB_PORT     = "4000"
$env:DB_USER     = "abc123.root"
$env:DB_PASSWORD = "your-password"
$env:DB_NAME     = "crestline_db"
$env:DB_SSL_CA   = (python -c "import certifi; print(certifi.where())")

python manage.py migrate
python manage.py test --noinput
```

If `migrate` finishes and the tests pass, the database works with Crestline.
If something fails, **stop and send me the error**: TiDB is MySQL-compatible but
not identical, and we may need a small adjustment (or a different database).
Close the PowerShell window afterwards so the password does not linger.

## 2. API and website: Render

1. Push the project to GitHub.
2. In Render: *New* -> *Blueprint* -> pick your repository. Render reads `render.yaml`
   and creates `crestline-api` and `crestline-web`.
3. When asked for values, enter:

| Variable | Value |
|---|---|
| `DB_HOST`, `DB_USER`, `DB_PASSWORD`, `DB_NAME` | from TiDB (step 1) |
| `ADZUNA_APP_ID`, `ADZUNA_APP_KEY`, `JOOBLE_API_KEY` | your keys (Jobicy needs no key) |
| `GEMINI_API_KEY`, `GEMINI_MODEL` | only if you use Gemini (else leave blank) |
| `INTERVIEW_EVALUATION_PROVIDER`, `RESUME_ANALYSIS_PROVIDER` | `mock` (default, no key) or `gemini` |
| `RESUME_OCR_PROVIDER` | `off` (default) or `gemini` for scanned PDFs |
| `VOICE_TRANSCRIPTION_PROVIDER` | `off` (default) or `gemini` for recorded voice answers |
| `CORS_ALLOWED_ORIGINS` | your website address, e.g. `https://crestline-web.onrender.com` (no trailing slash) |
| `VITE_API_BASE_URL` (website) | your API address plus `/api`, e.g. `https://crestline-api.onrender.com/api` |

   The real addresses are shown on each service's page after it is created. If
   the first deploy used placeholders, edit the values and redeploy.
4. The API build runs `build.sh` (install, collect static files, **migrate**, and load the practice-test and mock-interview question banks).
   First builds take a few minutes.

`DJANGO_SECRET_KEY` is generated for you. `PRODUCTION`, `DEBUG`, `FILE_STORAGE`
and `NUM_PROXIES` are already set in `render.yaml`.

## 3. Daily job sync: GitHub Actions

In your repository: *Settings -> Secrets and variables -> Actions*.

Secrets: `DJANGO_SECRET_KEY` (any long random text), `DB_NAME`, `DB_USER`,
`DB_PASSWORD`, `DB_HOST`, `DB_PORT`, `ADZUNA_APP_ID`, `ADZUNA_APP_KEY`, `JOOBLE_API_KEY`.
Jobicy needs no secret; the sync fetches it automatically and keeps only listings that are open to candidates in India.

Variable (optional): `JOB_SYNC_KEYWORDS` and `JOB_SYNC_LOCATIONS`, comma separated. If either is unset, the defaults in `backend/config/settings.py` are used.

Then open the *Actions* tab -> *Sync jobs* -> *Run workflow* once to test it.
It then runs every day at 04:00 India time.

## 4. After deploying: check these

1. `https://<api>/healthz/` shows `{"status": "ok"}`.
2. Open the website, register, log in.
3. Upload a text-based PDF resume, download it, then **trigger a restart** from
   the Render dashboard and confirm the resume is still there. Try **Analyze
   resume** to check the review panel; scanned-PDF OCR and server-side voice
   transcription only work if you enabled those Gemini providers.
4. Run the *Sync jobs* workflow, then open the Jobs page.
5. Try 11 wrong passwords in a row on the login page: you should get a
   "too many requests" message.

## 5. Things to know

- **The API sleeps when idle.** The first visit after a quiet period can take
  about a minute. Tell people (or add a line to your README) before sharing the link.
- **Resumes are stored inside the database**, because the free web server's disk
  is wiped on every restart. Keep the database size within the free allowance.
  An object store (for example Cloudflare R2) is the better long-term design.
- **Rate limiting counts visitors by address.** `NUM_PROXIES=1` assumes one proxy
  in front of the API. If every visitor seems to share one limit, check the
  `X-Forwarded-For` header in the logs and adjust.
- **Rotate secrets** if one is ever pasted somewhere public: Adzuna, Jooble,
  Gemini, the database password.
- **HSTS** is set to one hour on purpose. Raise `SECURE_HSTS_SECONDS` only after
  everything works over HTTPS, and only if you use your own domain.

## 6. Troubleshooting

| Symptom | Likely cause |
|---|---|
| Website loads but every request fails | `VITE_API_BASE_URL` wrong, or `CORS_ALLOWED_ORIGINS` missing the website address |
| API returns `Bad Request (400)` | host not in `ALLOWED_HOSTS` |
| Build fails at `migrate` | database values wrong, or the database blocks the connection |
| `SSL` / certificate error | `DB_SSL_CA` path wrong |
| Login says "Request was throttled" for everyone | `NUM_PROXIES` does not match the real proxy count |
