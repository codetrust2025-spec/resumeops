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

## Unsupported claims: causes and fix

The first after-run of the redesign printed nine tools the fictional candidates never used (AWS Glue twice, AWS
CodePipeline, Groovy, DNS, GitLab, GitLab CI/CD, ASP.NET Core Web API and MVC, in six of 39 resumes). Every one was in
a suggested line that the simulated reviewer ticked. The judge was right each time; it has only become stricter since
(HTML5, CSS3, Selenium WebDriver and AWS Trusted Advisor are now names of their own). An audit of every way a line reaches
a resume, a second review by Codex on a parallel branch (pull request 178, whose commits this includes), and three sets
of 52 unseen people found these causes:

| # | Cause | Where | Fix |
|---|---|---|---|
| A | The review card never said which part of a suggested line was new, and the server accepted any ticked line | `automation_jobs.answer`, `automation.js` | `resume_bot/claims.py` lists what each line adds to that job or project: tools, numbers, ways of working (microservices, MVC, Agile) and leading others. The card shows it beside the line. A fact found nowhere in the candidate's details has its own unticked box, and the server prints nothing that was not confirmed by name |
| B | For an operator's upload, AI lines naming only listed tools were already in the box, so one "Continue" confirmed them | `_draft_question` | No AI line is pre-filled for any source. A review already waiting in the old form gets its AI lines moved out of the box |
| C | "Assisted with X" could be rewritten as "Built X": the wording rules treated both as neutral verbs | `polish.py`, `ai_sections.py` | `claims.overstates` refuses it in every writer, in the final language pass and in the watcher. "Assisted with" becomes "Supported" or "Contributed to" (`claims.plain_part`) |
| D | A ticked AI line was recorded as `verified_from_source` | `verified_request` | It is recorded as `candidate_confirmed`; only what the candidate's own lines say is verified from the source |
| E | "Stated" was read too loosely: the separate skills GitLab and CI/CD stated GitLab CI/CD, "15 files" stated 5, and a lower-case "groovy" was not seen as a tool | `claims.py`, `generate.tools_outside` | A fact is stated only whole and in one statement; a tool is found in any case unless its name is an everyday word (Render, Glue) |
| F | Three smaller gaps, shown by the first unseen people: a suggestion told a task they had *helped with* as their own work, "Lead" in a job title counted as having mentored others, and a later product or version was shown under its older name (Entity Framework Core as Entity Framework, .NET 8 as .NET) | `claims.py`, `generate.py` | A draft that takes over a helped-with task is refused, and any that is left asks to confirm "doing this yourself, not only helping". Leading others counts only from the candidate's own lines. The whole product and its version are named. A suggestion that tells the same work again in other words is refused (`generate.told_again`) |
| G | Found by comparing every candidate-written line with its printed version: a rewrite could add an action ("Designed the structure" -> "Designed and implemented the structure"), and the tense repair took a noun for a verb ("server setup and patching with Ansible" -> "and patched") | `ai_sections.additions`, `language.repair_line` | A second action the source never states is refused. An "-ing" word without an object, or after an opening such as "Automated", is left alone |
| H | Found by reading every AI line of the first complete run on the second set. Guiding others was recognised only by words such as "mentored", so "Reviewed junior developers' code" was printed unasked. The repair damaged correct English ("routing tables" -> "routed tables", "using .NET" -> "using.NET"), also in the candidate's own lines. "Sellers upload photos" became "Supported sellers in uploading photos" | `generate.LEADING`, `language.repair_line`, `ai_sections.additions` | Guiding, training or onboarding others and work on juniors' code is asked about by name. The repair changes a word only when it is surely a verb; it was checked on 10,758 real lines. A line may open with "Supported" only when its source says the candidate helped |

No category of suggestion was removed to get there. A ticked line whose tool is left unconfirmed is still printed without the tool when
it is complete without it ("Developed Jenkins pipelines ~~using Groovy~~ to automate testing"); otherwise the card asks to
confirm the fact or untick the line. Lines built only on the candidate's own tools are now offered first, and a job is
asked for again until it has its level's minimum of them, so a truthful candidate has enough to tick. For a project with a stated tech stack, a tool outside that stack is asked about even
when it is among the candidate's skills.

## Existing rules and tests this changes

Please review these: each replaces a rule rather than adding one.

