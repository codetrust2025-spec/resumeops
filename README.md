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

### Free cloud models (optional, free plans only)

The list also offers eight models that run off this laptop, on their providers' free plans (`resume_bot/cloud.py`).
None is ever the default, and each can be chosen only once its provider's keys are set.

| Model | Provider | Free limits (24 Dec 2026) | Who may receive |
|---|---|---|---|
| GPT-OSS 120B | Groq | 10 requests and 8,000 tokens a minute, 100 requests and 200,000 tokens a day, per model | real candidates |
| Qwen 3.8 27B (preview) | Groq | the same, its own quota | real candidates |
| Gemma 4 26B | Cloudflare Workers AI | 10,000 neurons a day for the account, reset 00:00 UTC; ResumeOps stops at 9,000 | real candidates |
| GLM 4.7 Flash | Cloudflare Workers AI | shares those neurons | real candidates |
| GLM 5.3 | OpenRouter (Decart) | 20 requests a minute and 50 a day for all the account's free models | fictional test candidates only |
| Nemotron 3 Ultra 550B, 3.5 Super VL, 3.5 Lightning | OpenRouter (NVIDIA) | share those 50 | fictional test candidates only |

Google's Gemini 4 Hydrogen and Gemini Helium are not offered: on the free tier Google uses what is sent to improve its
products, people may read it, and its terms ask for no personal information. Groq and Cloudflare keep and train on
nothing sent to these models; NVIDIA logs what is sent "to improve NVIDIA products", and Decart's terms let it use
content "to develop, improve ... the Platform", so the OpenRouter models never receive a real candidate's facts, not
even with personal details withheld (below).

- **Keys.** Set each as a user environment variable on the RTX laptop, typed into a prompt so it never appears on
  screen or in history, for example
  `$k = Read-Host 'Groq API key' -AsSecureString; [Environment]::SetEnvironmentVariable('GROQ_API_KEY', [Net.NetworkCredential]::new('', $k).Password, 'User')`.
  The variables: `GROQ_API_KEY` (console.groq.com, Free plan, no payment method); `CLOUDFLARE_WORKERS_AI_TOKEN` and
  `CLOUDFLARE_ACCOUNT_ID` (a token from the "Workers AI" template, for one account on the Workers Free plan);
  `OPENROUTER_API_KEY` (an account that never bought credits). The dashboard and watcher read them from the account's
  variables, so no restart is needed. A key is never stored in a file, log, job record or page, and goes only to its
  own provider. Groq's Data Controls → Zero Data Retention stops Groq's own abuse logging as well.
- **Nothing is paid.** Before every request ResumeOps checks that the provider will not charge it. Groq: the limits it
  reported in the last 10 minutes are the free plan's, or a request without candidate data reads them; a paid plan's
  key is never used again. OpenRouter: the account has never bought credits and spent nothing, the model is a `:free`
  one priced at 0 in OpenRouter's list, and its free requests for the day are not used up; an answer that cost
  anything stops OpenRouter for good. Cloudflare: the neurons used today (counted from each answer's tokens and
  Cloudflare's published rates, or Cloudflare's own count in the answer when that is more) stay under 9,000 with this
  request's largest answer, so an account on Workers Paid is never billed either. Gemma 4 26B and GLM 4.7 Flash are
  told not to think (`enable_thinking: false`): left to, they spent a whole answer's tokens on thinking and wrote no
  answer. A `402 Payment Required` from any provider moves the request on.
- **Limits and capacity.** Requests are spaced to keep within a provider's per-minute limits, and one it still refuses
  for its minute's limit is sent again after the wait it names. Groq also limits Qwen 3.8 27B to 1,000 answer tokens a
  minute (its refusals say so; its published limits do not), with an expected answer size of its own: 25 of 112
  requests to it were refused for a per-minute limit (16 of them for those 1,000 tokens) and sent again, none moved
  and none counted against the day. A resume starts on a model only when its remaining daily quota can finish the
  largest resume of the last 7 days on that model (its plan checks included, and one that ran out counted at what it
  used plus the request that moved) with 2 requests to spare (Groq refills a model's requests one every 14.4 minutes,
  and the count includes that); once started, its later stages stay on that model and may use the last requests.
  Otherwise it starts on the next model. The model panel shows each model's use today, what is left, about how many
  resumes that is, who shares the quota, and when Groq reports its requests full again. On the fictional applications
  GPT-OSS 120B needed 6 to 11 requests and about 6,500 tokens a resume, and Qwen 3.8 27B 6 to 10 requests (11 with a
  plan check) and about 3,700 tokens: about 12 resumes a day each, of which the panel promises about 8 (it counts each
  as large as the largest). One resume takes Groq a few seconds; back to back, the 10 requests a minute allow about
  one a minute.
- **Fallback.** Past a model's limits, or when its provider refuses or fails, a request moves along the chain GPT-OSS
  120B → Qwen 3.8 27B → Gemma 4 26B → GLM 4.7 Flash (skipping the selected one and any without keys), then to the
  default model (qwen2.5:7b). The OpenRouter models are never in it. Nothing is hidden: the card says "Ran on" each
  model, and its timeline gives every move and its reason.
- **Privacy.** Only a job whose candidate is known sends anything. The name, email, phone, location, profile links,
  identity numbers and labelled personal details become placeholders such as `[NAME_1]`, and the answer is restored
  before use (`resume_bot/privacy.py`); an answer that invents or rewrites a placeholder is refused. An uploaded resume
  is always read on this laptop. An OpenRouter model receives a job only when its candidate is one of the fictional
  fixtures that `quality_benchmark.py` registers and has an address on a domain reserved for examples
  (`example.com`): production registers none, so no real job ever qualifies.
- **Usage.** `.resumeops-cloud-usage.sqlite` in the data root records each request's provider, model, tokens, neurons
  and the quota the provider reported. It holds no prompts, answers or candidate data.

To compare a cloud model with qwen2.5:7b on the 13 fictional IT applications, run `quality_benchmark.py --model <name>`
(for example `groq/openai/gpt-oss-120b`) and `quality_report.py` on the two output folders. The 13 need about 100
requests: on Groq that is a model's whole day, so run them in two batches with `--only`; on OpenRouter's 50 free
requests a day, all four of its models take about 10 days.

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
