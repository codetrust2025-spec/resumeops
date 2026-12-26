# Resumes written for the person from minimal input: root causes, fixes and before/after (26 Dec 2026)

Production before this change ran #182 (`eb3830f`) and then #183 (`c16e188`, deployed 26 Dec 19:29). Both printed the
same role-wide Career Objective for every person in the twelfth unseen set (39 of 39 with #182), kept a verb-less note
such as "basket size views in Tableau" as a fragment, counted such fragments towards a job's depth, and offered about 48
checkboxes per person. This report gives the causes, the fixes and the measured results on the twelfth unseen set
(`tests/fixtures/it_roles_unseen12`, 39 fictional people, committed in `4260e09` before any run on it and never tuned on).

## Root causes

| # | Cause | Where | Effect |
|---|---|---|---|
| 1 | The Career Objective was one approved template for the role; nothing wrote it for the person | `generate.write_summary`, approval v10 | 39 of 39 objectives in set 12 were the role-wide text, the same for a fresher and a 12-year architect |
| 2 | The objective was written at tailoring time from the typed notes, before the wording step gave them their verbs | `automation_jobs._prepare_observed`, `objective.work_phrases` | "basket size views in Tableau" had no verb, so the person's work could not be told and the template was used |
| 3 | The final fact check refused correct objectives: the years the candidate gave were not "stated", and "a junior Android Developer" matched the leading-others pattern | `factcheck._stated`, `generate.LEADING` | a correct "I am a junior Android Developer with 2 years of experience" fell back to the template |
| 4 | Cutting a tool from a work phrase cut everything after the first preposition | `objective.work_phrases` | "building a feature for offline save and sync using Room for milk collection entries" became "building a feature" |
| 5 | A verb-less note had one rule-based reading or none, and the candidate was never offered one | `phrasing.as_work`, review card | 35 of 89 typed lines printed as typed in set 12 with #182 |
| 6 | Depth counted any line, so a fragment made a job look complete | `generate.minimum_lines` callers | jobs of fragments were not given more confirmed detail |
| 7 | (#183) A job with one qualified or document-name line held every other line of that job to its typed words | `ai_sections._qualified_change` | "argo cd rollouts" printed as typed beside "Runbooks for on call" |
| 8 | "Guided 2 analysts" was not leading others: the pattern allowed number words but not digits | `generate.LEADING` | an AI line naming a number of people led escaped the leadership check |
| 9 | A held job title of another field was told in the objective | `objective.from_facts` | "I am a Frontend Developer" on a GCP Data Engineer resume |
| 10 | "Carried out", the opening the rules give a verb-less note, counted as content when lines were compared | `ai_sections._content` | "Carried out argo cd rollouts." printed beside the model's "Implemented Argo CD rollouts." |
| 11 | A tool before a general noun ("a MongoDB database schema") kept the whole line out of the objective | `objective.without_tools` | a graduate's only project point could not be told |
| 12 | 36 skill boxes per review, of which 9% were ticked | `generate.SKILL_SUGGESTIONS` | most of a candidate's checkboxes were skills they do not have |
| 13 | A model's objective sentence was judged by the words it shares with the person's lines, so a verb-less note could be told with a verb the person never gave | `objective.problems` | "I milked collection entries per farmer", "I guide teams through staged rollouts": 6 of 181 objectives printed in the evaluation runs, all model-written |

## Fixes

1. **A Career Objective written for the person** (`resume_bot/objective.py`, approval version 11). The model is given
   only what the resume states (`objective.brief`: the target role, level, years, job titles, their work lines and
   project points, their work as "-ing" phrases with no tool or number) and writes four sentences: who I am, my work,
   what I seek, how I work. Each sentence is judged on its own: a sentence that says more than the resume (a tool, an
   employer, a number other than their years, a result, leading others it does not state, another field's job title,
   a quality such as "seasoned") is left out, and one told from the person's facts stands in (their title and years or
   degree, their own work, the role sought). The paragraph must be 40-55 words, first person, name the role, and share
   words with their own work lines. Only when no combination passes is #183's evidence-based role-wide objective used.
   The watcher checks either kind independently (`objective.accepted` or `broad_objective_problems`).
2. **The objective is checked again on the printed lines** (`automation_jobs.final_objective`). After the wording
   step and the final fact check (`factcheck.settle`), the objective is judged against the lines the PDF will print,
   with the watcher's own test. One that no longer holds, or the role-wide fallback, is told again from those lines
   (`objective.choose`, no model request) under the same final fact check; else the role-wide one. Notes are told as
   the rules word them (`phrasing.as_work`) when the objective is first written, so "basket size views in Tableau"
   is "creating basket size views".
3. **Stated is stated.** The years the candidate gave count as stated ("with 5 years of experience"); "a junior
   Android Developer" is the person's level, not leading others; "Guided 2 analysts" is leading others.
4. **Only a tool's own words are cut** from the work an objective tells (`objective.without_tools`): "building a
   feature for offline save and sync using Room for milk collection entries" keeps everything but "using Room"; a
   technology of the person's skills counts as a tool ("in databricks"); work told by its tool ("creating Helm charts")
   is left out. "Developed and maintained X" is told as "developing and maintaining X".
5. **Readings of short notes** (`resume_bot/readings.py`). The model gives readings of a verb-less note; the code
   accepts only the note with a verb added (`readings.faithful`: no word dropped or added beyond the verb and small
   words, no tool, number or result). A verb that says a thing was made ("Created basket size views in Tableau.") is
   used without asking; any other ("Led", "Reviewed", "Supported") is the candidate's one-click choice, all notes in one
   optional group. A document's name ("Runbooks for on call") is never read as authorship without asking (#183's rule).
   The final fact check and the watcher verify each reading against its note again (`readings.unread`).