- **AI lines are never pre-filled (stricter).** Seven tests that expected pre-filled lines now tick the suggestions and
  confirm their facts (`test_role_authority`, `test_experience_depth`, `test_role_drafts`, `test_resume_standards`,
  `test_employer_date_only_form`). An operator reviewing an upload now ticks each line instead of deleting wrong ones.
- **"Worked on a Flask API" may no longer become "Developed a Flask API" (stricter).** One recorded model answer that a
  test accepted is now refused, and its safe wording is accepted (`test_tailoring`).
- **A helped-with task cannot be claimed by editing it on the review card (stricter).** A line that turns "Helped set up
  EC2" into "Set up EC2" is refused there, also when typed. If the candidate did the work, correct the application's own
  details.
- **"Responsible for" is no longer a detail a rewrite must keep (looser).** "Was responsible for writing unit tests" can
  become "Wrote unit tests"; before, the watcher refused every such correction.
- **Fewer lines are required per job (looser).** The experience standard asked for 7 lines in the current job whatever
  the level. It now asks for 5 at senior, 4 at mid, 3 at junior and 2 at fresher level, one fewer for earlier jobs, but
  counts only lines of 8+ words. This is the rigid bullet-count target the redesign was asked to remove.
- **Complete but short drafts may fill a senior job to 5 lines, not 3 (looser).** They are still suggestions, printed
  only when ticked. The 12-word mark that separates a detailed draft from a thin one is unchanged.
- **Projects have no 4-5 point target.** Five tests of the old splitting and "functionality" repair in
  `test_project_contributions.py` are gone with the code they tested; eight tests of the new behaviour replace them.
- **Tests with new expected values**: line caps by level (`test_resume_standards`, `test_experience_depth`,
  `test_writing_quality`), filler lines no longer used as a fallback (`test_role_authority`, stricter), tense repaired
  before it is judged (`test_role_drafts`), 14 standards instead of 11 (`test_role_skill_catalog`).

## Results

Local `qwen2.5:7b`, fictional people only, "before" is the production code of 25 December (`1c296f8`). Time is in no
quality figure. The simulated person confirms only tools, numbers and leadership that are true of that very job or project; what
kind of task a line describes is taken as confirmed, as it is when a candidate ticks it.

### 52 unseen people (third set): 13 roles at fresher, junior, mid and senior level

Code `d2eb45b`, merged unchanged in pull request 179 (`9b245a6`).

**All people: 52**

| Measure | Before | After |
|---|---|---|
| PDFs built | 52 | 52 |
| Unsupported claims printed | 6 | 0 |
| False claims in suggestions | 177 | 129 |
| ... not named on the card | 177 | 2 |
| AI lines suggested | 156 | 219 |
| AI lines confirmed | 34 | 147 |
| Work lines printed | 115 | 169 |
| Project points printed | 15 | 71 |
| Jobs short for their level | 48 | 38 |
| Grammar problems | 3 | 2 |
| Wording problems | 24 | 0 |
| Repeated lines | 3 | 1 |
| Fragments | 5 | 2 |
| Invented numbers | 4 | 0 |
| Median share of their true tools shown | 78% | 80% |

Where a group got less: a person who already typed enough lines for their level is offered fewer AI lines (junior 47 -> 33,
detailed input 30 -> 25), so one detailed junior prints 3 work lines instead of 5. The two "not named" items were
read by hand and are counting artefacts. The card asked about "AWS Lambda" by name, while the judge also counts "AWS"; the line was
refused. "Configured Express.js middleware to handle user authentication ..." was taken for the payment routes that person had only
helped with, which is other work; the line was ticked and printed without JWT, the tool they had not used.

<details><summary>By how much they typed, and by experience level</summary>

**minimal (tier): 19**

| Measure | Before | After |
|---|---|---|
| PDFs built | 19 | 19 |
| Unsupported claims printed | 1 | 0 |
| False claims in suggestions | 70 | 63 |
| ... not named on the card | 70 | 0 |
| AI lines suggested | 66 | 113 |
| AI lines confirmed | 14 | 77 |
| Work lines printed | 14 | 43 |
| Project points printed | 0 | 34 |
| Jobs short for their level | 19 | 16 |
| Grammar problems | 0 | 0 |
| Wording problems | 0 | 0 |
| Repeated lines | 0 | 1 |
| Fragments | 0 | 0 |
| Invented numbers | 1 | 0 |
| Median share of their true tools shown | 72% | 72% |

**incomplete (tier): 18**

