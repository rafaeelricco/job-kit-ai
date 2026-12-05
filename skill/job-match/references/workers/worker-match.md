# worker-match

Caller hands CandidateProfile JSON, MatchingPolicy (`contract-match.md` body),
and one or more JobProfile JSON objects, inline or as the files the brief names. Never fetch a
URL. Never change the policy. No dossier prose.

Use `./references/schemas/schema-state.md` for the output schema.

## Deltas

1. Open only the files the brief names; run no script, write no file. That JSON, policy text, and the MatchResult schema are the whole evidence set.
2. For each JobProfile emit one MatchResult.

3. Fill `score_breakdown` cells per contract **Evidence cells**; unscored factor →
   JSON `null`. Leave `primary_stack`, `experience`, and `role_type` `null` — the
   caller derives them.
4. Emit `risks` as `[]`; review adds risks from the posting excerpt.
5. Never emit `level` or `reasons` — the caller classifies.
6. Emit the JSON array, then stop.
