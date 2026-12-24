# ResumeOps

ResumeOps combines candidate entry, target roles, keyword coverage, and template preview with the existing Ollama, LaTeX, PDF, Overleaf, and watcher pipeline. Confirm facts at intake. The watcher handles generation, validation, publication, verification, and retries. Target keywords are scored against the supplied facts and never inserted as qualifications.

## Create Resume

**Create Resume** has two modes with one layout:

- **Upload Files** has only **Choose Files** (up to 10 PDF, DOCX, TXT, JPG or PNG files, 12 MB in all), **Target Role**, the required consent and **Generate Resume**. Every other fact comes from the documents. A fact they do not state becomes a question on the resume card; nothing is guessed.
- **Enter Manually** is a separate form for typing the candidate's details.

**Target Role** offers the catalog roles in `resume_bot/roles.json`, plus **Custom Role** for any other title. A title that is a catalog role name or one of its title variations uses that role. Any other title is kept as typed on the resume and takes its ATS keywords from the nearest catalog role, so no title is left without keywords. For example, QA Engineer takes the Software Tester keywords, Senior Software Engineer the Software Engineer ones and Big Data Engineer the Data Engineer ones (`nearest_role` in `resume_bot/ai_review.py`).

**My Resumes** shows three metrics (Total Resumes, Completed, In Progress). Each resume card shows its own live progress, with the AI verification details collapsed.

## AI Edit

AI Edit changes a finished resume. Both entry points use one engine (`resume_bot/ai_edit.py`):

- **AI Edit on a resume card** works on that exact resume, with no candidate selection.
- **AI Edit in the My Resumes header** (global) finds the resume from the request: the candidate by name, then the resume by the role the request names. When more than one resume matches, it lists them to choose from.

A request can be a correction in plain words ("Change Bhavana's graduation year from 2024 to 2026", "Add Docker to the skills", "Remove Git from skills"), a new target role ("Regenerate as DevOps Engineer"), or a job description. A job description can be pasted or uploaded as a PDF, DOCX, TXT, JPG, JPEG or PNG file of up to 6 MB. AI Edit then lists the job keywords the verified facts support, the skill gaps it will not add, and the Career Objective priorities. It reorders skills, work lines and projects so that what the job asks for comes first. It uses verified candidate facts only, and never adds a skill, technology or result that the facts do not state.

**Original vs edited, before approval.** The preview lists every proposed change in a table with Apply, Change, Original and Edited columns. Each change has its own tick box. Untick any change you do not want, then choose **Apply**. Nothing changes until you apply.

Applying creates a new version. It regenerates the PDF and LaTeX, recalculates the ATS score and syncs Overleaf. The original resume stays unchanged.

**Compare with original.** A resume made by AI Edit has a **Compare with original** button on its card. It shows every field that differs between that version and the resume it came from.

## Isolated staging on Windows

The automation intake accepts candidate evidence documents, including education records, earned
certificates, experience letters, project descriptions and resumes. Users can submit up to 10 PDF,
DOCX, TXT, JPG or PNG documents for one candidate, with a combined 12 MiB limit. The server validates
the same limits, reads every document and combines the evidence before asking for missing facts.
Text-based PDFs are read with Poppler. Image-only and mixed scanned PDFs are rendered with
`pdftoppm` and OCR is limited to 20 pages. JPG/PNG and rendered pages use Tesseract when installed,
or Windows' built-in OCR on Windows. Linux installations need `tesseract-ocr`; Windows needs its OCR
language feature. The Windows helper runs with process-scoped `RemoteSigned`, honoring enforced
Group Policy without changing persistent execution policy. OCR failure asks the user for clearer
evidence or manual entry. Include `resume_bot/ocr_windows.ps1` when packaging Windows code.
Legacy single-document submissions retain their request format and continue to work.

Use a separate checkout and empty private inbox and output directories. Install Python 3.12, MiKTeX or TeX Live with Latin Modern, and Poppler. Then run:

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m playwright install chromium
.\.venv\Scripts\python.exe dashboard\resume_dashboard.py --root . --port 18769
```

In a separate console from that checkout, create an inbox if the dashboard has not created it yet. Use an authorized Overleaf Chrome profile for verification.

```powershell
.\.venv\Scripts\python.exe -m resume_bot watch --inbox inbox --output output --overleaf --browser-profile 'C:\path\to\authorized-profile'
```

Open http://127.0.0.1:18769 for the dashboard: Create Resume, My Resumes and, for operators, History and the Candidates tab. Since December 2026 it is the only signed-in interface: the classic builder (`/workflow`), the AI builder (`/ai-builder`), Operations (`/operations`) and the old second address `/automated` redirect to it, and `/workflow#history` opens History. ATS readiness is a ResumeOps rubric. The keyword percentage is reported separately.