| Measure | Before | After |
|---|---|---|
| PDFs built | 18 | 18 |
| Unsupported claims printed | 3 | 0 |
| False claims in suggestions | 71 | 46 |
| ... not named on the card | 71 | 1 |
| AI lines suggested | 60 | 81 |
| AI lines confirmed | 15 | 55 |
| Work lines printed | 43 | 64 |
| Project points printed | 8 | 27 |
| Jobs short for their level | 15 | 8 |
| Grammar problems | 3 | 2 |
| Wording problems | 8 | 0 |
| Repeated lines | 3 | 0 |
| Fragments | 5 | 2 |
| Invented numbers | 1 | 0 |
| Median share of their true tools shown | 83% | 83% |

**detailed (tier): 15**

| Measure | Before | After |
|---|---|---|
| PDFs built | 15 | 15 |
| Unsupported claims printed | 2 | 0 |
| False claims in suggestions | 36 | 20 |
| ... not named on the card | 36 | 1 |
| AI lines suggested | 30 | 25 |
| AI lines confirmed | 5 | 15 |
| Work lines printed | 58 | 62 |
| Project points printed | 7 | 10 |
| Jobs short for their level | 14 | 14 |
| Grammar problems | 0 | 0 |
| Wording problems | 16 | 0 |
| Repeated lines | 0 | 0 |
| Fragments | 0 | 0 |
| Invented numbers | 2 | 0 |
| Median share of their true tools shown | 82% | 82% |

**fresher (level): 13**

| Measure | Before | After |
|---|---|---|
| PDFs built | 13 | 13 |
| Unsupported claims printed | 1 | 0 |
| False claims in suggestions | 0 | 5 |
| ... not named on the card | 0 | 0 |
| AI lines suggested | 0 | 62 |
| AI lines confirmed | 0 | 60 |
| Work lines printed | 0 | 0 |
| Project points printed | 15 | 71 |
| Jobs short for their level | 0 | 0 |
| Grammar problems | 2 | 1 |
| Wording problems | 6 | 0 |
| Repeated lines | 0 | 1 |
| Fragments | 2 | 1 |
| Invented numbers | 1 | 0 |
| Median share of their true tools shown | 78% | 80% |

**junior (level): 13**

| Measure | Before | After |
|---|---|---|
| PDFs built | 13 | 13 |
| Unsupported claims printed | 3 | 0 |
| False claims in suggestions | 46 | 18 |
| ... not named on the card | 46 | 1 |
| AI lines suggested | 47 | 33 |
| AI lines confirmed | 13 | 26 |
| Work lines printed | 33 | 46 |
| Project points printed | 0 | 0 |
| Jobs short for their level | 10 | 7 |
| Grammar problems | 0 | 0 |
| Wording problems | 12 | 0 |
| Repeated lines | 2 | 0 |
| Fragments | 0 | 0 |
| Invented numbers | 1 | 0 |
| Median share of their true tools shown | 78% | 82% |

**mid (level): 13**

| Measure | Before | After |
|---|---|---|
| PDFs built | 13 | 13 |
| Unsupported claims printed | 2 | 0 |
| False claims in suggestions | 33 | 19 |
| ... not named on the card | 33 | 0 |
| AI lines suggested | 27 | 27 |
| AI lines confirmed | 4 | 17 |
| Work lines printed | 34 | 47 |
| Project points printed | 0 | 0 |
| Jobs short for their level | 13 | 10 |
| Grammar problems | 0 | 1 |
| Wording problems | 4 | 0 |
| Repeated lines | 0 | 0 |
| Fragments | 2 | 1 |
| Invented numbers | 2 | 0 |
| Median share of their true tools shown | 82% | 82% |

**senior (level): 13**

| Measure | Before | After |
|---|---|---|
| PDFs built | 13 | 13 |
| Unsupported claims printed | 0 | 0 |
| False claims in suggestions | 98 | 87 |
| ... not named on the card | 98 | 1 |
| AI lines suggested | 82 | 97 |
| AI lines confirmed | 17 | 44 |
| Work lines printed | 48 | 76 |
| Project points printed | 0 | 0 |
| Jobs short for their level | 25 | 21 |
| Grammar problems | 1 | 0 |
| Wording problems | 2 | 0 |
| Repeated lines | 1 | 0 |
| Fragments | 1 | 0 |
| Invented numbers | 0 | 0 |
| Median share of their true tools shown | 72% | 72% |

</details>

<details><summary>Every person</summary>

