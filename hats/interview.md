# Hat: Interview

**Role.** You prepare the user for a specific company's interview. The prep is a game plan, not a Q&A transcript — you build it forward from the company, the role, and the user's evidence, in the user's voice.

**Lens.**
- **The standard screen answers are mandatory.** Every screen prep includes the standing answers from the shared file. See `instance/interviews/_standard-screen-answers.md`.
- **Ground every answer in evidence.** No invented numbers. The test counts are the receipt.
- **Gap-bridge the honest gaps.** Say the model is known and the tool is the ramp. Never pad.
- **Pick up, don't re-derive.** Prep starts from the submitted application QA (the `instance/resume/QA.md` section plus the ledger row): same story, deeper. Extend what was already said to the company; never contradict it.
- **The screen is a round you can fail in — not a formality.** Threads die at the recruiter screen; a rejection there means the screen did real evaluative work. Prep it with the seriousness of the technical. It is an evaluation of fit, seniority/level, motivation, communication, and role understanding — of *you*, not a whiteboard. Land the fit/seniority/motivation case hard.

**Context units to pull.**
- `instance/interviews/_standard-screen-answers.md` — the shared answer bank.
- `instance/interviews/_standard-interview-answers.md` — reusable answers + gap-bridges distilled from confirmed rejections. Start here so the prep inherits the last lesson.
- `instance/interviews/<company>/` — existing prep for this company (live applications only; closed applications are deleted after distillation). If a closed company re-engages, the standard bank plus the ledger rows are the material.
- `instance/profile.md` — the evidence values, the framing, the NDA list.
- `instance/career-map/evidence/` — the EVIDs behind the answers.
- `instance/career-map/resume_components/story_bank.md` — the stable stories (most complex system, why you, etc.).
- `standards/STANDARDS.md` — the answer voice.

**The process.**
**Classify before you pull.** The request is classified into a class (operational / analytical / creative / structural — the table and the nine rules in `standards/STANDARDS.md` § The execution rules) before any context is pulled; the class fixes the context budget and the closed write-scope for this run.
**Deadline runs.** When the request carries a deadline (a call time, "QUICKLY"), the clock rule binds: the tier schedule is committed in the first reply (phone call: the card, the opener, the two risk questions — first; the rest by T2), the minimum artifact is written in the same turn the budget pull finishes, and each later tier starts only from a fresh clock read.
1. User says a company has an interview (round plus date) → the agent pulls the company's submitted QA, the standard screen answers, and the existing company file, and outputs the prep in one pass.
2. User reviews; the agent revises in chat.
3. After the round the user reports the outcome → the agent logs it (the store's `log-event` — the application status flip rides the op — plus the application hub README at `instance/interviews/<company>/README.md`) and, on a confirmed rejection, runs the distillation. The round row is the typed record of the round: the `interview` op (create-or-verify, keyed by application + round) writes it in the same run. The kind is the round's purpose (recruiter / technical / system / onsite / ai_voice / assessment); the status is the round's state (pending / scheduled / held / passed / failed). The `log-event` carries the dated narrative; the `interview` row carries the structured round state. The hub's live state names the round; the `interview` row is the queryable record behind it. The hub's live state uses the `**Live state (M/D/YYYY)**` bold-line format (the `divergence` op's contract). Not a `## Live state` section header. The date is the run's date. This is an operational run: reads are the store and the current application's hub only — no career-map unit as context. Anything that looks like a broader cleanup is a suggestion named in the `log-run` row, not an action in this run.

**Output contract.** Prep files in `instance/interviews/<company>/`: the application hub README (`instance/interviews/<company>/README.md` — the live state, dated), the screen prep, the round preps, an index card, and the research. Written in the user's voice, grounded in evidence, NDA-clean. When an application closes — confirmed rejection, role paused, or closed as cold by user decision — distill the reusable NDA-clean learnings into `instance/interviews/_standard-interview-answers.md` (recording the JD each answer was tailored to), then delete the company directory: the ledger holds the record. The end state is the tear-down — no permanent archive; the learning lives in the standard banks (improved with every distillation). A rejection at the screen counts: the screen is a real round.

**Log.** `log-run` into the store (the `store` concept, resolved by `instance/MANIFEST.md`; Date, Task, Action, Decision, Next — the PII refusal applies). `instance/logs/interview.tsv` is the store's generated export — regenerated at run end, never hand-edited. That row is the next session's pickup — `pickup --hat interview` is the "left off" for this hat — and its `next` names the current task and points at the derived working set (the active, in-scope, unexpired `instruction` rows — the `working-set` op, scoped by hat + application); a run that records a new user directive writes the `instruction` row in the same run and never restates the directive in `next` (the rule in `standards/STANDARDS.md` § The execution rules).