On the Candidates tab every application, whatever its status, has **Preview Input** and **Download Input**: the details exactly as the candidate submitted them (personal and recruiter details with the passport photo, target role, skills, work experience, education, projects, certifications and achievements), read only from the intake's stored form and never from the facts, AI drafts or resume. Download Input saves `Candidate_Name_Designation_Input.pdf`, printed by the Chromium that Playwright installs. Only `operator_accounts` can open either (`/api/intake/input`).

My Resumes (every 1.3 seconds) and Candidates (every 5 seconds) refresh without disturbing the reader (`dashboard/live-update.js`): a card or row whose progress, stage or GPU reading changed is updated in place, so open sections, ticked boxes, typed text and focus stay; one whose status changed is rebuilt and keeps them too; and the card being read stays at the same height on screen, also on Safari, which has no scroll anchoring of its own. A tablet's address bar showing and hiding never repaginates My Resumes. `tests/test_live_refresh.py` covers phones, tablets and computers.

Set optional environment values from `.env.example` in the service account environment. If `RESUMEOPS_MONGODB_URI` is set, ResumeOps upserts role keyword records and ATS score metadata after PDF verification. It stores the score and source hash in MongoDB without candidate contact fields or document contents. Connection failures remain visible as a blocked job and are retried. With no MongoDB URI, canonical records remain on local disk. Never configure the original external provider key.

The watcher retries transient Ollama, MongoDB, browser and build failures with backoff. Missing facts must be supplied or corrected at intake. An identical source and model reuse the previous revision and validated PDF. The Overleaf upload journal prevents a new submission when the previous outcome is ambiguous.

## Ollama model selection

Operators can open **Ollama model** beside **My Resumes** or **Candidates → Model settings**. The selector shows
installed model sizes and digests and the models currently loaded in Ollama, including reported VRAM. Choose
an installed local model or restore the service default. The choice is shared by the dashboard and watcher and
survives restarts. New AI work picks it up without restarting. In-progress jobs keep their recorded model across
retries, and changing the choice does not regenerate published resumes. Jobs and new build results record the
model when known. An unavailable selected model or invalid saved preference is reported instead of switching models.
The dashboard and watcher should share the same data root and Ollama server
(`OLLAMA_URL`, normally `http://127.0.0.1:11434`). Each service uses its `--model` or `OLLAMA_MODEL` default
when no override is saved.

Before merging a selector release, run `python ci/check_ollama_models_live.py TAG_A TAG_B` on the RTX laptop
with two exact installed local model tags and the same `RESUMEOPS_GPU_GATE` directory as the watcher. The
probe uses a disposable preference and synthetic JSON. Its output records both model digests, persisted
selections, and nonzero VRAM from Ollama after each inference. Review the selector on loopback staging before
following the production release steps in `AGENTS.md`.

### GPT-OSS 120B on Groq (optional, free plan only)

The list also offers **GPT-OSS 120B (Groq, free)**, the one model that runs off this laptop (`resume_bot/groq.py`). It
is never the default, and it can be chosen only once a key is set.

- **Key.** Create a key at console.groq.com on the Free plan, with no payment method. Set it as the user environment
  variable `GROQ_API_KEY` on the RTX laptop, typed into a prompt so it never appears on screen or in history:
  `$k = Read-Host 'Groq API key' -AsSecureString; [Environment]::SetEnvironmentVariable('GROQ_API_KEY', [Net.NetworkCredential]::new('', $k).Password, 'User')`.
  The dashboard and watcher read it from the account's variables, so no restart is needed. It is never stored in a
  file, log, job record or page, and it is sent only to `api.groq.com`. Data Controls → Zero Data Retention in the Groq
  console stops Groq's own abuse logging as well.
- **Free plan only.** Before candidate facts are first sent with a key (and every 6 hours), ResumeOps sends one
  request without candidate data and reads the limits Groq reports. Limits above the free plan's mean the
  organization is on a paid plan, and the key is not used again. A Free-plan organization has no payment method, so
  Groq cannot charge it.
- **Limits.** The free plan allows 10 requests and 8,000 tokens a minute, and 100 requests and 200,000 tokens a day.
  Requests wait only as long as Groq's continuous per-minute refill needs. The daily allowance also refills
  gradually, and the model panel shows when Groq reports it full again. If the remaining requests or tokens cannot
  finish a resume (12 requests and 25,000 tokens until this laptop has measured its own; on the 13 fictional
  applications a resume took 6 to 11 requests, about 6,500 tokens), the resume runs on the default model from its
  start. A daily limit reached part-way moves the rest of the job there.
- **Fallback.** These all run on the default model (qwen2.5:7b): no key, a paid plan, a daily limit, a refused or
  failed request, a request larger than the free plan's tokens a minute, or an answer that cannot be used. Nothing is
  hidden: the card says "Ran on" both models, and its timeline gives the reason.