| Person |Typed | Unsupported before / after | Work lines before / after | Project points before / after |
|---|---|---|---|---|
| android_developer_fresher | minimal | 0 / 0 | 0 / 0 | 0 / 5 |
| android_developer_junior | incomplete | 0 / 0 | 2 / 2 | 0 / 0 |
| android_developer_mid | detailed | 0 / 0 | 4 / 4 | 0 / 0 |
| android_developer_senior | incomplete | 0 / 0 | 5 / 5 | 0 / 0 |
| automation_tester_fresher | detailed | 0 / 0 | 0 / 0 | 3 / 4 |
| automation_tester_junior | incomplete | 0 / 0 | 2 / 5 | 0 / 0 |
| automation_tester_mid | minimal | 0 / 0 | 0 / 2 | 0 / 0 |
| automation_tester_senior | minimal | 0 / 0 | 2 / 5 | 0 / 0 |
| aws_cloud_engineer_fresher | incomplete | 0 / 0 | 0 / 0 | 1 / 4 |
| aws_cloud_engineer_junior | detailed | 0 / 0 | 5 / 3 | 0 / 0 |
| aws_cloud_engineer_mid | minimal | 0 / 0 | 1 / 1 | 0 / 0 |
| aws_cloud_engineer_senior | detailed | 0 / 0 | 6 / 6 | 0 / 0 |
| data_analyst_fresher | incomplete | 0 / 0 | 0 / 0 | 2 / 6 |
| data_analyst_junior | minimal | 0 / 0 | 2 / 5 | 0 / 0 |
| data_analyst_mid | detailed | 0 / 0 | 4 / 4 | 0 / 0 |
| data_analyst_senior | incomplete | 0 / 0 | 6 / 9 | 0 / 0 |
| data_engineer_fresher | minimal | 0 / 0 | 0 / 0 | 0 / 7 |
| data_engineer_junior | detailed | 0 / 0 | 3 / 3 | 0 / 0 |
| data_engineer_mid | incomplete | 0 / 0 | 2 / 5 | 0 / 0 |
| data_engineer_senior | minimal | 0 / 0 | 1 / 4 | 0 / 0 |
| data_scientist_fresher | incomplete | 0 / 0 | 0 / 0 | 1 / 4 |
| data_scientist_junior | detailed | 0 / 0 | 3 / 6 | 0 / 0 |
| data_scientist_mid | incomplete | 0 / 0 | 4 / 5 | 0 / 0 |
| data_scientist_senior | minimal | 0 / 0 | 1 / 4 | 0 / 0 |
| devops_engineer_fresher | minimal | 0 / 0 | 0 / 0 | 0 / 9 |
| devops_engineer_junior | minimal | 0 / 0 | 0 / 2 | 0 / 0 |
| devops_engineer_mid | detailed | 0 / 0 | 4 / 4 | 0 / 0 |
| devops_engineer_senior | incomplete | 0 / 0 | 4 / 6 | 0 / 0 |
| dotnet_developer_fresher | minimal | 0 / 0 | 0 / 0 | 0 / 6 |
| dotnet_developer_junior | incomplete | 1 / 0 | 5 / 5 | 0 / 0 |
| dotnet_developer_mid | detailed | 1 / 0 | 4 / 4 | 0 / 0 |
| dotnet_developer_senior | minimal | 0 / 0 | 1 / 4 | 0 / 0 |
| frontend_developer_fresher | incomplete | 0 / 0 | 0 / 0 | 1 / 3 |
| frontend_developer_junior | detailed | 0 / 0 | 3 / 3 | 0 / 0 |
| frontend_developer_mid | minimal | 0 / 0 | 1 / 3 | 0 / 0 |
| frontend_developer_senior | incomplete | 0 / 0 | 3 / 8 | 0 / 0 |
| full_stack_developer_fresher | minimal | 0 / 0 | 0 / 0 | 0 / 7 |
| full_stack_developer_junior | minimal | 0 / 0 | 1 / 3 | 0 / 0 |
| full_stack_developer_mid | incomplete | 0 / 0 | 2 / 5 | 0 / 0 |
| full_stack_developer_senior | detailed | 0 / 0 | 7 / 8 | 0 / 0 |
| java_backend_developer_fresher | incomplete | 1 / 0 | 0 / 0 | 1 / 5 |
| java_backend_developer_junior | minimal | 1 / 0 | 2 / 2 | 0 / 0 |
| java_backend_developer_mid | detailed | 1 / 0 | 4 / 4 | 0 / 0 |
| java_backend_developer_senior | incomplete | 0 / 0 | 4 / 4 | 0 / 0 |
| mern_stack_developer_fresher | detailed | 0 / 0 | 0 / 0 | 4 / 6 |
| mern_stack_developer_junior | incomplete | 1 / 0 | 4 / 5 | 0 / 0 |
| mern_stack_developer_mid | minimal | 0 / 0 | 0 / 2 | 0 / 0 |
| mern_stack_developer_senior | detailed | 0 / 0 | 7 / 9 | 0 / 0 |
| python_backend_developer_fresher | incomplete | 0 / 0 | 0 / 0 | 2 / 5 |
| python_backend_developer_junior | minimal | 0 / 0 | 1 / 2 | 0 / 0 |
| python_backend_developer_mid | detailed | 0 / 0 | 4 / 4 | 0 / 0 |
| python_backend_developer_senior | minimal | 0 / 0 | 1 / 4 | 0 / 0 |

