# ResumeOps: AI-first resume builder (implementation contract)

> **Superseded (December 2026).** The separate AI builder at `/ai-builder` was folded into the one dashboard at `/`
> (Create Resume, My Resumes, History, Candidates); `/ai-builder` now redirects there, and the `ai_first` setting is
> obsolete. This document is kept for the candidate-input contract and its history.

Original status: **integration branch, pending release verification**. The AI-first intake is served
at `/ai-builder`; it uses the existing workflow view for progress, verified outputs and
history. This branch incorporates PR #17 for testing; review and rollout
of that dependency remain independent release gates.


## Candidate input — exactly fourteen categories

**Only three fields are mandatory to start:** target role (`role`), candidate full name (`full_name`) and a valid phone number (`phone`, 7–15 digits). Email is optional; if supplied, it must be valid. The phone number is the required contact channel.

1. Target role or job title (`role`) — mandatory, selected from the role catalog.
2. Total years of experience (`years_of_experience`) — optional; derive only when dates support it.
3. Full name (`full_name`) — mandatory; preserve exactly as supplied.
4. Email (`email`) — optional.
5. Phone (`phone`) — mandatory.
6. Location (`location`) — optional.
7. Current company (`current_company`) — optional.
8. LinkedIn (`linkedin`) — optional.
9. GitHub (`github`) — optional.
10. Portfolio URL (`portfolio`) — optional.
11. Work experience (multiple; employer, designation, start/end dates and location only) (`work_experience`) — extract from uploaded source where available.
12. Education (multiple; degree, specialization, university, graduation year, CGPA) (`education`) — extract from uploaded source where available.
13. Projects (multiple; titles/names; source-imported notes may be retained as evidence internally) (`projects`) — include only when evidenced or confirmed.
14. Coding platforms (optional; platform name and URL) (`coding_platforms`).

AI must create the summary, organize skills, draft role-relevant responsibility wording, suggest project ideas and optimize ATS presentation. Do not ask the candidate to write resume sections manually. When source evidence is insufficient, show concise AI-generated claims for candidate confirmation or ask for a short factual clarification; never invent a completed job, technology, responsibility, metric, qualification or project. A project idea remains a portfolio idea until the candidate actually completes and confirms it.

## Proposed end-to-end flow

1. **Start** → choose import (PDF/DOCX/TXT etc.) or fill the fourteen intake categories.
2. **Extract / prefill** → preserve only candidate-provided basic details in the input form; preserve original document and attributable evidence separately; do not silently use an inferred skill as confirmed.
3. **Role intelligence** → combine role catalog with authenticated, publicly accessible job listings when lawful and available. Record source URL, role, retrieval time, and keyword evidence. Never label locally curated keywords as “current Naukri trends” without fresh sources. On failed fetch, continue using clearly labeled role-catalog suggestions.
4. **AI drafting** → Ollama produces professional summary, technical skills, core competencies, role- and years-appropriate work bullet proposals, candidate-project-description proposals, 2–3 suggested project **ideas** when real project details are absent, proposed achievement wording, and training/certification recommendations. Candidate must never write these sections manually as a prerequisite.
5. **Suggestion review** → each generated claim is shown beside its provenance: **verified from supplied source**, **candidate-confirmed**, **unverified suggestion**, **portfolio idea (not built)**, or **learning goal (not earned)**. Candidate can accept, edit or reject. Approval is an attestation to facts actually true for them; accepting a suggestion cannot convert a hypothetical project into completed work.
6. **Safety gate** → final resume may include only supplied, evidenced, or expressly candidate-confirmed factual claims. Unverified technologies, skills, responsibilities, metrics, tenure, certifications and generated project ideas must be excluded. A hypothetical role-based project can be presented separately as a future learning project, never as a completed work project.
7. **ATS/Naukri optimization** → select keywords from verified candidate capabilities and role vocabulary, use natural language without stuffing, show missing but relevant capabilities as suggestions rather than adding false claims. Distinguish recruiter-search matching from factual experience.
8. **Generation** → normal validated queue → RTX watcher → Ollama constrained improvements → ATS → deterministic LaTeX/PDF → Overleaf → verification → downloads/history/auto-reset. The approved, evidence-labeled profile must be immutable at submission and auditable by job ID.
9. **Recovery** → form, imported file, AI suggestions and approvals survive Cloudflare reauthentication; replay uses the same operation ID. Integrate with PR #17 after it is approved. Never lose in-flight work or create duplicate generation jobs.

## Experience-level composition

| Experience | Content policy |
| --- | --- |
| 0 years | Entry-level summary, education-first, **project ideas** clearly not completed, no invented internships |
| 1–3 years | Suggested implementation, debugging, API and testing bullets only where candidate confirms doing them |
| 3–5 years | Module ownership and integrations only with source evidence or candidate confirmation |
| 5–8 years | Architecture, mentoring, performance work only if genuinely supported |
| 8+ years | Leadership, system design and strategic contributions only if verified or candidate-confirmed |

Do not combine React + Angular, AWS + Azure, databases, or other incompatible stacks in a single project without candidate-supplied evidence or explicit confirmation. Separate work responsibilities from project implementation. Only use metrics supplied in evidence or confirmed from actual measurements; never invent impact percentages.

