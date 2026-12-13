# Job search — persist

Run `job-store/scripts/persist_dossiers.py` once. It is the only writer of
`scout/jobs/`: never write, rename, or lock a dossier by hand, and never write
a script that does. stdin `{"root": <abs Profile root>, "refresh": <true under
`refresh`>, "rows": [...]}` with one row per `live` or `dead` row that reached
gate, never an `uncertain` one. Per row, copied and never retyped or edited:

- `url`, `status`, and `status_reason` as extracted; `folded_from` = the
  pre-fold URL when extract folded the row's URL.
- `eligibility` as `./scripts/gate_rules.py` returned it.
- `level` from `./references/flows/flow-match-gate.md` after review and any
  re-scoring, even for a scored row outside the persist set. Omit it only when
  there is no final score, including blocked, failed, incompatible and dead rows.
- For a persist-set row and for an `incompatible` row: `company`, `title`,
  `channel`, `salary`, and `eligibility_evidence` as extracted; `source` = the
  row's pack `id` (a `refresh` row keeps its stored `source`); and the body:
  `posting_file`, `places`, and `workplace_type` as `api_facts` gave them, else
  `posting` as the complete browser-read text.

Each normalized URL may belong to only one row, whether it appears as `url`
or `folded_from`. A conflict stops the batch before any write.

The script decides create, rewrite, closure, reopen, `last_seen` bump, or
nothing from those fields per schema-dossier "Re-run rules", and prints one
result per row. `stopped` → one Gaps line with its `reason`; a `stopped`
evidence is fixed by re-reading the posting for the one printed sentence or
`—`, never by editing text to pass. `touched` → Gaps names the row. `skipped`
adds no Gaps line. Each `equivalent_of` entry → Gaps
`equivalent of scout/jobs/{other}`; write no log line for it and do not merge.
`fold_pair` and every top-level `gaps` entry → Gaps. A `persist_error` or
unreadable script → name it and end.