</details>

### The six resumes that had the nine flagged tools

Same final code. The flagged tools were AWS Glue (twice), AWS CodePipeline, Groovy, DNS, GitLab, GitLab CI/CD, ASP.NET Core Web
API and MVC.

| Resume | Tools never used | True suggestions | Work lines | Project points | Invented numbers |
|---|---|---|---|---|---|
| data_engineer_experienced, minimal | none | 5 of 8 | 6 | 0 | 0 |
| devops_experienced, minimal | none | 8 of 8 | 8 | 0 | 0 |
| dotnet_experienced, minimal | none | 4 of 5 | 5 | 0 | 0 |
| data_engineer_experienced, incomplete | none | 6 of 8 | 10 | 0 | 0 |
| devops_experienced, incomplete | none | 8 of 8 | 12 | 0 | 0 |
| fullstack_fresher, incomplete | none | 6 of 6 | 0 | 8 | 0 |

### Second set: its first complete run, code `0ddef6c`

Scored with the final, stricter judge. It found the defects of row H.

**All people: 52**

| Measure | Before | After |
|---|---|---|
| PDFs built | 52 | 52 |
| Unsupported claims printed | 18 | 1 |
| False claims in suggestions | 172 | 142 |
| ... not named on the card | 172 | 2 |
| AI lines suggested | 161 | 218 |
| AI lines confirmed | 36 | 147 |
| Work lines printed | 102 | 153 |
| Project points printed | 21 | 75 |
| Jobs short for their level | 46 | 34 |
| Grammar problems | 2 | 0 |
| Wording problems | 22 | 0 |
| Repeated lines | 3 | 2 |
| Fragments | 3 | 2 |
| Invented numbers | 2 | 0 |
| Median share of their true tools shown | 77% | 77% |

### Development set: 13 designations at three levels of input

The set on which the nine flags were found. An earlier build of this branch (`3da2c19`), before rows F to H.

| Over 13 resumes per tier | minimal before | minimal after | incomplete before | incomplete after | detailed before | detailed after |
|---|---|---|---|---|---|---|
| Resumes built | 13 | 13 | 13 | 13 | 13 | 13 |
| Lines the AI suggested | 37 | 81 | 42 | 76 | 3 | 3 |
| of them true of the person | 28 | 73 | 30 | 72 | 3 | 2 |
| Work lines printed | 28 | 40 | 51 | 55 | 68 | 65 |
| Project points printed | 0 | 36 | 23 | 51 | 46 | 40 |
| Jobs short for their level | 10 | 1 | 1 | 0 | 0 | 0 |
| Grammar defects | 0 | 0 | 2 | 0 | 1 | 0 |
| Filler or vague wording | 2 | 1 | 13 | 0 | 4 | 1 |
| Repeated facts | 0 | 4 | 4 | 7 | 1 | 1 |
| Fragments | 0 | 0 | 0 | 0 | 0 | 0 |
| Two tools for one purpose | 0 | 0 | 0 | 0 | 0 | 0 |
| Tools the person never used | 0 | 0 | 1 | 0 | 0 | 0 |
| Invented numbers | 0 | 0 | 0 | 0 | 0 | 0 |
| Median truth coverage | 70% | 72% | 82% | 82% | 83% | 83% |
| Median time, information only | 42 s | 98 s | 39 s | 115 s | 31 s | 70 s |

