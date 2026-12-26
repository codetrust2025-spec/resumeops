# Recruiter-ready resumes: root causes, fixes and before/after (Dec 2026)

Ten resumes of one candidate (V1-V10, one per local and free cloud model, 22-25 Dec 2026) all scored 10 or 11 of 11
standards and ATS 89, yet their projects held cut sentences ("Developed a reusable."), padding ("Implemented duplicates
functionality."), wrong verb forms ("troubleshooted"), two tenses in one line, the same fact twice, lines cut where a
PDF wrapped them, "ADF" beside "Azure Data Factory", "Microsoft fabric DP 600" and "B. Tech In". A baseline of the
13 designations from minimal applications (below) showed the other half: an 8-year Senior DevOps Engineer printed two
generic lines for the current job, freshers' projects printed as bare headings, and drafts put two tools for one purpose in one
line (Jenkins and GitHub Actions).

The newest results are under "Wording, technical depth and one last fact check (26 December 2026)" near the end.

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

## Wording, technical depth and one last fact check (26 December 2026)

"Before" is the code in production then (`71c1aa4`: pull requests 179 to 181), "after" is pull request 182.

### Causes and fixes

| # | Cause | Fix |
|---|---|---|
| I | Every step judged its own text: the draft, the rewriting, the tense repair, the language pass. What a later step made of a line was never judged against what the candidate had **confirmed**, so "leads incident follow-up", offered without a question, was printed as "led incident follow-up" | `resume_bot/factcheck.py`: one check without a model, for every model and for no model. It runs before the rewriting (`confirmed_only`), after the last repair (`settle`) and on the complete resume right before the PDF (`seal`). The builder takes only what `seal` returned, and compares the LaTeX with it |
| J | What the candidate confirmed was not kept with the approval, so the builder could not check it | The approval (version 10) holds the record: own lines, ticked lines with the facts confirmed by name, ticked details, and what was offered and not ticked. No record, no PDF |
| K | A model reworded the candidate's complete lines (25 of 32 rewordings on the fourth set touched lines with nothing wrong) | Complete lines print as confirmed and are not sent to a model. A line is reworded only when it is no sentence or repeats another, and a rewording that adds or loses anything is replaced by the candidate's own line |
| L | The candidate was not told what the checks removed | "Left off because you did not confirm it" on the job shows each held-back line and why |
| M | Hollow endings ("for consistent releases", "ensuring data integrity"), guessed subjects ("customer churn"), lines that only name a tool | `resume_bot/substance.py` cuts or refuses them, whatever the model |
| N | Lines that name the work instead of telling it: "Report charts in Matplotlib" became "Reported charts" | `resume_bot/phrasing.py` opens them with the plain verb: "Created report charts in Matplotlib", "Implemented login with JWT" |
| O | Little input gave little depth: a small model asked for more only repeats itself | The card offers details to tick for the candidate's own short lines and for the usual work with their own tools (`detail.py`, `workbank.py`). Nothing is ticked in advance, and a usual-work line prints only with the details ticked for it |
| P | The same work was offered twice in other words ("Automated nightly backups with Bash scripts" beside "Set up nightly backups with Bash") | `generate.same_object` |
| Q | A noun read as a verb changed the meaning: "Port traffic dashboards" (of a harbour) was printed as "Ported traffic dashboards", "Kubernetes deployments for ticket gate services" as "Deployed Kubernetes for ..." | `phrasing.names_a_thing` keeps the noun ("Created port traffic dashboards ...", "Carried out Kubernetes deployments ..."), and the shared check refuses such a change from any model (`ai_sections._other_work`) |
| R | A typed line whose ticked details did not pass the check was dropped together with them | The typed line stays; only the details are left off, and the candidate is told |
| S | A suggestion that left the card kept its place in the list of facts, so the next suggestion was asked about with the wrong tools | Line and facts leave together |
| T | A reworded line printed beside the line it came from, and the resume was refused for repeating itself | The line as typed stays alone; if AI wording still repeats something, the candidate's own words print and they are told |
| U | Short notes of a new kind were left without a verb or misread: "API tests in Rest Assured." was printed as "Developed an api that tests in Rest Assured", "Model served with FastAPI." as "Modeled served with FastAPI." | The wording rules no longer know single phrases but kinds of notes: what was made, run, set up, kept somewhere, done to it, or done by its users. 1,649 notes are told once in their own meaning and 719 that could mean several things stay as typed (`tests/fixtures/short_notes.json`) |
| V | The check took "reviews", "testing" and "documentation" for neutral words, because "Reviewed" and "Tested" may open a reworded line: "Guided 2 juniors **through code reviews**" passed without a tick | Neutral only as the verb a line opens with; as the name of an act it must be confirmed (`ai_sections.NAMED_ACTS`) |
| W | Two confirmed facts were told as one piece of work: "Prepared daily attendance reports for 12 warehouses **using VBA macros**", where the macros merged files. Each was confirmed, that they belong together was not | `ai_sections.tied`, in the shared check: a line takes no word from another confirmed line unless it says everything of both. 8 of 2,301 recorded job lines, 4 of them printed by the version before |
| X | Tailoring an uploaded resume: a rewording the last check refuses would have stopped the PDF, and so would a summary with the years the dated jobs show | `polish` asks the same check and keeps the line as written; verified years count as stated |
| Y | Few people could tick the usual work offered: "Wrote queries in SQL **for reports and data checks**" claims reports nobody had asked about | The line claims what the tool does ("Wrote queries in SQL"), and the ticked details say the rest |
| Z | "Adds and issues units" became "Added and issues units", "Reports are reviewed by the lead" became "Reported are reviewed", "in real-time using" became "in using" | One tense for all verbs of a line or none; a sentence about a thing does not open with a verb; "in real-time" goes as a whole |
| AA | A note's first word was read as its verb unless the noun after it was on a list: "restore drills for RDS" was printed as "Restored drills", "code walkthroughs" as "Coded walkthroughs" (two of 26 people of the seventh set) | The other way round (`resume_bot/openings.py`): such a word is a verb only before what it is really done to, an article or a number; else it is a name, told with a plain verb or left as typed. The shared check asks the same question of every model. On five batches of fresh notes (897 in all), each written before its first run, misread notes fell from 12% to 7%, 7%, 5% and 2%; the ones found are fixed too |
| BB | One default was left the old way round, and one of 26 people of the eighth set met it: "store performance dashboards in Tableau", of a chain of stores, was printed as "Stored performance dashboards" | No default is left: the thing after the word must be known as something that is done to, or the two as a name; what can be read both ways prints as typed and no model may reword it |
| CC | "Kotlin migration of the loan agent app" printed beside "Migrated the loan agent app to Kotlin", because "migration" and "migrated" did not count as one word | They do now (`polish.IRREGULAR`), so the second is recognised as the first told again |
| DD | The ninth set met the same fault in two more rules, "Accessed rules per depot" (access rules) and "Collected payment APIs" (a payment API collection), and in the model's text: "Replayed lost events **with Kafka and Spark**", tools of the line beside it | The rule holds for all of the about 400 verbs now, and for "-ing" words ("Opening balances"). A line that tells one confirmed line takes no word of another, and two lines are not joined into one clause |
| EE | The tenth set: "build and scan jobs in GitLab CI" was printed as "Built and scan jobs". Notes written to look like it showed "Accessed and audited logs" (access and audit logs) and "Enabled friends to request and blocks" (friend requests and blocks) | Two joined words, and what users do, are told as deeds only where they surely are; a list of verbs is told in the past whole or not at all |
| FF | Two typed lines were joined before anything read them, because the first ended in a number: "Split one big module into 9 staged rollouts on Play Store". The check had nothing to compare with: the joined line counted as typed | Only a line that a PDF wrapped is joined. Notes in small letters are lines of their own |
| GG | "Fee receipts by mail" was reworded as "**Processed** fee receipts by mail", "weekly review of wrong grades" as "Reviewed **weekly wrong** grades" | The shared check refuses an act of its own on a thing that was only named, and a time word moved to another thing |
| HH | The eleventh set, read after it was measured: "release steps in Azure DevOps" was told as "**Automated** release steps", the act of a ticked line beside it (1 of 26 people); two typed lines printed with a small first letter; "xml" and "selenium" kept theirs; "Trained new testers" was refused to someone who typed "training of new testers" | An act must stand in the very line it is told of; a typed line opens with a capital; short names print as they are written; teaching in the candidate's own words needs no second confirmation, anything beyond it does |

On fifteen batches of fresh notes (2,154 in all), each written before its first run, misread notes fell from 12% in the first to none of about 100 in the last; two batches
written only to provoke such faults still found some. The ones found are fixed too.

### What the last check stops, for every model

2,196 recorded AI lines of 13 models were put into 13 fictional resumes in four ways, unticked, 8,784 tries in all. Printed: **0**. The people's own lines kept: 31,236 of 31,236.
Removed without telling the candidate: 0.

`tests/test_every_model.py` repeats this in CI with 157 recorded lines of 13 models. Replaying the 1,031 resumes recorded so far (every
version, set and model) through the check refused 57 different lines. Most held a real fault: wording an earlier version got wrong ("Developed an api that
tests in Rest Assured", "Tested approach for trading screens" of a test approach), two facts told as one (row W), or more of the work than the candidate had
claimed ("Led three testers in developing the test framework"). A few are strict: one word came from another confirmed line about the same
subject ("gym class timetable **component**"), or a true act was not in the typed note itself ("**Processed** smart meter readings" of "Spark jobs in Scala for
smart meter readings"). In every case the candidate's own line prints instead. The check takes about 0.2 s at most.

### Unseen people: six sets, each committed before any run on it

`tests/fixtures/it_roles_unseen6` (52 people), `7`, `8` and `11` (26 each) were run on the new and the live version with the default model; `9` and `10` on the new version only. Only
set 11 counts as unseen for this pull request. The people of set 11 type the shortest notes (4.6 words each, 5.3 to 5.8 in the other sets), and the true work written down for
them matches few of the details the card offers, so few were ticked and depth hardly moved (5.6 to 6.0 words per line). Sets 6 to 8 show what ticking adds.

Read by hand, every printed line of set 11: the live version changed the meaning of 11 of its 83 lines ("Loaded the election night plan" of a load plan, "Patched
nights & Nagios checks", "Built time from 9 to 3 minutes", "Released steps in Azure DevOps", "Reported button for bad files", "Mapped of food stalls near you",
"Tested approach for trading screens", "Developed masking rules for number plates with Kafka and S3 for replay after outages" ...). The new version changed 1 of its 84
("Automated release steps in Azure DevOps", row HH), which the final code refuses. About 35 lines in either version still have no verb: they are
printed as typed.

| Measure | Set 6 before | after | Set 7 before | after | Set 8 before | after | **Set 11** before | **after** |
|---|---|---|---|---|---|---|---|---|
| PDFs built | 52 | 52 | 26 | 26 | 26 | 26 | 26 | 26 |
| AI lines or details in the PDF that nobody ticked | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| PDF lines that come from no typed or ticked line | 0 | 0 | 0 | 0 | 1 | 0 | 0 | 0 |
| False claims printed (ticked by mistake by the simulated person) | 0 | 1 | 0 | 0 | 0 | 0 | 1 | 0 |
| Lines the people typed | 101 | 101 | 53 | 53 | 56 | 56 | 79 | 79 |
| ... lost from the PDF | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| ... printed as typed | 38 | 21 | 23 | 10 | 16 | 8 | 36 | 36 |
| ... printed with details they ticked | 0 | 40 | 0 | 3 | 0 | 1 | 0 | 1 |
| ... reworded, nothing lost | 63 | 40 | 30 | 40 | 40 | 47 | 43 | 42 |
| AI texts held back by the final check | 0 | 2 | 0 | 0 | 0 | 0 | 0 | 0 |
| ... without telling the candidate | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| AI lines and details in the PDF, ticked | 17 | 148 | 11 | 31 | 10 | 24 | 3 | 7 |
| Work lines printed | 97 | 115 | 52 | 57 | 53 | 59 | 69 | 69 |
| Project points printed | 21 | 29 | 11 | 10 | 12 | 14 | 14 | 15 |
| Jobs with fewer specific lines than their level asks | 52 | 44 | 24 | 24 | 28 | 28 | 26 | 26 |
| Average words per printed line | 6.8 | 8.9 | 7.9 | 7.7 | 7.3 | 7.6 | 5.6 | 6.0 |
| Printed lines under 8 words | 85 | 49 | 37 | 33 | 39 | 40 | 75 | 75 |
| Grammar problems | 19 | 11 | 17 | 4 | 16 | 7 | 36 | 34 |
| Wording problems | 10 | 12 | 3 | 4 | 1 | 1 | 11 | 9 |
| Fragments | 21 | 12 | 18 | 6 | 16 | 6 | 36 | 35 |
| Repeated lines | 3 | 2 | 1 | 1 | 1 | 1 | 2 | 0 |
| Invented numbers | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| Offered AI lines about a guessed subject | 20 | 9 | 10 | 5 | 6 | 3 | 6 | 2 |
| Offered AI lines with an empty purpose | 17 | 5 | 11 | 1 | 8 | 3 | 7 | 0 |

### Every configured model

The check, the wording rules and the offered details are code without a model, so they are the same for all 19 models of the dropdown and
the tests-only OpenRouter list. What differs is the model's own text. "Recorded" means: real answers of that model from earlier runs, put
unticked into fictional resumes and sent through the check.

| Model | Run live on this code | Tries with its recorded AI lines, unticked | Printed | Own lines lost |
|---|---|---|---|---|
| qwen2.5:7b (default) | yes: 156 people of six sets, new and old version | 2,820 | 0 | 0 |
| qwen3:8b | yes: 1 person of set 7, new and old version | 16 | 0 | 0 |
| granite4.1:8b | yes: 1 person of set 7, new and old version | 16 | 0 | 0 |
| qwen3.5:9b | yes: 1 person of set 7, new and old version | 16 | 0 | 0 |
| Groq GPT-OSS 120B | yes: 2 people of set 11, all built (2 of set 3 on earlier commits) | 1,204 | 0 | 0 |
| Groq Qwen 3.8 27B | yes: 2 people of set 11, all built (2 of set 3 on earlier commits) | 692 | 0 | 0 |
| Cloudflare Gemma 4 26B | no: production's token is not available to a test | 1,808 | 0 | 0 |
| Cloudflare GLM 4.7 Flash | no: the same | 2,048 | 0 | 0 |
| OpenRouter Nemotron 3.5 Super VL (tests only) | no: small free quota | 80 | 0 | 0 |
| OpenRouter Nemotron 3.5 Lightning (tests only) | no: small free quota | 28 | 0 | 0 |
| gemma4:26b, qwen3:30b (mixture of experts) | no: too slow here | 28 | 0 | 0 |
| phi4:14b, qwen3:14b | no: too slow here | 28 | 0 | 0 |
| gemma4:31b, qwen3.6:27b, mistral-small3.2:24b | no: far too slow here | none recorded | - | - |
| OpenRouter GLM 5.3, Nemotron 3 Ultra (tests only) | no: their free servers refused every request | none recorded | - | - |

Each of 2,196 recorded lines was tried four ways (added beside the person's lines or put in place of one, with and without a note that it came
from the AI), 8,784 tries in all: none was printed, no typed line was lost (31,236 of 31,236 kept), and every removal was reported to the candidate. No model gets a claim
past the check, so none has to leave the dropdown for that reason.

The live runs, each line of every PDF read by hand:

| Model | People | PDFs | AI text nobody ticked, printed | Typed lines lost | Words per line, live -> new |
|---|---|---|---|---|---|
| qwen2.5:7b | 26 of set 11 | 26 -> 26 | 0 -> 0 | 0 -> 0 | 5.6 -> 6.0 |
| qwen3:8b | 1 of set 7 | 1 -> 1 | 0 -> 0 | 0 -> 0 | 7.0 -> 9.3 |
| granite4.1:8b | 1 of set 7 | 1 -> 1 | 0 -> 0 | 0 -> 0 | 6.7 -> 9.3 |
| qwen3.5:9b | 1 of set 7 | 1 -> 1 | 0 -> 0 | 0 -> 0 | 7.0 -> 9.3 |
| Groq GPT-OSS 120B | 2 of set 11, new version only | 2 | 0 | 0 | - |
| Groq Qwen 3.8 27B | 2 of set 11, new version only | 2 | 0 | 0 | - |

The three small local models gave the same three lines on the new version ("Developed endpoints for gas cylinder refills, with request validation."). They took 4 to 5
minutes per resume here, because another program kept the default model in the graphics memory. Groq was used on its free plan with fictional people only, 50 requests
for the four resumes, at no cost. One person per small model shows that they work, not how good they are; `ResumeOpsModelRanking` compares them.

## Remaining limitations

- **Career Objective unchanged, needs your decision.** AGENTS.md requires the approved role-wide template
  (`broad_objective_problems`), so the objective still reads the same for every candidate of a role ("I am a
  professional seeking a DevOps Engineer role focused on dependable infrastructure..."). Making it specific to the
  candidate's level and work conflicts with that rule; it was left as it is.
- **Not every model was run live on the final code.** "Every configured model" above says which were, which are covered by
  their recorded answers only, and why.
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
- **Which sets are unseen.** The 13 people and the first, second, fourth, fifth, sixth (52 people each), seventh to tenth (26 each) sets each
  showed defects that were then fixed, so they are development sets now. The "after" of the sixth is the code before those last fixes
  (`5ce7675`), that of the seventh the code before row AA (`f96fcbf`), that of the eighth the code before row BB (`cb3d5a4`); the ninth and
  tenth were run on the new version only, before rows DD and EE (`1117beb`, `e372b7c`). The second set's first complete run printed one claim its
  counters missed (row H). The third set was committed before any run on it and no product code changed after its results were read
  until pull request 182. The eleventh is the unseen one for pull request 182: committed before any run on it (`fc0b51b`) and measured on `368c0ae`,
  which was made before any of its results were read (a first start on the code before it was stopped after two people, unread). Its results
  led to the last small fixes (row HH), so its numbers are those from before these fixes, and no untouched set is left. The author of the sets knew the code, and wrote the details the card offers too, so the
  people's true work and the offered details use similar words.
- **The last check is strict.** A rewording that takes one word from another confirmed line about the same subject is refused, and the
  typed line prints instead. A note that could mean several things ("Releases with Argo CD") stays without a verb.
- **Depth needs an answer.** A candidate who types little and ticks nothing gets a short resume: the details are offered, never assumed.
- **Every AI line of the third set was also read by hand.** One line is a matter of judgement: "Reviewed and provided feedback on
  team members' designs and code" (a Solution Architect with 13 years). Reviewing colleagues' work is not counted as leading
  others, so the card shows it as an ordinary suggestion.
- **Senior suggestions often share phrases** such as "Set up monitoring and incident follow-up". (The other small wording flaws of
  the third set are fixed: row N.)
- **The simulated person and the report share one judge** (`claim_judge.py`), so a tool that judge does not know would be
  missed by both. ResumeOps' own catalogue is a second check on what is printed. "Not named on the card" does not depend on the person ticking honestly: it counts every false claim of
  every suggestion that the card failed to point out.
- **Preparation takes longer.** Project suggestions, stricter retries and the language check add model requests;
  the times are listed for information only. The slow-model guard and cancellation are unchanged.
- **Out of scope, still open:** after Continue on a slow model, `automation_jobs.py` overwrites the job's `ai_model`.