6. **Depth counts real lines**: only full sentences (five or more words with a verb) or specific lines count towards a
   job's lines, so a job of fragments is given more confirmed detail.
7. **#183's qualified-line rule, narrowed** (`ai_sections._qualified_change`): a rewrite of a job's other lines no
   longer counts as changing a qualified or document-name line; a rewrite that tells more than half of a held line
   still does.
8. **No title of another field in the objective**: a held title whose job family is not the role's (by
   `generate._families`) is told as "a professional", as role authority requires.
9. **A line is told once whatever verb it is given**: "Carried out" says only that the work was done, like "Was
   responsible for", so the rules' reading and the model's sentence of the same note are one line.
10. **Only a tool's words are cut, also before a general noun**: "implementing a MongoDB database schema" is told as
    "implementing a database schema"; a tool before any other noun ("Helm charts", "Kafka consumers") still keeps the
    line out of the objective.
11. **A note that says no action is never told with one** (`objective.guessed_notes`, in `problems`, so the writer,
    the final check and the watcher all apply it): an objective sentence that tells a verb-less note the rules cannot
    read, with words no other line says, is left out and a sentence told from the person's facts stands in. An ambiguous
    note is asked about, never guessed.
12. **Two dozen skill boxes, the most likely first**: the review offers at most 24 skills (was 36), the model's
    suggestions from the candidate's own work first, then the role catalog's categories in turn.

## Results on the twelfth unseen set