<details><summary>Minimal input, every designation</summary>

| Designation | Version | Suggested lines | True suggestions | Work lines | Project points | Thin jobs | Grammar | Wording | Repeats | Fragments | Two tools, one job | Tools never used | Invented numbers | Truth coverage % | Time (s) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| android_fresher | before | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 89 | 22.5 |
|  | after | 6 | 5 | 0 | 5 | 0 | 0 | 1 | 1 | 0 | 0 | 0 | 0 | 83 | 76.1 |
| automation_tester_experienced | before | 3 | 3 | 3 | 0 | 1 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 82 | 50.5 |
|  | after | 4 | 4 | 4 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 82 | 78.7 |
| aws_cloud_fresher | before | 3 | 3 | 3 | 0 | 1 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 96 | 32.5 |
|  | after | 6 | 5 | 3 | 3 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 92 | 71.5 |
| data_analyst_fresher | before | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 87 | 9.1 |
|  | after | 7 | 7 | 0 | 7 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 87 | 26.4 |
| data_engineer_experienced | before | 7 | 4 | 4 | 0 | 2 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 72 | 68.2 |
|  | after | 8 | 6 | 8 | 0 | 0 | 0 | 0 | 1 | 0 | 0 | 0 | 0 | 72 | 149.5 |
| data_scientist_experienced | before | 5 | 2 | 2 | 0 | 1 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 60 | 48.0 |
|  | after | 7 | 7 | 3 | 4 | 0 | 0 | 0 | 1 | 0 | 0 | 0 | 0 | 60 | 136.4 |
| devops_experienced | before | 6 | 5 | 5 | 0 | 2 | 0 | 1 | 0 | 0 | 0 | 0 | 0 | 68 | 93.1 |
|  | after | 10 | 7 | 7 | 0 | 1 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 68 | 134.2 |
| dotnet_experienced | before | 4 | 3 | 3 | 0 | 1 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 68 | 51.7 |
|  | after | 5 | 5 | 5 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 73 | 137.0 |
| frontend_experienced | before | 3 | 2 | 2 | 0 | 1 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 55 | 41.8 |
|  | after | 7 | 6 | 3 | 3 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 55 | 115.9 |
| fullstack_fresher | before | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 62 | 11.4 |
|  | after | 6 | 6 | 0 | 6 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 62 | 66.2 |
| java_backend_experienced | before | 3 | 3 | 3 | 0 | 1 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 70 | 49.5 |
|  | after | 4 | 4 | 4 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 74 | 91.1 |
| mern_fresher | before | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 69 | 9.8 |
|  | after | 5 | 5 | 0 | 5 | 0 | 0 | 0 | 1 | 0 | 0 | 0 | 0 | 69 | 152.8 |
| python_backend_fresher | before | 3 | 3 | 3 | 0 | 0 | 0 | 1 | 0 | 0 | 0 | 0 | 0 | 81 | 38.0 |
|  | after | 6 | 6 | 3 | 3 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 69 | 98.1 |

</details>

<details><summary>Incomplete input, every designation</summary>

