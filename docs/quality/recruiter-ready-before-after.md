# Recruiter-ready resumes: root causes, fixes and before/after (Dec 2026)

Ten resumes of one candidate (V1-V10, one per local and free cloud model, 22-25 Dec 2026) all scored 10 or 11 of 11
standards and ATS 89, yet their projects held cut sentences ("Developed a reusable."), padding ("Implemented duplicates
functionality."), wrong verb forms ("troubleshooted"), two tenses in one line, the same fact twice, lines cut where a
PDF wrapped them, "ADF" beside "Azure Data Factory", "Microsoft fabric DP 600" and "B. Tech In". A baseline of the
13 designations from minimal applications (below) showed the other half: an 8-year Senior DevOps Engineer printed two
generic lines for the current job, freshers' projects printed as bare headings, and drafts put two tools for one purpose in one
line (Jenkins and GitHub Actions).

## Root causes

| # | Cause | Where | Effect |
|---|---|---|---|
| 1 | Prompts asked for a fixed count of lines and banned most enrichment, but never described the work of the candidate's level | `generate.draft_role_content` | the same 7-8 generic lines for an intern and a principal engineer; padded lines pruned to 2-3 |
| 2 | No enrichment of the candidate's own projects | `automation_jobs._prepare_observed` | a project given as a name and stack printed as a heading only; the candidate was asked to type everything |
| 3 | Projects forced to 4-5 points by splitting a sentence at commas and filling gaps with "Implemented <item> functionality." | `ai_sections.write_project`, `PROJECT_POINTS` | fragments (D1, D2, D7), padding (D3), the same fact twice (D6), thin points (D9), 7 points (D10) |
| 4 | No grammar check: a line was judged by length, an opening verb and the facts it names | `ai_sections`, `ats.py` | wrong verb forms, mixed tenses, cut lines and weak openers passed every check (D4, D5, E1-E3) |
| 5 | The 11 standards were structural (sections present, line counts, keywords) | `standards.py`, `ats.py` | a resume full of fragments was "verified" 11/11 and ATS 89 (Q1) |
| 6 | The benchmark used detailed applications, an honest reviewer and no ground truth | `quality_benchmark.py`, `quality_report.py` | nothing measured what the AI adds from little input, or whether its suggestions were true |

Smaller defects with their own causes: a skill and its abbreviation both kept (S1: `distinct_skills` compared
spellings only), certification and degree casing (C1, Ed1: no product or degree casing), a long tech stack wrapping the
project heading (L1) and "[Pune]" printed as a location (L2).

## Fixes

1. **Level-aware drafting** (`generate.experience_level`, `job_level`, `LEVEL_SCOPE`, `draft_lines`). Each job is
   drafted at its level: fresher, junior, mid or senior from the years and the title, an earlier job one level lower
   unless its title says Senior. The prompt describes the realistic scope of that level, asks for up to (never
   exactly) 4-7 lines of 12-28 words, prefers the candidate's own tools, and forbids filler, generic endings,
   high-traffic and real-time claims. Each drafted line is repaired, then refused if it has a language problem
   (`language.line_problems`), brings a second tool for a job the stack already does (`conflicting_tools`), or claims
   leading or mentoring below the senior level. Drafts remain unticked suggestions in the review card.
2. **Project detail suggestions** (`generate.draft_project_details`, `PROJECT_ASPECTS`). A project the candidate gave
   in fewer than three points gets up to five suggested details, each about a different aspect (architecture, data,
   integrations, security, testing, deployment, a problem solved), checked like drafted work lines and against the
   project's stack. They appear in the same review card as tickable lines (`automation.js`, `skillSuggestions`):
   one consolidated confirmation screen, and only ticked details are printed.
3. **No forced points** (`ai_sections.write_project`). A project's complete sentences are kept as written, one point
   each, without a model request. A long paragraph is rewritten into one to five grouped, complete points; there is
   no count target, and points cut at commas, "functionality" padding, repeated facts and lost contributions are
   refused, with the candidate's own sentences as the fallback.
4. **Language module** (`resume_bot/language.py`). Fragments, cut sentences, verbs without objects, wrong verb forms,
   mixed tenses within a line or a job, doubled words, weak openers, padding, filler, generic endings, tool tails the
   sentence already states, and the same fact twice within a job or project. Deterministic repairs (verb forms, one
   tense per job, a period only where the sentence is complete, product casing, joining PDF-wrapped lines) run first.
   A final "Language check" stage (`ai_sections.polish_language`) asks the model to correct each line still
   defective; a correction is accepted only if it adds no fact, tool or number and removes the problem, and the whole
   result must pass the watcher's `rewrite_problems` check again before the PDF is built.
5. **Scoring that reads the content** (`standards.py`, `ats.py`). Three new standards: complete, grammatical
   sentences; specific wording without repetition or filler; technically coherent work and projects (one tool per
   purpose unless a migration is stated). Experience depth is judged by the level's minimum of specific lines
   (8+ words), not the old 7-8 count. The ATS content-quality score loses points for ungrammatical lines. A resume
   with any of these defects is never verified.
6. **Ground-truth benchmark** (`tests/fixtures/it_roles_truth`, `quality_benchmark.py --reviewer truth`,
   `quality_report.py --fixtures`). 13 fictional people, one per designation, freshers to an 8-year senior, each with
   a truth file of every tool they used and the work they really did, in three tiers of input: minimal (employers,
   dates, project names and a few skills), incomplete (two lines per job, one detail per project) and detailed. The
   reviewer ticks a suggestion only when it is true of the person. The report measures suggestion precision, truth
   coverage, depth by level, grammar, wording, repeats, stack coherence, tools never used and invented numbers.
   Generation time is shown for information only and is in no quality figure; the slow-model guard (cancellation and
   resource safeguards) is unchanged.

Smaller fixes: an abbreviation beside its full name is listed once (`distinct_skills`), certifications get product
casing and exam-code hyphens (`certification_case`), degrees are written as degrees are (`degree_case`, also kept by
the education writer), PDF-wrapped lines are joined at intake (`normalize_facts`), a bracketed location is the place,
and a tech stack too long for the heading gets its own line (`latex.py`).

All of this applies to every model, local and cloud, because the checks run on the answers, not in the prompts alone.
No candidate data is changed: existing records and completed resumes are untouched, and the new checks apply to new
preparations and rebuilds.

## Verifying claims before publication

The first reviewer accepted nine unsupported tool mentions in six of the 39 development resumes. These included
AWS Glue twice, AWS CodePipeline, Groovy, DNS, GitLab, GitLab CI/CD, ASP.NET Core Web API and MVC.
The original examples are regression cases in tests/test_claims.py and tests/test_tool_evidence.py.

- Draft checks compare each product with individual evidence entries. A platform alone cannot establish a service.
- A review card starts with the person's own text. Suggested work is unticked. Each suggestion lists what it adds to
  this job or project. The server checks confirmations, including edits to suggested lines.
- An optional unconfirmed tool phrase can be dropped if the remaining line makes sense and passes the language checks.
  Otherwise the line needs review. A contribution described as assistance must remain assistance.
- Candidate-confirmed lines have separate provenance from statements supplied by the candidate.
- Skills suggested for review omit unstated version numbers. Product names such as Route 53 retain their digits.

## Benchmark procedure

Use quality_benchmark.py with --fixtures it_roles_unseen/applications --reviewer person for each checkout,
then use quality_report.py with the same fixtures and both output directories. The 52 fictional applications
cover 13 roles at four experience levels. The model sees the application. Only the simulated reviewer and report
can see the per-job and per-project answer key. The report distinguishes unsupported suggestions, missing review
disclosures and unsupported statements that made it into the output. A missing PDF is a build failure.

Compare the count of unsupported claims together with meaningful work and project lines, gaps for the person's
experience level, true tool coverage, wording, grammar and duplicates. Exclude elapsed time. Replaying saved
responses controls for model variation. Report those separately from fresh end-to-end generations. Once a case
has informed a fix, mark it as a regression case and reserve independent examples for the next check.

## Limitations

- The approved role-wide objective template and the slow-model guard remain in place.
- The local benchmark uses qwen2.5:7b. Cloud providers share the output checks but can produce different drafts.
- Rule-based checks can miss unfamiliar names and cannot verify that someone really performed a task.
  The reviewer must confirm each suggested line and any additional facts. The benchmark assumes truthful review.
- Existing records and completed PDFs stay intact. Rebuilding a resume applies the revised standards.