## Implementation scope

- Exactly fourteen intake categories on the AI-first page, with PDF, DOCX and TXT
  prefill. Import evidence stays in the authenticated server-side draft.
- Ollama proposals are opt-in, editable and scoped to their source experience or
  supplied project. Portfolio ideas and learning recommendations cannot enter the
  queue. Selected claims and the final normalized payload are enforced server-side.
- Each immutable approval queues through the existing watcher. Replaying the same
  approval returns the same job; attempting to change an approved draft returns 409.
- Role keywords are attributed to the curated ResumeOps catalog. External keyword
  attribution requires terms from an authorized source with its URL and retrieval date.
- The dashboard recovers approved work through the PR #17 Access flow.

## Two-phase rollout

The supervisor that is already running in production checks for the classic builder at `/`
and only learns new checks when its process restarts. The release therefore ships in two phases:

1. **Phase 1 (default).** `/` keeps the classic builder, `/ai-builder` serves the AI-first
   builder, `/workflow` serves the classic builder. This passes the running supervisor's
   unchanged health check. The new supervisor additionally verifies `/ai-builder` and its
   assets whenever a release ships them.
2. **Phase 2 (owner-run).** After Phase 1 acceptance and an idle check, set
   `"ai_first": true` in `dashboard-config.json` before the authorized administrator
   restart of the supervisor task. The supervisor reads configuration at startup and starts
   the dashboard with `RESUMEOPS_AI_FIRST=1` (an environment variable, so older releases used
   for rollback simply ignore it), serving the AI builder at `/` and the classic builder at
   `/workflow`. The supervisor reads the configuration only when it starts, so switching back
   (remove the key or set it to `false`) also needs a supervisor restart.
   Keep the previous classic release for rollback.
3. **Deploy order.** Update the watcher's `resume_bot` code and restart the watcher first, then
   promote the dashboard release. An older watcher rejects approved jobs (fails safe), and the
   dashboard imports `resume_bot.ai_review` from the code root (`code_root`), or from the project
   root when no code root is configured, as in production today.

## Approval records and claim audit

- An approved resume is queued with `target.approved: true`, which only `/api/ai-queue` can
  set. The watcher renders it exactly as approved and never applies AI polishing to it; the
  usual fact, LaTeX and PDF verification still runs.
- Before the job is created, the dashboard writes a permanent record to
  `approvals/<job>/<record-id>.json` in the data root: job name, resume SHA-256, operation,
  hashed approver identity, attestation, timestamp and every approved claim with its
  provenance. Records are created with an atomic no-overwrite link; replays are deduplicated
  and a different approval adds a new record. They are not part of the 24-hour import store.
- `resume_bot/claim_audit.py` checks that each summary, skill, responsibility, project detail,
  certification and achievement traces to an approved claim. The watcher rejects any
  approved job without a matching record. It also requires the extracted PDF text to
  match the approved fields in template order before local publication and Overleaf upload.
- The approver is stored as the dashboard's session-owner hash, not as an email address.

## Release gates

1. Unit, contract, security, browser, API and integration CI pass.
2. PR #17 is reviewed and merged or its auth changes are deliberately integrated without conflict.
3. Reviewer approves the AI-first implementation; the current draft contract PR alone is **not sufficient**.
4. Backup existing candidates/history; verify idle imports; use supervisor rollback.
5. Test at least three synthetic profiles: fresher, 2–3 years, 8+ years, plus real imported documents through Cloudflare Access.
6. Verify only confirmed claims are in PDFs and that final generated content is tailored, useful and not fabricated. Report remaining Naukri-source and real-iPhone gaps honestly.
## Optional public job-market sources

The AI builder accepts job titles directly and suggests the classic catalog roles.
It sends no candidate data to public job boards. An operator may place a private
`market-sources.json` at the project data root:

```json
{
  "greenhouse_boards": ["your-employer-board-token"],
  "authorized_postings": [
    {
      "title": "Warehouse Planning Manager",
      "description": "Experience with inventory forecasting and workforce planning.",
      "url": "https://example.com/jobs/warehouse-planning-manager",
      "retrieved_at": "2026-11-18T08:00:00+05:30"
    }
  ]
}
```

Set each retrieval timestamp to its actual value. The system excludes entries over
30 days old, selects similar titles, extracts role terms and requirement excerpts,
and attaches source URLs, retrieval dates and title relevance to the review.
Absent a relevant source, it uses the matching curated catalog family where
available. For unrelated titles it leaves the keyword list empty.

The Greenhouse Job Board API is read-only here. The locally supplied entries allow
authorized exports or lawfully obtained descriptions, including Naukri when the
operator has permission. ResumeOps does not automate requests to Naukri. The
approval record retains the research used for review. Employer wording guides
drafting but never supplies candidate claims.

The candidate form still requests the same fourteen categories. Approved
competencies appear in a dedicated PDF section. Work and project claims cannot
repeat the same wording, and recognized technologies require resume evidence or
a confirmed skill in addition to approval of the individual bullet.