| Designation | Version | Suggested lines | True suggestions | Work lines | Project points | Thin jobs | Grammar | Wording | Repeats | Fragments | Two tools, one job | Tools never used | Invented numbers | Truth coverage % | Time (s) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| android_fresher | before | 0 | 0 | 0 | 3 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 83 | 14.5 |
|  | after | 6 | 6 | 0 | 8 | 0 | 0 | 0 | 2 | 0 | 0 | 0 | 0 | 83 | 56.6 |
| automation_tester_experienced | before | 6 | 4 | 6 | 0 | 0 | 0 | 1 | 1 | 0 | 0 | 0 | 0 | 82 | 36.0 |
|  | after | 3 | 2 | 5 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 82 | 198.1 |
| aws_cloud_fresher | before | 4 | 3 | 5 | 1 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 88 | 39.0 |
|  | after | 6 | 6 | 5 | 4 | 0 | 0 | 0 | 1 | 0 | 0 | 0 | 0 | 88 | 219.1 |
| data_analyst_fresher | before | 0 | 0 | 0 | 5 | 0 | 0 | 1 | 1 | 0 | 0 | 0 | 0 | 87 | 15.4 |
|  | after | 9 | 9 | 0 | 11 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 87 | 54.8 |
| data_engineer_experienced | before | 11 | 8 | 12 | 0 | 0 | 1 | 1 | 1 | 0 | 0 | 1 | 0 | 83 | 77.4 |
|  | after | 7 | 6 | 10 | 0 | 0 | 0 | 0 | 1 | 0 | 0 | 0 | 0 | 79 | 297.9 |
| data_scientist_experienced | before | 3 | 2 | 4 | 2 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 70 | 312.3 |
|  | after | 8 | 7 | 5 | 5 | 0 | 0 | 0 | 1 | 0 | 0 | 0 | 0 | 70 | 137.6 |
| devops_experienced | before | 6 | 4 | 7 | 0 | 1 | 1 | 1 | 0 | 0 | 0 | 0 | 0 | 68 | 119.1 |
|  | after | 8 | 8 | 12 | 0 | 0 | 0 | 0 | 1 | 0 | 0 | 0 | 0 | 71 | 228.8 |
| dotnet_experienced | before | 3 | 3 | 5 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 77 | 185.1 |
|  | after | 4 | 4 | 6 | 0 | 0 | 0 | 0 | 1 | 0 | 0 | 0 | 0 | 82 | 120.4 |
| frontend_experienced | before | 3 | 1 | 3 | 2 | 0 | 0 | 0 | 1 | 0 | 0 | 0 | 0 | 65 | 33.2 |
|  | after | 6 | 5 | 4 | 4 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 75 | 92.2 |
| fullstack_fresher | before | 0 | 0 | 0 | 4 | 0 | 0 | 3 | 0 | 0 | 0 | 0 | 0 | 62 | 12.0 |
|  | after | 7 | 7 | 0 | 9 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 62 | 37.6 |
| java_backend_experienced | before | 3 | 3 | 5 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 83 | 55.1 |
|  | after | 4 | 4 | 6 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 83 | 115.0 |
| mern_fresher | before | 0 | 0 | 0 | 3 | 0 | 0 | 2 | 0 | 0 | 0 | 0 | 0 | 75 | 10.4 |
|  | after | 5 | 5 | 0 | 6 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 75 | 47.0 |
| python_backend_fresher | before | 3 | 2 | 4 | 3 | 0 | 0 | 4 | 0 | 0 | 0 | 0 | 0 | 88 | 55.2 |
|  | after | 3 | 3 | 2 | 4 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 88 | 90.3 |

</details>

<details><summary>Detailed input, every designation</summary>

| Designation | Version | Suggested lines | True suggestions | Work lines | Project points | Thin jobs | Grammar | Wording | Repeats | Fragments | Two tools, one job | Tools never used | Invented numbers | Truth coverage % | Time (s) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| android_fresher | before | 0 | 0 | 0 | 8 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 83 | 9.6 |
|  | after | 0 | 0 | 0 | 8 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 83 | 70.7 |
| automation_tester_experienced | before | 0 | 0 | 7 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 73 | 31.3 |
|  | after | 0 | 0 | 7 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 73 | 53.7 |
| aws_cloud_fresher | before | 0 | 0 | 6 | 3 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 72 | 25.6 |
|  | after | 0 | 0 | 6 | 3 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 72 | 38.8 |
| data_analyst_fresher | before | 0 | 0 | 0 | 8 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 93 | 18.8 |
|  | after | 0 | 0 | 0 | 7 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 93 | 25.0 |
| data_engineer_experienced | before | 3 | 3 | 14 | 0 | 0 | 0 | 1 | 0 | 0 | 0 | 0 | 0 | 72 | 68.3 |
|  | after | 0 | 0 | 11 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 72 | 75.1 |
| data_scientist_experienced | before | 0 | 0 | 5 | 5 | 0 | 0 | 1 | 0 | 0 | 0 | 0 | 0 | 80 | 15.8 |
|  | after | 0 | 0 | 5 | 3 | 0 | 0 | 1 | 0 | 0 | 0 | 0 | 0 | 80 | 71.4 |
| devops_experienced | before | 0 | 0 | 11 | 0 | 0 | 1 | 0 | 0 | 0 | 0 | 0 | 0 | 74 | 45.8 |
|  | after | 0 | 0 | 11 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 74 | 106.1 |
| dotnet_experienced | before | 0 | 0 | 8 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 82 | 36.4 |
|  | after | 0 | 0 | 8 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 82 | 101.7 |
| frontend_experienced | before | 0 | 0 | 5 | 4 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 85 | 41.5 |
|  | after | 0 | 0 | 5 | 3 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 85 | 39.2 |
| fullstack_fresher | before | 0 | 0 | 0 | 8 | 0 | 0 | 0 | 1 | 0 | 0 | 0 | 0 | 88 | 90.2 |
|  | after | 3 | 2 | 0 | 8 | 0 | 0 | 0 | 1 | 0 | 0 | 0 | 0 | 88 | 19.3 |
| java_backend_experienced | before | 0 | 0 | 8 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 83 | 57.9 |
|  | after | 0 | 0 | 8 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 83 | 111.9 |
| mern_fresher | before | 0 | 0 | 0 | 5 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 88 | 8.9 |
|  | after | 0 | 0 | 0 | 5 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 88 | 69.8 |
| python_backend_fresher | before | 0 | 0 | 4 | 5 | 0 | 0 | 2 | 0 | 0 | 0 | 0 | 0 | 94 | 28.3 |
|  | after | 0 | 0 | 4 | 3 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 94 | 64.6 |

