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

## Results

RESULTS_PLACEHOLDER

## Remaining limitations

- **Career Objective unchanged, needs your decision.** AGENTS.md requires the approved role-wide template
  (`broad_objective_problems`), so the objective still reads the same for every candidate of a role ("I am a
  professional seeking a DevOps Engineer role focused on dependable infrastructure..."). Making it specific to the
  candidate's level and work conflicts with that rule; it was left as it is.
- **Only the local default model was benchmarked** (qwen2.5:7b, 39 runs before and 39 after). The cloud models were
  not run, to spend no free daily quota without approval. Every new check runs on the model's answers, not only in
  the prompts, so it applies to every local and cloud model the same way; how much each model gains is not measured.
- **The language checks are rules, not a grammar model.** They cover the defect classes of V1-V10 and the baseline
  (fragments, cut lines, verb forms, tenses, weak openings, padding, filler, generic endings, vague objects, repeated
  facts, mixed stacks) and are tested on each. An error of another kind can pass, and an unusual but correct line can
  be flagged; a flag never changes content, it only keeps the resume from being reported as verified, with the line
  and the reason named.
- **Existing records and finished resumes are untouched.** A resume rebuilt from an existing record is scored by
  the new standards, so one that showed 11/11 may now show what it lacks.
- **Suggestions are only as specific as the model.** The local 7B model writes some generic suggestions; the checks
  refuse the generic and repeated ones, so a project can get fewer than five, and occasionally none.
- **The simulated reviewer's tool list is narrower than the catalog.** At review time it knows the 244 named tools,
  so a suggestion naming a rarer catalog tool (HashiCorp Vault) can be ticked for a person who never used it, in both
  runs alike. The report judges every suggestion again with the whole catalog, which is the precision shown.
- **Preparation takes longer.** Project suggestions, stricter retries and the language check add model requests;
  the times are listed for information only. The slow-model guard and cancellation are unchanged.
- **Out of scope, still open:** after Continue on a slow model, `automation_jobs.py` overwrites the job's `ai_model`.
