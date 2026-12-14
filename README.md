<h1 align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset=".github/assets/lockup-horizontal-dark.svg">
    <img src=".github/assets/lockup-horizontal.svg" alt="Job Kit AI — your job search, made simpler" width="700">
  </picture>
</h1>

Job Kit AI helps you find your next opportunity with less friction. It runs
inside your AI agent to find jobs, rank them against your profile, tailor
your resume, submit applications, and track replies in Gmail.

Runs in Claude Code, Codex, Grok, Hermes Agent, and
[Aside Browser](https://aside.com).

The [web platform](https://r1cco.com/jobs/) is only useful today to consume
the created profile derived from `/job-profile`. When you open it,
select the folder you chose to be the source of truth. You can then manage
everything from the web app.

## Install

Open your terminal in any location. Then run this as your normal user
to install for macOS, Linux or Git Bash:

```bash
curl -fsSL https://r1cco.com/install.sh | bash
```

On Windows PowerShell:

```powershell
Invoke-RestMethod https://r1cco.com/install.ps1 -OutFile install.ps1
powershell -ExecutionPolicy Bypass -File install.ps1
```

The installer detects available targets. Windows and macOS support Aside,
coding agents, and browser-use; Linux supports coding agents and browser-use.
To select a channel or preview changes:

```bash
curl -fsSL https://r1cco.com/install.sh | bash -s -- agents
curl -fsSL https://r1cco.com/install.sh | bash -s -- all --dry-run
```

Channels are `all` (default), `agents`, `browser-use`, and `aside`.
`job-company-scout` is included in `agents` and `aside`, and is also available
through `browser-use`. The `agents` channel does not require the browser-use CLI
for company discovery; the skill uses the agent's available web or browser tools.

Re-run the install command to update. The package lives at
`${XDG_DATA_HOME:-$HOME/.local/share}/job-kit` by default
(`%USERPROFILE%\.local\share\job-kit` on Windows). Keep this directory:
installed skills depend on it. Installation and updates leave your profile
untouched.

## Getting started

Run these skills in your agent:

1. `/job-profile` — create and activate a profile from your CV, register an
   existing one, or edit search preferences, packs, and CV settings. Profile
   setup requires a coding agent.
2. `/job-search` — find openings from selected search packs or a site URL.
3. `/job-match list` — review saved jobs and application statuses.
4. `/job-apply` — fill, submit, and record applications.
5. `/job-inbox` — check replies from a session with Gmail access.

Run `/job-company-scout uk` to discover employers and save verified careers
pages in your search packs. Then run `/job-search` with the pack IDs it reports.
Discovery retains companies without careers pages for later research.

**`/job-apply` submits without pausing for approval.** Use `/job-prep` to prepare
application packages without submitting. Job Search finds and records jobs. Inbox
reads mail and updates matching records.

Your profile defaults to `${XDG_CONFIG_HOME:-$HOME/.config}/job-kit`:
`data/` holds your facts, `cv/` holds base resumes, and `scout/` holds jobs and
application packages. Use `/job-profile` to activate another directory.
Aside needs filesystem access to that directory.

Resume tailoring requires a base CV PDF and its matching `.tex` source under
`cv/`. Use `/job-profile cv set` to select the base or disable per-vacancy tailoring.
Run `/job-resume-refine <posting URL>` to preview a single CV. Refinement
checks the ad against the entire profile, selects evidence for the main
tasks and rewrites the Summary. It preserves role order and prints only
original bullets or approved `cv_variants[]` and `cv_achievements[]` from
[experiences.yml](skill/job-profile/templates/data/experiences.yml). Each
omission is recorded. Career years cannot stand in for full-time or skill
tenure. The [refinement contract](skill/job-resume-refine/references/contracts/contract-refine.md)
requires both [PDF extraction modes](skill/job-resume-refine/references/contracts/contract-extraction.md)
and visual review. The [report](skill/job-resume-refine/references/formats/format-report.md)
distinguishes visible work, skills mentions and unmet requirements.

Apply can tailor a direct URL without a saved dossier. Existing prepared
approvals remain bound to their PDF. New and reused tailored packages require
a v3 report matching the posting and file. A platform CV is tracked separately.

### Measuring invitations

Keep `scout/application-history.json` when pruning dossiers. Before removing
old records, run the [history tool](skill/job-store/references/contracts/contract-history.md)
with `sync` to preserve confirmed submissions. Use `/job-inbox report` for
mature 28- and 42-day results. Assessments and live invitations are separate.
Past ambiguous interviews stay unclassified until confirmed.

To compare a base CV with v3, optionally set `cv_experiment` in `data/cvs.yaml`
to a stable random seed. Leave it absent for normal tailoring. The
[selection rules](skill/job-apply/references/contracts/contract-application-inputs.md)
assign each eligible first employer once, preserve the arm on fallback and
track actual delivery separately. If you usually apply on job boards without
outreach or referrals, explicitly opt into `cv_experiment_cold_job_boards: true`
to use that default for tracking only. Flag exceptions before applying.
Compare recorded invitations within role, source and channel. Check inbox
coverage separately. The report shows enrollment and exclusions immediately.
Do not submit twice or interpret a handful of responses as a measured lift.

`/job-match --typesafe` (or `/job-search … --typesafe`) fills fit scores with TypeSafe's Jev model instead of
the LLM match worker; high or low-confidence rows are still re-checked by the
validate worker. Set `TYPESAFE_API_KEY` (from
https://console.typesafe.ai/settings/keys) first. It sends each job and your
full match profile to `api.typesafe.ai`: roles, skills, domains, languages,
work history, preferences, work authorization, and search constraints. Your
name, contact details, and compensation fields are not included.

Job Search and Job Match evaluate roles independently of pay. Job Search saves the posted
salary as an application fact. The application queue checks that amount
against your current minimum.

## Documentation

Each skill contains its usage and detailed workflow:

| Skill                                                 | Purpose                                                                        |
| ----------------------------------------------------- | ------------------------------------------------------------------------------ |
| [job-profile](skill/job-profile/SKILL.md)             | Create, register, or edit a profile.                                           |
| [job-company-scout](skill/job-company-scout/SKILL.md) | Discover employers and save verified careers pages in search packs.            |
| [job-search](skill/job-search/SKILL.md)               | Find and rank live openings.                                                   |
| [job-match](skill/job-match/SKILL.md)                 | List saved dossiers, assess fit, and get resume guidance.                      |
| [job-prep](skill/job-prep/SKILL.md)                   | Prepare applications without submitting.                                       |
| [job-apply](skill/job-apply/SKILL.md)                 | Submit and record applications.                                                |
| [job-resume-refine](skill/job-resume-refine/SKILL.md) | Refine a base resume for a posting.                                            |
| [job-resume-review](skill/job-resume-review/SKILL.md) | Review CV quality and job match, with a recruiter read of the CV and LinkedIn. |
| [job-inbox](skill/job-inbox/SKILL.md)                 | Track Gmail replies.                                                           |
| [job-stories](skill/job-stories/SKILL.md)             | Build interview stories, scripts, and experience bullets.                      |

Run `/job-profile root` to print the active profile directory. See the
[profile resolver](skill/job-profile/references/flows/flow-resolve-root.md) and
the shared [job record rules](skill/job-store/SKILL.md).

### Resume Check MCP server

The resume file scan and review score are also available to any MCP client as
a remote server at `https://r1cco.com/job-kit-ai/mcp`, with no install or
sign-in. See the [public documentation](https://r1cco.com/job-kit-ai/) and
[`mcp/`](mcp/README.md).

## Uninstall

Remove installed skills while keeping Job Kit profile data and the cache.
These commands also remove the `browser-use` driver skill, CLI, and saved
state, even if you use them outside Job Kit:

```bash
curl -fsSL https://r1cco.com/install.sh | bash -s -- uninstall
```

On Windows, run the downloaded script with `uninstall`:

```powershell
powershell -ExecutionPolicy Bypass -File install.ps1 uninstall
```

For the interactive removal menu, run `scripts/uninstall.sh` or
`scripts\uninstall.ps1` from the installed package. It shows the removal plan first.
**Choosing `all` in that menu also deletes profile data and the cache**, and
requires typing `yes`.

## Development

```bash
git clone https://github.com/rafaeelricco/job-kit.git
cd job-kit
bash scripts/install.sh
npm test
```

On Windows, use `powershell -ExecutionPolicy Bypass -File scripts\install.ps1`.
Coding-agent installs link to the checkout, so edits take effect there.
Re-run the installer to refresh Aside copies.

The dashboard and its API live in the separate job-kit-platform repository.
