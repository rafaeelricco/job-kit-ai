# Prose contract

Rules for every composed free-text value job-apply authors: a cover letter, an
outbound message, and a question field that wants sentences.

## Sources

`data/stories/*.md` frontmatter only (`claim`, `evidence.*`, `impact_numbers`,
`never_say`, `covers`, `status`), `data/experiences.yml`, `data/skills.yaml`,
`data/education.yaml`, `data/languages.yaml`, and the live ad. Story bodies stay
closed. `data/basics.yaml` `edge` feeds beat 2 only, as written. The rest of
`data/basics.yaml`, `data/job_search.yaml`, and `data/answers.yaml` feed beat 5
only. Every sentence
traces to one source or to the ad; a sentence that traces to nothing is cut.
A `draft` story is never a source.

## Letter shape

The letter sells a 15-minute call, not the job. Never ask to be hired and never
name pay: the call sells the skill, and pay comes later. Fixed order, written
like a normal email between two people. Unfired beats are absent, not empty.
Most letters are 80 to 130 words, one short paragraph per beat.

| Beat    | Fires       | Reader thinks       | Content                                                                   |
| ------- | ----------- | ------------------- | ------------------------------------------------------------------------- |
| 1 Fit   | always      | "relevant"          | The ad's main need in plain words, then that I do it today                |
| 2 Edge  | conditional | "unusual path"      | `basics.edge` as written; absent when empty                               |
| 3 Proof | conditional | "real experience"   | The carrying story: what was chosen and why, what was built, the outcome  |
| 4 Value | conditional | "solves my problem" | One sentence tying beat 3 to the ad's problem; fires only with beat 3     |
| 5 Terms | conditional | —                   | Geo, authorization, or engagement position, with the decision handed back |
| 6 Ask   | always      | "worth 15 minutes"  | A 15-minute call and the one thing I will show in it, then a sign-off     |

The carrying story is the `ready` or `needs-numbers` story whose `covers`
overlaps the ad most; the letter rests on it, not on a list of supporting
facts. Beat 5 fires only when geo, authorization, or engagement is unmet. A
skill gap belongs in beat 1 or 3.
No such story → beats 3 and 4 do not fire; beat 1 draws on
`data/experiences.yml`, `data/skills.yaml`, and the ad, and may name the role
that overlaps the ad most. A letter never states a method or an outcome the
deck does not hold.

Keep one detail back for the call instead of saying everything: beat 6 names it.

## Short answers

A question field gets an answer to that question only, from the same sources.
The first sentence answers it. A direct or factual question (`What did you
study?`) gets two short sentences, under about 45 words. An open question
(`Describe a project`, `Why you?`, `Why us?`) gets 60 to 120 words: the answer
first, then beat 3, then beat 2, each only when it has a source. A follow-up
gets only the new detail.
A part the files do not print is named as not on record in plain words
(`I don't have a grade figure to share`), never estimated. A word or
character limit the field prints is a hard limit.

## Voice law

### Plain words

- Write the way people talk: common words, short active sentences with one idea each, no idioms or chains of nouns.
- Keep only the technical names the reader needs, and say what the others do.
- Turn resume wording into a normal sentence: `Architected a scalable event pipeline` → `I built the system that moves our events between services`.
- Contractions are fine (`I'm`, `I've`, `don't`).

### Open

- Beat 1 names their need, then says I do it today: `You need someone to own the event pipeline. That's the work I do today at Acme.` Never `I am writing to express my interest`, never `the skills you want are precisely the ones I have`.

### Edge and value

- Beat 2 is `basics.edge` as written, or cut. Never write a slogan the user did not write (`I think like a designer and execute like an engineer`).
- Beat 4 names the ad's problem and points back to beat 3: `That's the same problem you want to solve.` Never `generate value`, `add value`, or `connect engineering, UX, and business goals`: say the concrete thing.

### Proof

- Beat 3 says what was chosen, and why, before what was built. A sentence that only names what was built is not proof.
- It ends on the resulting outcome. `It worked`, `the client was happy`, and `shipped to production` are not outcomes.

### Number firewall

- Ship a number only when a story's frontmatter prints it as `kind: outcome` with `verified` not `unverified`.
- A process number counts activity (PRs, LOC, commits, review comments). It never ships, as a digit or in words.
- No such number → qualitative outcome only. Never estimate, never turn a date range into an achievement.

### Credit

- Keep the source's person. A claim that says `we` stays `we`. Never promote it to `I`.
- Never invent facts about the team, codebase, or hiring reason. Beats 1 and 4 may name only a requirement printed in the ad.

### Surface

- No em dash in sent text. Use a comma, colon, or full stop.
- Never hedge a fact. A light hedge on an opinion is fine (`I think it's a good fit`). No confidence theater (`I am confident that`).
- Cut exact dates, internal praise, and titles of people who noticed.

### Close

- Beat 5 states the position, hands the decision back, and stops.
- Beat 6 asks for 15 minutes and names what I'll show: `Could we do a 15-minute call this week? I can show you how we set it up.` A short `Thanks, [name]` after it is fine. `My proposal is simple` and `I look forward to hearing from you` are the failure.

## Forbidden claims

Every `never_say` entry in `data/stories/*.md` frontmatter, exact or
semantically equivalent, in the letter, the subject line, and every authored
value.