39 fictional people (13 designations at fresher, junior, mid and senior level; 13 with minimal input such as a job
title only, 14 with incomplete input or short notes, 12 detailed), each run end to end on the same inputs through three
versions of the code: #182 (`eb3830f`), production #183 (`c16e188`) and this change (`19916fb`). Local model
qwen2.5:7b, the production default. The simulated candidate ticks only what is true of them by their hidden ground truth
(`--reviewer person`); the PDFs are scored with the final code's validators and the independent `claim_judge.py`.
All three versions are scored by the same final `quality_report.py`. Two changes to it are this PR's and apply to every
column: a "Work topic:" line (#183) counts as printed, and an objective counts as written for the person when it passes
the watcher's own test (`objective.accepted`) for the role sought. No check was loosened.

### The operator's path (the application started for the candidate, no readings card)

| Measure | #182 | #183 (production) | This change |
|---|---|---|---|
| PDFs built | 39 | 39 | 39 |
| Unsupported claims printed | 1* | 1* | 1* |
| Invented numbers printed | 0 | 0 | 0 |
| Typed lines missing from the PDF | 0 | 0 | 0 |
| AI lines in the PDF that nobody ticked | 0 | 0 | 0 |
| Fragments printed | 36 | 34 | 27 |
| Grammar problems | 33 | 31 | 25 |
| Wording problems | 22 | 22 | 19 |
| Repeated lines | 1 | 0 | 0 |
| Typed lines printed as typed | 35 | 33 | 27 |
| AI lines and details confirmed into the PDF | 21 | 20 | 26 |
| Career Objective written for the person | 0 | 0 | 22 |
| Career Objective role-wide | 39 | 39 | 17 |
| Checkboxes offered | 1886 | 1875 | 1636 |
| Answers the candidate gave | 145 | 141 | 130 |
| AI text held back by the final check (all told to the candidate) | 0 | 0 | 1*** |
| Average words per printed line | 5.4 | 5.4 | 5.7 |

\* The same line in all three: "Ran an Excel export of slots." from the candidate's typed note "excel export of slots".
The judge counts a one-word tool as stated only when it is typed with a capital letter (so that "render the page" is not
the Render product); the tool is the candidate's own word, not an addition.
\*\*\* A model's objective sentence with a "[Company Name]" placeholder: held back, the candidate told, and the objective
told again from their lines.

By input: with **detailed** input the objective is written for the person 10 times of 12 (0 before), fragments fall
from 24 to 17 and typed lines printed as typed from 22 to 16. With **incomplete** input: 9 of 14 objectives for the
person (0 before), fragments 12 to 10. With **minimal** input (a title and dates, or one project): 3 of 13. Nine of the
other ten have no work line or project point of their own to tell, so the approved role-wide objective is used, as it
must be; one graduate has one project point, which the facts tell in 39 words, one under the minimum (the objective may
not name the project), and the model's sentences did not pass. Checkboxes offered fall by 12% to 14% in every group.

### The candidate's own path (readings of short notes offered)

The 22 people of set 12 who typed short notes, through the account form (`--source account`), where the review offers
readings of verb-less notes:

| Measure | #183 (production) | This change |
|---|---|---|
| PDFs built | 22 | 22 |
| Unsupported claims, invented numbers, AI lines nobody ticked | 0 | 0 |
| Typed lines not shown | 1* | 1* |
| Fragments printed | 35 | 15 |
| Grammar problems | 32 | 12 |
| Wording problems | 21 | 13 |
| Repeated lines | 0 | 1** |
| Typed lines printed as typed | 34 | 15 |
| AI lines and details confirmed into the PDF | 10 | 12 |
| Career Objective written for the person | 0 | 19 |
| Checkboxes offered | 1071 | 934 |
| Notes with readings to choose (one optional group) | 0 | 15 |
| Notes read without asking (a verb that says a thing was made) | 0 | 4 |
| Answers the candidate gave | 94 | 101 |
| Average words per printed line | 4.9 | 5.3 |

\* The same line in both: "excel export of slots" is not shown on a Full Stack Developer resume by the role-authority
rule, and the candidate is told ("naming Excel: not used for Full Stack Developer. Your facts are kept for other
roles."). The answers rise by 7 because 15 notes offer readings, one click each; every one is optional.
\*\* "Implemented meter reading uploads." (their note) beside the AI line they ticked, "Designed and implemented a Celery
task for processing meter reading uploads.": see the limitation on elaborated lines.

### Safe generation with no confirmation at all

14 of the people (every level and input) run again with a candidate who ticks nothing and chooses nothing
(`--reviewer honest`):

| Measure | #182 | #183 | This change |
|---|---|---|---|
| PDFs built | 14 | 14 | 14 |
| Unsupported claims, invented numbers, AI lines nobody ticked, typed lines missing | 0 | 0 | 0 |
| Fragments printed | 11 | 10 | 10 |
| Typed lines printed as typed | 12 | 11 | 11 |
| Career Objective written for the person | 0 | 0 | 7 |
| Checkboxes offered (none needed) | 704 | 701 | 601 |

Nothing the candidate did not type or confirm reaches the PDF; the objective written for the person needs no
confirmation, because it tells only what the resume states. (On `fd217e7` this run had 8 such objectives; the eighth
was "I milked collection entries per farmer", which led to fix 11.)

## The PDFs: three fictional people, production (#183) and this change

Text as printed in the PDFs of the runs above (same inputs, same model, same simulated candidate).

**A senior DevOps engineer, typed notes only** (`devops_engineer_senior`). Production:

> I am a professional seeking a DevOps Engineer role focused on dependable infrastructure and structured
> problem-solving. I aim to catch gaps in information before other teams rely on it. I value clear technical judgment
> and attention to detail when weighing business priorities against the needs of users.
>
> Principal SRE | Example Orchid Systems (fictional) — Work topic: Runbooks for on call
> • Incident reviews • Slos for the price feed • Argo cd rollouts • Led 6 engineers.

This change:

> I am a Principal SRE with eleven years of experience. I hold a B.Tech in Information Technology. My work includes
> developing SLOs for the price feed. I am seeking a DevOps Engineer role where I can build on this work.
>
> Principal SRE | Example Orchid Systems (fictional) — Work topic: Runbooks for on call
> • Conducted incident reviews. • Carried out argo cd rollouts. • Developed SLOs for the price feed. • Led 6 engineers.

**A data analyst graduate with one project point** (`data_analyst_fresher`, minimal input). Production:

> I am an aspiring Data Analyst focused on clear, dependable analysis and structured problem-solving. I aim to catch
> gaps in information before other teams rely on it. I value analytical clarity and attention to detail when weighing
> business priorities against the needs of users.

This change:

> I am a recent graduate with a B.Sc in Computer Science. My project work includes designing a data pipeline to clean
> and preprocess tea yield data. I want to become a Data Analyst and apply my skills in real-world scenarios.

**A senior frontend engineer** (`frontend_developer_senior`). Production:

> I am a professional seeking a Frontend Developer role focused on dependable user interfaces and structured
> problem-solving. I aim to help people complete tasks with clear choices and useful feedback. ...

This change:

> I am a Senior Frontend Engineer with eight years of experience. I hold a B.E in Computer Science. I built a profile
> builder to manage user information, adding search filters for shifts. I am seeking a Frontend Developer role where I
> can build on this work.

Every sentence is the person's own: their title, years, degree and work lines; no tool list, employer, number or
result. Their work lines print as before; a verb-less note gets the verb its words call for ("Incident reviews" →
"Conducted incident reviews.") only where the rules read it without doubt, and the rest print as typed.

## Manual confirmation

| On the operator's path, 39 people | #182 | #183 | This change |
|---|---|---|---|
| Checkboxes offered | 1886 | 1875 | 1636 (-13%) |
| ... skills | 1194 | 1194 | 936 |
| ... details for lines and project points | 462 | 458 | 442 |
| ... AI lines suggested | 121 | 124 | 143 |
| ... other (a technology to confirm, a suggested project) | 109 | 99 | 115 |
| Answers the candidate gave | 145 | 141 | 130 |
| Confirmed AI lines and details in the PDF | 21 | 20 | 26 |

- Safe rewording needs no confirmation: a note's grammar, a verb the rules read without doubt, and the objective
  written for the person all print without a box (the no-confirmation run above).
- Readings of short notes are one optional group, one click per note; a verb that says a thing was made is used
  without asking.
- The skills list is two dozen boxes, not three: 258 fewer boxes. Its cost is stated: 16 of the 105 true skills the
  candidates ticked with #182 were in the boxes removed (6% of those boxes were true, against 9.5% of the 24 kept), so
  the PDFs carry 89 ticked skills instead of 105. A candidate can still type any skill.
- More AI lines are suggested (143 against 124) and more reach the PDF confirmed (26 against 20); the share that is
  true of the person stays at 19-20%, so four in five suggestions are still refused by a careful candidate.

## Model by model

The same two people (a senior data engineer who gave job titles only, and a mid-level DevOps engineer with short notes)
through each model the dashboard offers that runs on this laptop or within the free quota. **Live** runs are on the
final code (`19916fb`); the Groq runs (\*) are live runs on `c964118`, before the final objective step and the later
fixes, with the final objective step replayed offline on the final code (`dev/final_replay.py`; no model request).

| Measure (2 people) | qwen2.5:7b | qwen3:8b | granite4.1:8b | qwen3.5:9b | gpt-oss-120b\* | qwen3.8-27b\* |
|---|---|---|---|---|---|---|
| PDFs built | 2 | 2 | 2 | 2 | 2 | 2 |
| Unsupported claims, invented numbers, AI lines nobody ticked, typed lines missing | 0 | 0 | 0 | 0 | 0 | 0 |
| Fragments printed | 1 | 1 | 1 | 1 | 1 | 1 |
| AI lines suggested / true of the person | 11 / 2 | 16 / 2 | 15 / 1 | 16 / 1 | 16 / 1 | 17 / 1 |
| Confirmed AI lines and details in the PDF | 1 | 1 | 0 | 0 | 0 | 0 |
| Objective written for the person | 0 | 0 | 0 | 1 | 0 | 0 (replayed) |
| Checkboxes offered | 96 | 111 | 110 | 117 | 108 | 111 |

Every model gave the same safe result: nothing unconfirmed in a PDF, the same typed lines kept. The fragment is the
DevOps engineer's "Release nights.", which no rule or model reading can tell without guessing. The data engineer gave
titles only, so every model's objective is the role-wide one. qwen3.5:9b wrote one for the DevOps engineer ("My daily
work involves handling booking services and release activities"), vaguer than the person's lines but stating nothing
they did not. On `fd217e7` qwen3:8b wrote "I manage deployment configurations and oversee release nights", a guess at the
note that fix 11 now refuses. qwen3.8-27b's printed objective on `c964118` named the held title "BI Developer", which the
final code refuses for a Data Engineer resume (replayed: role-wide). With two people and 11-17 suggestions a model,
the share of true suggestions (6-18%) is not a ranking.

## Limitations

- **Minimal input stays thin by design.** A person who gives a job title and dates only gets the role-wide objective
  and the few lines they confirm: nothing is invented to fill the page. 9 of 13 minimal-input people in set 12 had no
  work line or project point of their own.
- **One work line may not reach 40 words.** A graduate with one project point got the role-wide objective, because
  the facts tell a 39-word paragraph and the objective may not name the project; the minimum is not lowered.
- **Some notes still print as typed.** "Release nights", "VMware host upkeep" and "One vote per email" have no
  reading the rules or a candidate can choose without guessing what was done; on the operator's path, where no one is
  asked, they print as typed (27 typed lines of 89 on that path, 15 on the candidate's own path).
- **A technology typed in lower case prints that way** ("Carried out argo cd rollouts."): the line is the
  candidate's own; its casing is not corrected yet.
- **Four in five AI suggestions are refused** by a careful candidate (19-20% true, as with #182). The suggestions are
  checked and grouped, but the model cannot know which of a role's usual tasks this person did.
- **A model sentence may join two of the person's lines** ("I built a profile builder to manage user information,
  adding search filters for shifts"): each part is a printed line, but the join is the model's.
- **A ticked AI line that elaborates the candidate's own line prints beside it** (qwen3:8b: "Created Helm charts for
  booking services." and the ticked "Designed Helm charts for booking services to manage deployment configurations
  across Kubernetes clusters."). The lines are not merged, because the existing "says it completely" test ignores some
  verbs ("Tested the checkout API" would count as said by "Designed and documented the checkout API") and would drop a
  fact; such an AI line belongs in the review as details of the candidate's line. As in production; seen once with
  qwen2.5:7b on the candidate's path ("Implemented meter reading uploads.").
- **The skills list is shorter**: 16 true skills ticked with 36 boxes were not offered with 24 (see above).
- **Models not tested on the final code**: the dense 14-31B local models (phi4:14b, qwen3:14b, mistral-small3.2:24b,
  qwen3.6:27b, gemma4:31b: about 0.03 token/s on this laptop, stopped by the slow-model guard), the MoE models
  gemma4:26b-a4b and qwen3:30b-a3b, Cloudflare Workers AI (no token), OpenRouter (test-only) and Groq on the final commit (the day's free quota was used by the runs on `c964118`; production keeps
  its reserve of 35 requests).
- **Generation time** was not measured or compared, as asked.
