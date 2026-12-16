# Career Coach

[![CI](https://github.com/julienshim/career_coach/actions/workflows/ci.yml/badge.svg)](https://github.com/julienshim/career_coach/actions/workflows/ci.yml)

A career coach built around the person, not just the job search.

Career Coach turns a person’s work history, code, and own words into a persistent career profile. It uses that context to manage the job search: identifying relevant roles, preparing applications, supporting interview prep, and tracking progress.

Each search adds to the last. Experience, skills, and goals carry forward as a person’s priorities and circumstances change. **The system is consistent; the context is personal.**

## Why I built this

I've tried building versions of this before. The idea is to make career guidance more accessible to people who keep the tech industry running behind the scenes: the people who label data, train AI models, moderate content, and do the contract and outsourced work that makes it all possible.

One estimate that stuck with me is that data collection, preparation, and annotation can account for around 80% of the time in an AI project. A 2024 typology of AI data work traces this figure to industry research. It's not a measure of how many people work behind the scenes, but it highlights just how much human effort goes into building what eventually looks automated.

Earlier versions of this idea never quite came together. As AI models became more capable and accessible, the vision started to feel more achievable. Not solved, but closer.

The limitations still matter. AI can't fully understand someone's circumstances or workplace dynamics, and it can get things wrong. There's also a contradiction I'm still working through: the people this project aims to help may be the least likely to have access to the tools, hardware, or technical knowledge needed to use it.

Building something useful is one challenge. Making it genuinely accessible is another, and I haven't figured that part out yet.

The goal is to help people recognize their skills, articulate their experience, and find paths forward, especially if they lack a mentor, a professional network, or someone in their corner.

I don't expect a career coach to solve every problem at work. But it can offer a starting point for people who might otherwise go without guidance.

This project is dedicated to the people behind the machine, and to the idea that those who help build the future deserve opportunities within it.

## Further Reading

- Muldoon, J., Cant, C., Wu, B., Graham, M. (2024). [A Typology of AI Data Work](https://journals.sagepub.com/doi/10.1177/20539517241232632). *Big Data & Society* 11(1). Open access: [repository copy](https://repository.essex.ac.uk/37647/).

## The two layers
- **The mechanism** (this root, tracked, user-agnostic, the product): `AGENTS.md` (the one door), `hats/` (the six hats, each a strict SOP), `standards/` (the shared rules), `MANIFEST.schema.md` (the registry contract), `scripts/` + `tests/` (the store ops — the data layer's tooling — with the test suite), `CHANGELOG.md` (the dated change record), this README.
- **The instance** (`instance/`, per-user, private, gitignored): one person's whole data set — the records of who they are and what we know, plus the settings that tune the mechanism.

A new user is a new `instance/` (with its own `career-map/`) built by the Discovery hat. The hats never change per person. The mechanism is the product; the instance is the data.

```
career_coach/
├── AGENTS.md              # the one door — task → hat
├── README.md              # the journal — for humans
├── CHANGELOG.md           # the dated change record
├── MANIFEST.schema.md     # the registry contract — the concepts
├── standards/
│   └── STANDARDS.md       # shared rules — scantron, operating rules, voice, schemas, the store
├── hats/
│   ├── README.md          # the hat spec
│   └── <hat>.md           # six hats, each a strict SOP
├── scripts/
│   └── store.py           # the store ops — the data layer's tooling, the only writer
├── tests/                 # the store's test suite — synthetic fixtures, user-agnostic
└── instance/              # one person's data — private, gitignored
    ├── MANIFEST.md        # the registry — concepts → paths
    ├── profile.md         # who the user is (facts)
    ├── config.md          # the user's tunables (settings)
    ├── market-intel.md    # distilled external signals (dated, tagged)
    ├── db/                # the store — the data layer's system of record
    ├── career-map/        # the brain — identity, evidence, strategy
    ├── evidence-code/     # the receipts — agent-off-limits (standards)
    ├── resume/            # resumes + submitted Q&A
    ├── interviews/        # per-company game plans
    ├── social-media/      # surface specs
    ├── ledger.tsv         # the search record — the store's generated export
    └── logs/              # per-hat session logs — the store's generated export
```

## How it works

I wanted a single place to start, so AGENTS.md became the entry point. It selects the hat for the task. Each hat knows which context units it needs and what it must produce. It loads only what the work calls for, never the entire directory.

Shared rules live in standards/STANDARDS.md: the scantron, operating rules, answer voice, context-unit schemas, and the store — the data layer's system of record (the ops contract is in § The store). These belong to the mechanism, not to any particular user or instance.

The mechanism defines concepts; each instance provides a MANIFEST.md that maps those concepts to actual files. This keeps the mechanism independent of any instance's layout. It knows what to look for, not where a particular instance keeps it.

In the reference setup the work happens in an OpenCode session. The directory holds the pieces, AGENTS.md starts the process, and the selected hat loads what it needs. Context is deliberate: the AI doesn't read everything simply because it's available.

**Sessions are disposable.** A clean session—a fresh agent with an empty conversation—can reconstruct its full working context from files alone. AGENTS.md provides the entry point; the manifest and standards establish the environment; the hat's SOP defines the procedure; and the hat's last log row in the store records where work left off. The conversation is a workspace, not a record. Anything that matters is persisted at a run boundary, so a compacted or terminated session loses nothing that the files don't already hold. The next session simply resumes from the last recorded boundary.

**When to close a session and start fresh:** the signs of drift and the handoff duties are in `The session boundary` below. The short version: close at a clean finish or at the first signs of drift — the state lives in the files, not the conversation.

## The hats
| Hat | Job |
|---|---|
| Architect | Something is mis-placed, smeared, or will bias the next agent. Audit the mechanism. You name; after approval, you execute the batch |
| Sourcing | A new JD or batch. Apply/skip, resume call, Q&A, logging |
| Interview | An active company's interview. Build the game plan in the user's voice |
| Presence | The public surfaces. One voice, three registers |
| Strategy | The lane read, the placement call, "your instinct is off" |
| Discovery | Onboard a new user. Turn raw material into evidence and a career-map |

## Common operations

What to say, and which hat picks it up:

- "Here is a JD" (or a batch) → **Sourcing** — apply/skip, the resume call, the Q&A, the logging.
- "I have an interview at X" → **Interview** — the game plan, in your voice.
- "X answered — here is the outcome" → the outcome is logged through the store (`log-event` — the application status flip rides the op — plus the application hub README): an application-stage event by **Sourcing**; a round outcome by **Interview**, which on a confirmed rejection also runs the distillation.
- "Update my LinkedIn / GitHub / portfolio" → **Presence** — one voice, three registers.
- "Where is the search going? Should I keep pushing X?" → **Strategy** — the lane read, the placement call.
- "Something in the brain feels off" → **Architect** — the audit.
- "Set up a new brain" → **Discovery** — a new user's instance.
- "Here is an article / a signal" → the external-signal distillation (standards) — a durable rule or a dated `market_intel` line.

The agent-facing routing table is in `AGENTS.md`; this list is for the human.

## How the System Evolved

The system evolved by addressing problems as they surfaced. Each change clarified the separation between the reusable mechanism and the user’s data, reduced duplication, and made the agent’s behavior more predictable.

### 1. Separating the mechanism from the user

Initially, everything lived in a single session file: progress, preferences, rules, locations, salary, limits, and decisions. This was easy to start with but difficult to maintain. Information became mixed together, and a fresh agent had no reliable way to determine what was current.

The first change was to separate the **mechanism** from the **instance**. The mechanism defines the reusable system: the entry point (`AGENTS.md`), the hats, shared standards, and registry contract. The instance holds one user’s data and preferences.

This made the system reusable without carrying personal information into another user’s setup.

### 2. Replacing session memory with structured records

Once the separation was established, the session file was no longer necessary. Its contents moved to dedicated homes: progress to per-hat logs and the ledger, writing conventions to shared standards, file locations to the manifest, personal details to the profile, and limits to the relevant companies unit.

The agent now rebuilds its working context from the records relevant to each task rather than relying on a single file to remember everything.

### 3. Establishing a single source of truth

Distributing information across files solved the original problem but created a risk of duplication. When the same fact appears in multiple places, copies can drift apart.

The standards now define where each type of information belongs. Every durable fact has one canonical home; other files may reference it but should not maintain competing versions.

The same principle applies to the system’s architecture. The registry defines the available resources, while the per-user manifest maps them to actual file locations. The mechanism works with those references rather than depending on a particular directory structure.

### 4. Centralizing shared standards

As the system grew, its writing conventions, operating rules, answer voice, and context schemas needed a consistent home. These were consolidated into a shared standards file that every hat follows.

Instead of interpreting the same rules independently, each hat relies on the same definitions and focuses on its specific responsibilities.

### 5. Turning roles into procedures

Role descriptions alone did not make agent behavior predictable. They explained what a hat was responsible for without necessarily defining what information to consult, what steps to follow, when to involve the user, or what changes it could make.

Each hat was therefore developed into a standard operating procedure covering its role, working perspective, required context, sequence of steps, user decision points, write permissions, and expected output.

This replaced loosely defined responsibilities with an explicit process.

### 6. Removing personal assumptions from the mechanism

A later audit found user-specific details embedded in shared files, including a name, role, numerical values, employer, and project information. Anyone reusing the system could therefore inherit assumptions that did not apply to them.

These details were removed from the mechanism and replaced with references to instance data. The mechanism defines what information is needed and how to retrieve it; the instance supplies the values.

### 7. Separating personal settings from personal records

The final distinction was between **what is known about the user** and **how the user wants the system to operate**.

Previously, settings such as salary floors, application pace, and follow-up cadence were mixed into profiles, strategy documents, or shared standards. These are configurable preferences, not personal facts or universal rules.

The instance now separates its records—the career map and ledger—from its tunable settings, held in a single configuration file. The mechanism reads the configuration; the user owns and controls it.

The result is a system with clear boundaries: reusable behavior in the mechanism, personal records in their designated files, and user-controlled settings in one place.

### 8. Giving the data layer a system of record

The records of the search itself — every dated event, every thread's status, each hat's log — were hand-edited text tables. Text is easy to write and easy to corrupt: a field can be mis-structured, a personal detail can slip into a note that gets shared, an event can be logged without the state flip that follows from it, and drift between a record and the state it should imply is found only when someone audits the whole history.

The fix was to give the data layer a system of record: a small database reached only through named operations. Events are written through the operations; a wrong row is corrected in place (`update-event`) or removed (`delete-event`), with the db commit and the run log as the audit trail. Thread state is derived from events, never set by hand. The operations refuse personal patterns at write time, and the old text tables became generated exports — regenerated from the database, never hand-edited, so the file on disk is never stale. A stored drift check compares the narrative state files against the thread states, so the state-versus-record class of drift is a command, not an audit.

The narrative layer — the identity, the evidence, the strategy, the interview hubs — stays in files. The store owns state; the files keep the thinking.

### 9. Making relationships first-class

The career map — the evidence, the skills, the resume, the roles — lived in markdown, and the relationships between them lived as free-text cross-references. Fine while a human was reading it. For the agent, a relationship was only as queryable as a grep: "which skills does this achievement demonstrate" meant re-reading the files, and a link an agent had drawn could not be told apart from a fact the user had stated — nothing on a relationship said who put it there, or whether the user had confirmed it.

The fix extended the store with the knowledge layer: the career entities (person, company, role, project, skill, achievement, evidence, document), typed junction tables carrying the relationships, and a governance state on every row. A row written by an AI is born flagged; the only path to verified is the user's explicit op. And nothing is ever deleted — a rejected row is marked, and the history stays.

The directives got the same treatment. A run's live instructions used to be prose in the hat's last log row — restated, drifted, re-applied out of scope. They are now rows: scoped, expiring, withdrawn on one flip. A run's working set is a derived query over those rows, and a drift check flags a directive that is still sitting in prose, pointing at a dead thread, or past its window. The log row now names the current task and points at the working set; it never restates the directives.

The markdown stayed. The rows are the queryable index on top of it — the files keep the thinking, and the store now owns the relationships too.

### 10. Drawing the documentation boundary

The build that added the knowledge layer came with its working documents: the architecture consultation that became the build's spec, and the task plan that executed it. While the mechanism was unbuilt, the spec was the forward contract, so it was tracked. Once the build landed, the contract lives where the product lives — the schema in the code, the ops contract in the standards, the behavior rules in the hats. What remained was a frozen consultation standing next to the living contract it once described: drift waiting to happen, and owner working material in a pushable tree.

The boundary now matches what the root design docs already established: design, consultation, and planning documents live under `docs/` and are gitignored — never tracked. The tracked tree is the product: the hats, the standards, the store tooling, and the record of what changed. And the why — why each piece exists, which failure class it prevents — lives in this journal, edited to the present. A deliverable is read once; a journal is read every time someone asks why.

### 11. Unifying the operational layer

The operational layer was still the first model: a ledger of strings and a derived table of thread states, sitting beside the entities the previous build added with nothing able to reach them. An application was a loose company + role pair in text; an event could not be pointed at; and a directive scoped to an application pointed at a table the new model had no entity behind. Two records of the same application stood side by side, and only one of them was a queryable row.

The application became the entity. The ledger rows now key on it, and the live status is a view generated from those rows by the flip table at every open — no one can hand-set it, and a re-apply flips a rejected application back to submitted on the same row. A status-setting event creates or reuses the application in the same atomic op, and the operational writes sit on the entity: contact, job opening, application, interview round, interaction — the same create-or-verify discipline as the knowledge layer. A one-shot migration moved the existing database: every row copied with its identity, the directive scopes remapped onto the new applications, and the ledger's raw rows verified byte for byte before the old tables were dropped — the third-party-safe ledger came out of the migration exactly as it went in.

The legacy tables are gone from the schema, and "thread" in the store's sense is "application". The ledger's bytes are the proof.

### 12. Bounding the analytical read

The knowledge rows existed, but reaching across them was unbounded. A question that joined entities — which achievements demonstrate a skill, which evidence supports them — still meant pulling whole tables and filtering in the head, and nothing stopped a quick look from becoming an exhaustive sweep.

The question became a plan. The analytical read path is a validated plan — an entity, filters, and up to three typed-relationship steps, or a full-text search — executed by a service against a whitelist of entities, fields, and typed relationships, on a connection that is read-only against the file. Parameterized only. Capped. No free-form SQL. The results are bounded rows, each row citing the entity and the id, and the envelope reports where the cap bit — the per-stage funnel. A full-text index over the named text columns (no contact email, no person row) is derived state — rebuilt like the status view (entry 13 makes the rebuild conditional on change: the every-open drop/create is the race, not the intent). The analytical hats retrieve first, then reason over the cited set. And a recommendation that cites no record ids is invalid output.

The plan is the only input, the connection the service uses cannot write, and every result row carries the id a recommendation can name. A read that cannot be made unbounded is the proof.

### 13. Making the record survive its own writers

The audit found the data layer breaking in three classes, and each class had already been paid for. The store crashed when two operations opened it at once — the derived state's rebuild interleaved a drop with another connection's create — and a diagnosis made in a session that ended before it could be recorded left the same crash class to recur on the next parallel batch. An event whose outcome set no status was written without the application link, so every application-scoped read — the status view, the working set, the walk from the application — was structurally blind to it, and the one path that could see it was an op whose input format was not in the contract. And the flip's vocabulary, the one a cold session needs to classify a real event, lived in code, not in the standards.

Each class got a fix in the shape of the class. The connection now arms the busy timeout, and the derived state — the status view, the full-text index — is rebuilt only when its definition or its indexed data changed: the guard is a hash stored in the database, and the rebuild is serialized under the write lock, so concurrent opens wait their turn instead of interleaving. Events link to their application whenever the company + role matches — neutral outcomes included; the application is still created only when the outcome sets a status — and a one-shot repair op backfills the orphaned links, touching the link column only, so the ledger's raw rows come out byte for byte as they went in. The plan format is in the contract: the standards row carries a minimal runnable plan, the op prints the same plan on demand, and a doc test executes the contract's example against a fixture database, so the contract, the flag, and the test cannot drift apart. The flip prose names the complete outcome vocabulary — the neutral set included — plus the assessment convention, so a cold session reads the rules instead of grepping the code. And the operational layer is keyed on the posting itself: the job opening's natural key is company + title + link, the log op carries the link and attaches the posting to the application in the same op, and the sourcing loop checks a posting's link against the store before calling it fresh.

The concurrent-open stress test that reproduced the crash passes; the orphaned events are linked with the ledger export byte-identical to before the repair; and the contract's own example plan executes as written. A record that survives its own writers, and a contract a cold session can run on the first read, is the proof.

### 14. Resolving the pre-check at the posting, not the title

The pre-check could see the name and the title of every application, but not the address of the posting behind it. The data was in the store — the event's link, the posting's link, both attached — but the read the pre-check fired never printed either, so a same-title posting at the same company read as a new application, and the confirmation that is really the user's call (is this the same position?) never happened: the agent decided from the title, and the user had to catch the duplicate.

The read now carries the confirmation line: the posting's url and the applied date(s) ride the same status op the pre-check already fires. And the rule names the step the read enables — whenever a live application's role matches the new posting's role, the agent pushes the prior thread to the user (company, role, url, applied date(s)) and holds until the user says whether it is the same position. A title match is not a posting match; the user confirms on their end, at the URL level, in every case.

The suite gates the line: single application, no-url, re-apply with two dates, and the legacy attached-posting shape.

### Where it stands today

The system is built on a small set of governing principles:

- **Clear separation of responsibilities:** The mechanism defines how the product works, the config defines how it behaves for a specific person, and the records define who that person is.
- **One authoritative home for every durable fact:** Information has a single source of truth rather than being duplicated across files.
- **Manifest-driven file resolution:** File locations are resolved through the manifest. The paths shown in the hats are the default layout for reference; the user's manifest is authoritative.
- **Shared standards across every hat:** Common rules live in the standards and apply consistently, regardless of which hat is active.
- **Explicit procedures and boundaries:** Each hat follows a defined procedure with clear decision points, write boundaries, and output requirements.
- **Purpose-built continuity:** Progress and continuity are maintained through the store — the dated events, the derived application states, the per-hat log rows — not accumulated in a catch-all session file. The text tables are its generated exports.
- **Files as the source of state:** Sessions are disposable; the files are authoritative. A fresh agent session reconstructs its full working context starting from `AGENTS.md` (the manifest, the standards, the hat's log).

Together, these principles are designed to keep the system coherent as it grows. New capabilities should extend the existing structure, not create competing sources of truth, blur established boundaries, or introduce additional rules for the agent to reconcile.

## Where state lives

The data layer's system of record is the store: one database holding the dated events, the applications (the entities the events key on), the application states (derived from the events, never hand-set), the derived full-text index, and the per-hat log rows. The named operations in `standards/STANDARDS.md` § The store are the only writer; everything else reads.

- the store (the `store` concept, resolved by the manifest; by default `instance/db/`) — the system of record.
- `instance/ledger.tsv` — the search record. A generated export of the store's events: regenerated at the end of any run that wrote events, never hand-edited.
- `instance/logs/<hat>.tsv` — each hat's work and handoff notes. A generated export of the store's log rows.
- `instance/config.md` — the user's tunables: floor, pace, follow-up cadence, claim duties.
- `standards/STANDARDS.md` — the shared rules.

The narrative state — what is pending at a live application, what happened in the room — stays in the dated hub files: the store holds the factual, dated record, and the hub's live state is checked against it (the `divergence` op).

This separation allows the system to resume work without relying on a single session file. Each surface has a defined purpose and serves as the reference for its own category of information.

## Setup

The mechanism runs on any agent harness. Reference setup: a local model served through [llama.cpp](https://github.com/ggml-org/llama.cpp), [OpenCode](https://opencode.ai/) as the agent, and [Superpowers](https://github.com/obra/superpowers) for structured development workflows.

Requirements:
- `llama.cpp` serving a compatible local model
- OpenCode configured to connect to it
- Superpowers installed and available
- `python3` (stdlib only) — the store ops and the test suite

```
cd /path/to/project
opencode
```

Humans start here; agents start at `AGENTS.md`.

Running a model locally keeps inference inside your configured environment, but it does not make the whole workflow offline — plugins, external services, and other integrations may still reach remote systems depending on their configuration.

## Testing and evaluation

AI output is not self-verifying. A model can produce plausible reasoning, convincing tests, and code that passes every check while still being wrong. Tests written by the same model may reproduce the assumptions that led to the mistake.

Evaluate the reasoning, not just the result. Challenge assumptions. Look for counterexamples. Check edge cases, failure paths, and data integrity independently. Ask what evidence would change the conclusion, and distinguish what has been verified from what merely seems likely.

Evaluate the interaction, too. A model can misunderstand the task, project intentions onto the user, or become attached to an interpretation that no longer fits the evidence. When its behavior feels off, don't automatically compensate by explaining yourself more carefully. Re-examine the assumptions and the mechanisms shaping the response.

A passing test is evidence, not proof. A confident explanation is a hypothesis, not verification. Keep testing both the work and the reasoning that produced it.

The mechanism's own tooling carries a machine-checked core: the store's test suite (`tests/`, synthetic fixtures only) runs with `python3 -m unittest discover tests` and in CI (`.github/workflows/ci.yml`). The discipline above applies to everything the AI produces that the suite cannot see.

## The session boundary

A session is a working context, not a source of truth. As it grows, old assumptions, abandoned approaches, and outdated references can persist long after the underlying reality has changed. The model may remember what was true without recognizing that it no longer is.

The same drift can happen in its understanding of the user. A tentative inference becomes an assumed preference. An isolated reaction becomes a personality trait. A mistaken interpretation starts shaping every subsequent response. The model then reads new evidence through a projection of its own making.

Know when to stop and start fresh. Begin a new session when the task changes substantially, the context becomes cluttered, the reasoning starts to loop, or the interaction repeatedly misses the mark. Before handing off, preserve verified facts, current state, unresolved questions, and explicit constraints. Keep inferences separate from things the user has actually said.

A fresh session is an opportunity to re-establish the facts, not an excuse to discard useful history. Carry forward what is supported. Reconsider what is merely assumed.

## The audit habit

Drift accumulates in code, documentation, context, and the model's understanding of the user. A pointer to a file that has moved. A state marker that has aged. A decision copied into multiple documents until the versions disagree. An assumption about the user's intentions repeated until it passes for fact.

This is data smear, and it compounds. Each new session can inherit the residue of the last, mistaking accumulated drift for ground truth.

Audit on a rhythm, not just when something feels wrong. After a large batch of changes. When the task changes direction. Before handing work to another session. Whenever the code, the reasoning, or the interaction feels off.

Check claims against the repository. Check interpretations against what the user actually said. When the model repeatedly misses the mark, examine the mechanism producing the behavior: the instructions, the context, the evaluation criteria, or the handoff process. Correct the mechanism instead of endlessly correcting its latest output.

Don't turn a temporary inference into a permanent rule. Don't make the user adapt to a faulty model of them. When the evidence contradicts the model's understanding, update the understanding.

The audit is cheap. A smeared brain is not.
