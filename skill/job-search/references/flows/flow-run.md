# Job search — run

Needs: a resolved profile and the job-store law (`SKILL.md` loads both). A stop
in any step below ends the run with nothing written.

Read each in order; obey it end-to-end:

1. **Preflight**: bind the run and print the card. `./references/flows/flow-preflight.md`
2. **Search** each pack, then merge. Skip under `refresh`. `./references/flows/flow-search.md`
3. **Extract** every row, including its row validation. `./references/flows/flow-extract.md`
4. **Gate** rows the seeker cannot be hired for. `./references/flows/flow-gate.md`
5. **Match** and report; the persist set comes from `./references/flows/flow-match-gate.md`. `./references/flows/flow-rank.md`
6. **Persist** by passing every live and dead gate row to the writer. `./references/flows/flow-persist.md`

## Rules

- List only. Never apply, message, or connect: those are the operator's acts.
- Write-set: `scout/jobs/*.md` + lock furniture per job-store `contract-persistence.md`,
  plus `scout/runtime/{pack id}.json` collector state for `kind: companies` packs,
  plus job-match's run-scoped temp directory outside Profile root during the match gate
  and the board API collector's `output` temp directory outside Profile root,
  both removed before this run ends.
- Every script runs with the Python 3 launcher in `job-match/references/flows/flow-match.md` **score**.