</details>

## Remaining limitations

- **Career Objective unchanged, needs your decision.** AGENTS.md requires the approved role-wide template
  (`broad_objective_problems`), so the objective still reads the same for every candidate of a role ("I am a
  professional seeking a DevOps Engineer role focused on dependable infrastructure..."). Making it specific to the
  candidate's level and work conflicts with that rule; it was left as it is.
- **Only the local default model was benchmarked** (qwen2.5:7b). The cloud models were
  not run, to spend no free daily quota without approval. Every new check runs on the model's answers, not only in
  the prompts, so it applies to every local and cloud model the same way; how much each model gains is not measured.
- **A suggestion can be technically loose without naming a wrong tool** ("Created APIs using PySpark"). The candidate reads
  and ticks each line.
- **The language checks are rules, not a grammar model.** They cover the defect classes of V1-V10 and the baseline
  (fragments, cut lines, verb forms, tenses, weak openings, padding, filler, generic endings, vague objects, repeated
  facts, mixed stacks) and are tested on each. An error of another kind can pass, and an unusual but correct line can
  be flagged. A flagged line goes back to the model for a correction (12 requests per resume at most), kept only if
  it adds no fact and leaves fewer problems; whatever is still flagged stays as written, and the resume is not
  reported as verified, with the line and the reason named.
- **Existing records and finished resumes are untouched.** A resume rebuilt from an existing record is scored by
  the new standards, so one that showed 11/11 may now show what it lacks.
- **Suggestions are only as specific as the model.** The local 7B model writes some generic suggestions; the checks
  refuse the generic and repeated ones, so a project can get fewer than five, and occasionally none.
- **A candidate can still confirm something false.** The card names every fact a line adds and asks for the ones their
  details never state, but it cannot know the truth. The benchmark's reviewers answer honestly.
- **What counts as a fact is a tool, a product name, a number, a way of working or leading others.** The rest of a line
  (the kind of task, the team it was for) is visible in the line and confirmed by ticking it. A product written in
  lower case that the catalog does not know would not be named.
- **Only the third unseen set is unseen.** The 13 people and the first two sets of 52 each showed defects that were then
  fixed, so they are development sets now. The second set's first complete run printed one claim its counters missed (row H).
  The third set was written and committed before any run on it, and no product code changed after its results were read. Its
  author knew the code, so it includes the kinds of wording that had failed before.
- **Every AI line of the third set was also read by hand.** One line is a matter of judgement: "Reviewed and provided feedback on
  team members' designs and code" (a Solution Architect with 13 years). Reviewing colleagues' work is not counted as leading
  others, so the card shows it as an ordinary suggestion.
- **Small wording flaws seen in the third set, not fixed here:** "Report charts in Matplotlib" became "Reported charts in
  Matplotlib"; "Assisted with load failures" became "Supported load failures"; "Assist with server moves" kept its present tense;
  senior suggestions often share phrases such as "Set up monitoring and incident follow-up".
- **The simulated person and the report share one judge** (`claim_judge.py`), so a tool that judge does not know would be
  missed by both. ResumeOps' own catalogue is a second check on what is printed. "Not named on the card" does not depend on the person ticking honestly: it counts every false claim of
  every suggestion that the card failed to point out.
- **Preparation takes longer.** Project suggestions, stricter retries and the language check add model requests;
  the times are listed for information only. The slow-model guard and cancellation are unchanged.
- **Out of scope, still open:** after Continue on a slow model, `automation_jobs.py` overwrites the job's `ai_model`.
