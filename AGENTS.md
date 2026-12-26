# ResumeOps: how an agent ships a change

For Claude Code and Codex. Production runs on the RTX laptop (CODETRUST, user `codet`) behind the Cloudflare tunnel
`resumeops-rtx`; https://resumeops.tech is protected by Cloudflare Access. **Only an agent running on this laptop can
deploy** (Codex Desktop or Claude Code desktop, opened on this repository). A cloud agent can open pull requests but
cannot reach the host: no SSH, and the dashboard listens on 127.0.0.1 only.

## Ship a change

1. Branch from `main`, change the code, and add a test that fails without the change.
2. Run the CI parts locally from **PowerShell** (Git Bash's `pdftotext` emits Latin-1 and breaks PDF tests), with the
   worker's Python, which has Playwright:

   ```powershell
   $py = 'C:\Users\codet\AI_Resume_Builder_v2_Windows\.venv\Scripts\python.exe'
   $env:PYTHONUTF8 = '1'; $env:RESUME_BUILDER_REQUIRE_BROWSER = '1'
   foreach ($part in 'unit-a', 'unit-b', 'browser', 'live') { & $py ci/run_checks.py $part }
   ```

3. Push, open a pull request, wait for the six GitHub checks, then squash-merge.
4. Only when `C:\Users\codet\ResumeOpsDashboard\deploy\pending` is empty (one release at a time), stage the merged
   commit by its **full** SHA and PR number:

   ```powershell
   Set-Location C:\Users\codet\ResumeOpsDashboard\deploy
   & $py stage.py <full 40-character sha of main> <pr number>
   ```

   The scheduled task "ResumeOps Auto Deploy" (`deploy/auto_deploy.py`) then checks that the commit is the PR's
   squash merge on `origin/main`, waits for the six checks on that exact commit, takes a backup and reads it back
   with the repository key, builds `releases\live-<short sha>` from the commit's `dashboard\` folder and verifies it
   on port 18765, then cuts over: the project root is checked out detached at the commit, the supervisor promotes
   the release, and the watcher restarts between jobs when any `resume_bot` file changed. A commit that changes
   neither `dashboard\` nor `resume_bot\` (docs, tests, CI, `deploy\`) keeps the running release, whose files are
   identical, and restarts nothing. It then runs the smoke checks and
   the full acceptance (two live AI-to-PDF jobs on the fictional candidates in `examples\` and `tests\fixtures\`,
   never candidate data, never MongoDB), and rolls the code, release and watcher back on any failure.
   No process is stopped from the pipeline and no administrator rights are needed: when the supervisor refused the
   new release and restarted the old one on the new code, the rollback restarts the dashboard by selecting the same
   files under a second name, `releases\<release>.restart` (and back to `<release>` the next time).
   Follow `deploy\logs\<short sha>-<time>.log` until its RESULT line: `RESULT: deployed`, or
   `failed before cutover; production unchanged`, `rolled back to <release>`, or `interrupted` (a run cut off by a
   restart is never resumed: check production, then stage again). `deploy\history\<log name>.json` keeps one
   record per run: `status`, `started_at`, `finished_at`, `duration_seconds`, the release and what it replaced,
   the `failure`, `dashboard_restarted` and `watcher_restarted`, and for a rollback what it returned to
   (`rollback.error` is null when the rollback completed). A `rollback_incomplete` status needs the operator; if the
   supervisor itself is stopped or hung, an administrator runs `Install-ResumeOpsBoot.ps1 -Start`.
   It refuses, before changing anything, a commit that changes `dashboard_supervisor.py` (install that first with
   `Install-ResumeOpsBoot.ps1 -Start` as administrator) or needs packages a Python environment lacks. It also refuses
   while `dashboard-config.json` lacks a required setting (`deploy\dashboard-config.template.json` lists them:
   `operator_accounts`, the automated homepage...) or changed after the supervisor started; see
   `dashboard_supervisor.py config`.
5. Verify the signed-in public site in the operator's browser (the pipeline holds no Access credentials, so its
   `authenticated_https_session` item is always BLOCKED by design).

The pipeline's source is `deploy\` in this repository. Install or update it from a normal (not elevated) PowerShell,
and only while `deploy\pending` is empty; it runs only while the operator is signed in:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File deploy\Install-ResumeOpsAutoDeploy.ps1
```

The hourly encrypted data backup (kept on this laptop; no off-site copy is required) has its source in
`deploy\backup`; install or update it the same way with `deploy\backup\Install-ResumeOpsBackup.ps1`.
`docs\DISASTER_RECOVERY.md` says what it holds, how to run the monthly restore drill, and how to bring production back
after a Windows reset.

## Rules

- Never delete or rewrite candidate data, restore a backup, start processing an application, or change Cloudflare
  Access or Turnstile settings without the operator's explicit approval.
- AI drafts name only the candidate's own technologies and claim no results. The Career Objective is written for the
  person (`resume_bot/objective.py`, approval version 11): verified first-person sentences based on candidate evidence,
  40-55 words, the role by name, no tool lists, and no employer, number but their years, result or leading of others
  their resume does not state; the approved role-wide objective (`broad_objective_problems`, with its evidence-based
  goals) is the fallback, and the watcher validates either independently. A reading of a candidate's short note
  (`resume_bot/readings.py`) adds only a verb; only a verb that says a thing was made is used without asking, and never
  for a document's name, which establishes no authorship.
- Write scripts that contain regular expressions to a file and run the file: passing them through a shell heredoc can
  turn `\b` into a backspace character.