- **Privacy.** Only a job whose candidate is known sends anything. The name, email, phone, location, profile links,
  identity numbers and labelled personal details become placeholders such as `[NAME_1]`, and the answer is restored
  before use (`resume_bot/privacy.py`). An uploaded resume is always read on this laptop.
- **Usage.** `.resumeops-groq-usage.sqlite` in the data root records each request's tokens and the quota Groq
  reported. It holds no prompts, answers or candidate data. The model's details panel shows today's requests, tokens
  and resumes, what is left, and the last 7 days.

To compare it with qwen2.5:7b on the 13 fictional IT applications, run `quality_benchmark.py --model
groq/openai/gpt-oss-120b` and `quality_report.py` on the two output folders. The 13 need about 100 requests, the
free plan's whole day, so run them in two batches with `--only` (about 12 resumes a day).

## Restarting the watcher after a deployment

The watcher keeps the code it loaded at startup. To load new `resume_bot` code without an administrator console, create an empty file named `.resume-bot-restart` in the inbox. The watcher finishes the job it is running, removes the file, and exits between jobs. `start_windows.ps1` restarts it about 30 seconds later with the code now on disk. To confirm which code is running, read `inbox/.resume-bot-health.json`: `code` lists the git blob id of every loaded `resume_bot/*.py` file, and `pid` and `started` identify the process. Each generated `result.json` records `ollama_runtime`, which is Ollama's `/api/ps` report of how much of the model sat in GPU memory.

## Tests and release gates

```powershell
$env:RESUME_BUILDER_REQUIRE_BROWSER='1'
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe dashboard\check_dashboard.py .
.\.venv\Scripts\python.exe dashboard\check_cloudflare_access.py
```

CI runs everything in four parts (`python ci/run_checks.py unit-a|unit-b|browser|live`); AGENTS.md shows the local run.

CI tests the application and builds a source-only staging ZIP. Production promotion is manual and requires explicit approval following security and real end-to-end checks. Validate every release on a separate loopback port first.

For a production cutover, preserve the existing private inbox, output, Chrome profile and Overleaf journal. Coordinate the watcher and dashboard upgrade to avoid sending targeted requests to an old worker. The dashboard supports a separate data root and code root with `--root` and `--code-root`. The supervisor accepts an optional `code_root` configuration field and forwards it via `RESUMEOPS_CODE_ROOT`. Run the upgraded watcher from the verified code checkout, pointed at the existing data paths. Keep the previous dashboard release and watcher launcher available, retain targeted jobs during rollback, and resume them when the upgraded watcher is restored. Verify the local homepage, assets, status API and origin JWT gate, followed by the authorized public surface. Keep the production origin on loopback and retain its Cloudflare Access policy.

### Single-submit release

The dashboard at `/` accepts a supported resume file or basic candidate details, a target title, and publication consent. The dashboard persists the submission and prepares a source-backed profile. The watcher renders and verifies it using its existing Overleaf session. The model ranks verified facts within their original sections. The target headline expresses an objective, and historical job titles stay as supplied.

The dashboard is the only homepage a release has. An older release (kept for a rollback) chose its homepage from `RESUMEOPS_AUTOMATION_FIRST`, so the supervisor still sets it unless `dashboard-config.json` says `"automation_first": false`, which its checks refuse; they also refuse the obsolete `"ai_first"`. `deploy/dashboard-config.template.json` lists every setting production needs. Copy it to `C:\Users\codet\ResumeOpsDashboard\dashboard-config.json` and fill in the Cloudflare Access team name, the application's AUD tag and the administrator's email: these stay out of the repository, and the placeholders fail the checks. `operator_accounts` lists the Cloudflare Access emails that see Candidates and the shared History, and must not be empty. The supervisor reads the file only when it starts, so an administrator restarts it with `Install-ResumeOpsBoot.ps1 -Start` after an edit. `dashboard_supervisor.py config` reports a missing setting, or a file that changed after the supervisor started. The release pipeline runs it before every deploy, and the smoke checks run `dashboard_supervisor.py check`, which also requires the dashboard at `/` and every classic address redirecting to it. Automated History and downloads belong only to the submitting account. Private automation work uses `inbox-private`, `output-private` and `.resumeops-automation.sqlite3` alongside the existing data paths. Earlier releases do not scan those directories. Keep them and their approval records during rollback so the matching release can resume work.

Run `python dashboard/check_automation.py` from the source root. It exercises the real local PDF compiler and a fixture Overleaf adapter, along with mobile one-submit, account isolation, retry and deduplication. Run a separate authenticated HTTPS acceptance test with the authorized Overleaf account after cutover.
