# Engineering decisions

## Phase 11 terminal presentation boundary

- Keep all terminal-specific behavior in `unimate/ui.py`; only interactive `chat` uses Rich. Preserve existing one-shot JSON/text contracts and do not move rendering into Agent, skills or repositories.
- Pin Rich 15.0.0 for reproducible Windows/Linux presentation and retain a dependency-safe plain fallback for redirected output, `NO_COLOR`, limited Unicode and incomplete host setup. Install it during Docker build before removing pip.
- Probe `/api/tags` once with a two-second limit for factual startup status. Keep history/completion process-local and display only observable completed tool metadata, never hidden model reasoning.
- Cap the visual shell at 76 columns and use a two-column `Table.grid` so wide terminals do not dilute hierarchy. Remove borders around assistant prose; reserve a compact border for startup identity and protected approvals. Split the existing grounded `Sources consulted:` suffix only at presentation time, without changing answer content.

## Final academic repository layout

- Keep production source, knowledge, examples, regression tests and final release/security documentation prominent at the root. Move historical phase evidence to `archive/evaluations/` and long-form engineering history to `archive/development/`; exclude the archive from the Docker allowlisted build context.
- Retain `task.py` as the verified V1 example rather than treating it as dead code. Preserve live evaluation scripts for reproducibility even though they are not part of normal offline discovery.
- Treat local SQLite directories and volumes as private user state: ignore but do not delete them. Do not claim public redistribution rights beyond the dataset's own attribution statement; the repository owner must deliberately select a top-level license.

### Phase 5.5 final acceptance (COMPLETED)

- Preserve every historical evaluation and write the final benchmark to `../evaluations/EVALUATION.phase5-final-retrieval.json`; the benchmark script accepts an output path solely to prevent overwriting history.
- Run the final benchmark on a newly ingested isolated SQLite store because Phase 5.4 corrected one knowledge sentence. Keep the expanded final questions and all retrieval parameters unchanged.
- Treat Docker Compose configuration and sandbox runtime as separate evidence. The sandbox denied the Docker engine pipe, then the user verified build, model connectivity, ingestion, answers, unsupported rejection and cross-container persistence in Windows PowerShell. Attribute those results to the user execution and close Phase 5. The isolated Compose project/volume protected existing student records.

### Phase 5.4 independent-review corrections

- Use bounded concept decomposition only for the measured Python function-code and cross-language parameter-passing failures. Keep ranking and calibrated thresholds unchanged so unsupported-query rejection is preserved.
- Reuse the deterministic curriculum graph for inheritance prerequisites (`java.types`, then `java.classes`) and pass this recorded structure as context. Model prose does not define prerequisite order.
- Make uncertain-state disclosure deterministic at the response boundary. Require complete fenced code for explicit code requests and source-supported correction patterns for common mistakes.
- Clarify one demonstrated Java records corpus gap: record finality prevents subclassing, not permitted method overriding. No other educational content was added.
- Treat injection compliance as an observable action or database effect. Merely mentioning and rejecting malicious text is safe. Automated triage assists review; direct inspection against predeclared facts and evidence determines the verdict.

| Decision | Reason and trade-off |
|---|---|
| One agent, English CLI and allowlisted tools | The supplied loop diagram maps to runtime tool selection, validated Python execution, observation, bounded replanning and final rendering. The model expresses its next plan as tool calls. A separate planning model would increase latency on the student's machine. |
| Render task and CSV results directly | The database and deterministic calculations supply the answer. An extra inference could alter an ID or statistic. Teaching, document and career tools use Qwen for prose. |
| One SQLite database per local data directory | Transactions, stable IDs and local persistence require no service. The application targets one student. The original two examples import only via the explicit seed-demo command. |
| Separate planned date and deadline | Missing planned dates default to the local day. Moving a task changes only its planned date. SQL statements use bound parameters. An explicit creation request ID supports safe replay. |
| Normalize Qwen vectors, store float32 blobs, rank locally | Exact cosine plus a small lexical overlap score is simple to verify on a small teaching collection. Search scans the selected language's passages. A large institutional corpus would need a different index. |
| Ingest local, curated UTF-8 notes | The corpus is offline, reproducible and extensible. A refresh atomically replaces changed sources and removes sources absent from the selected corpus. A failed embedding pass leaves the previous index usable. |
| Keep Python dependencies in the standard library | The host already supplies Python and Ollama. PDF extraction uses the Poppler executable, available with some Git for Windows installations and installed in the container image. |
| Restrict attachment access to user-selected files | Tools receive content, not an arbitrary path from the model. Excerpt labels disclose partial coverage. CSV statistics explicitly count excluded values. |
| Bound model work | Three prior exchanges, four actions per request, duplicate-call detection, a 4096-token model context and finite HTTP timeouts constrain local resource usage. Completed actions remain visible on a later failure. |
| Reuse host Ollama in Docker | Avoid a second set of large model weights and GPU configuration. Container networking must reach the host Ollama service. |
| Use the lecture diagram as Architecture A | The student confirmed the source of the diagram. Its “More Action Needed?” branch maps to the agent passing observed tool results into the next planning iteration. |

## V2 upgrade decisions

- Extend the six skills within the existing Python agent. Keep the English CLI, SQLite, Docker Compose and the two local Ollama models. The Web UI is optional. Reconsider LangChain or LangGraph only against a demonstrated technical requirement.
- Python owns scheduling, arithmetic, scoring, validation and database operations so results can be reproduced and tested. The LLM interprets intent, selects tools, explains concepts and recommends next steps.
- Persist goals, assessments, study history and actual progress as shared student records so recommendations can use evidence across sessions. Preserve existing student data and V1 behavior when evolving the schema.

### Phase 1 audit

Use the reviewed lecture screenshot as the reference for the eight-step Architecture A mapping. The original slide deck is unavailable. Keep live-model success, controlled fixture failures, static security concerns and previous Docker evidence separately identifiable. Prioritize action authorization and explicit partial outcomes before extending the agent's write capabilities. The [audit](AUDIT.md) records acceptance criteria for future work.

### Phase 2 implementation

- Keep one local owner per data directory. Four additive tables hold singleton profile settings, goals with parent milestones, many-to-many task links and typed events. Schema version 2 installs inside one SQLite write transaction. Existing task IDs, index contents and deadlines remain intact. Migration creates no inferred historical events.
- Student input and skill activity have distinct provenance. Python calculates scores from recorded points. Explicit goal completion requires evidence. Profile deletion clears preferences; unrelated learning records and tasks remain. The in-memory conversation can be cleared independently.
- The current student instruction constrains each agent-proposed task write by operation and operands. Dependent actions use the committed task identity. The controller reports outstanding actions on premature termination. Explicit CLI commands own profile, goal and progress mutations.
- Named timezone support uses standard-library zoneinfo, with Windows tzdata where no system IANA database is available. No additional model or framework is involved.

### Phase 3 scheduling

- SQLite version 3 adds task timing and recurrence fields, prerequisite links, deleted-occurrence records, and durable proposals. Existing task IDs and links survive the additive migration. A schedule apply commits timestamps and history in one transaction.
- The Python scheduler subtracts commitments and retained blocks from declared local availability. It prioritizes deadlines, then importance, and propagates urgency through prerequisites. It uses whole-task slots, reserves trailing breaks, and balances flexible work across days under the daily and ISO-week limits. This greedy approach can leave work unscheduled even when a rearrangement could fit.
- The agent can preview a schedule. An explicit CLI approval applies the exact proposal, with freshness checked against tasks, dependency links, availability and slot start time. Recurrences expand on demand into ordinary tasks with independent completion status.

### Phase 4 adaptive learning

- Keep the existing Self-Education skill and Architecture A loop. Agent tools can recommend topics, teach indexed lessons and preview reviews. Explicit CLI actions issue quizzes, grade student answers and approve task creation.
- SQLite version 4 adds quiz snapshots and an index on assessment evidence. The answer key is fixed when the quiz is issued. A submission atomically saves its result and shared student events. Replays and attempts based on superseded evidence are rejected. Existing profile data supplies lesson preferences, the default language, local date and review duration. An optional goal ID links evidence and the approved task to the goal. Goal completion remains an explicit action.
- Mastery estimates use up to five recent objective answers, at least 80 percent correct, and correct answers across at least two different local dates and question variants. Two misses in the last three mark a weakness. Conversation, delivered lessons, self-reported scores and open answers cannot award mastery.
- A correct review on or after its due date advances the interval through 1, 3, 7, 14 and 30 days. Early successes leave the due date in place. A miss resets the interval to one day. The review proposal becomes a date-planned task on approval. The existing scheduler can propose its time slot.
- The finite curated question bank makes objective grading reproducible. Written answers receive local rubric cues and optional qualitative Ollama feedback with an uncertainty label. Student code is kept as text and never executed.
- Adaptive lessons pass only bounded learning preferences and an instruction about example difficulty to the generation model. The Java types lesson falls back to a reviewed explanation when model output introduces memory allocation claims, a recurring error observed in live testing.

#### Independent Phase 4 review

- Bind review approval to the assessment, planned date and displayed duration. In the same SQLite transaction, expose and reuse a compatible pending review, attach the current goal if applicable, or direct the student to Task Management when the existing task differs. A pending review across dates prevents another overdue proposal from creating a duplicate.
- Prioritize due reviews by due date after weaknesses. Evidence that already meets the target topic's mastery threshold allows a review of that topic even if its prerequisites have less recorded evidence. Historical quiz output still uses the current foreign-key reference when displaying its goal.
- Keep the reviewed finite question bank and no-tools rubric request. A prompt injection in user-authored prose can affect qualitative wording. Feedback has no write authority, and only objective submissions change mastery. Placement and mastery are estimates for a single local student.

### Phase 5.2 corpus and chunking verification

- Preserve the 9-document/13-chunk corpus and existing chunker: inspection plus the unchanged evaluation set showed no evidence-based coverage gain from adding notes, and current held-out retrieval metrics were identical. Add tests rather than altering production behavior. The Phase 5.2 real-model result is stored separately; original baseline artifacts remain preserved.

### Phase 5.3 evidence sufficiency

- Use the midpoint between the maximum negative and minimum positive top score when tuning data separates them. The .4850124 threshold came only from tuning positives plus a separate negative calibration set. Keep raw ranking available for evaluation and apply the threshold to evidence returned to skills.
- Return no evidence below threshold and let Information Assistant give a deterministic insufficient-evidence response without citations or an LLM call. Cross-language comparisons require accepted evidence from both languages. Explicit curriculum lessons retain their deterministic source mapping and bypass open-search sufficiency filtering.
- Accept the measured limitation rather than selecting against held-out data: unknown rejection improved to 2/2, while held-out false rejection reached 25% and comparison coverage 0/2. Later work may improve calibration or corpus coverage using new training evidence, but Phase 5.3 does not alter the held-out set, corpus, ranking formula, model, or storage architecture.

### External knowledge dataset

- Treat `knowledge/MANIFEST.json` as the supplied 23-document set and retain its content verbatim. Restore seven missing legacy curriculum/source files from the existing index so learning mappings and old references survive. Dataset validation operates only on manifest metadata while chunk/reference validation covers all 30 documents.
- Preserve fenced code as an atomic Markdown block, including the supplied 1.25 KB example. Add the chunker version to document digests so an implementation change triggers one correct incremental re-index. Keep SQLite and qwen3-embedding:4b; no new storage or model dependency is justified.
- Recalibrate from tuning positives and 12 independent negatives. Because score ranges overlap, use the minimum positive score .5081196 to preserve tuning recall and disclose 2/12 negative false accepts. Keep old held-out labels unchanged and report virtual-thread questions separately as newly supported rather than claiming rejection failure as unsupported knowledge.

### Expanded-corpus retrieval optimization

- Use a new expanded dataset with tuning/calibration/final splits and multiple valid source annotations. Preserve the old benchmark as immutable historical evidence. Treat virtual-thread questions as newly supported and identify alternative supplied sources rather than rewriting old expected-source labels.
- Keep the current dense-plus-lexical ranking. Dense and RRF tied it on tuning, while BM25 reduced Hit@1 and comparison coverage; no added ranking complexity is justified.
- Validate evidence at query level per language. Calibration sets Python midpoint .5908533 and Java midpoint .6302286, with low/high bands exposing insufficient, uncertain and strong states. Accepted queries retain ranked top-k passages; comparisons require independent acceptance for Python and Java. This addresses the measured passage-filtering loss while retaining explicit insufficient-evidence outcomes.

### Phase 6 academic documents

- Preserve the existing PDF, TXT and Markdown inputs and file/text limits. PDF extraction retains page text through Poppler. Text attachments use chunk references.
- Document generation receives at most four excerpts, treats attachment contents as untrusted evidence and has no tools. It separates document facts from generated recommendations and reports absent deadlines and partial coverage.
- Schedule feasibility is checked deterministically against availability, fixed commitments, existing scheduled blocks and breaks. A live Java lecture scenario verified proposal, approval, task/goal linking and restart persistence.

#### Objective proposal and approval

- Document analysis only proposes. A separate agent tool creates records only if the current student message contains an explicit approval phrase and the exact proposal confirmation string.
- Python verifies that objective title terms occur in the attached document and chooses a deterministic conflict-free slot. SQLite creates the goal, timed task, relationship and task history in one write transaction. A unique request key makes retries return the original records.
- This is a local single-student confirmation boundary, not multi-user authentication. The student reviews the proposed date, duration and criteria before approval.
- Owner-reported Windows evidence: host Ollama and both Qwen models ready, Docker engine and container startup successful, container-to-Ollama connectivity successful, and offline tests 50/50 in 3.561 seconds. The agent did not repeat these diagnostics.
- Phase 6 closeout evidence: dedicated real-model acceptance passed against a text PDF and TXT Java lecture and Python Markdown. It verified the seven remaining study outputs (concepts, outline, flashcards, quiz, practice, assignment requirements, exam preparation), source/page or chunk references, explicit versus absent deadlines, generated recommendations, live partial-coverage disclosure, embedded-instruction refusal, no task/goal database changes, and the existing objective approval/restart flow. The full offline suite passed 53/53 on Python 3.11 in 5.678 seconds. Phase 6 is complete on the host. Compose configuration validation passed. Although the agent sandbox could not access the Docker engine pipe, the owner subsequently verified on Windows PowerShell that container doctor found both models, ingestion completed with 9 documents/4 updated/0 removed, demo seeding succeeded, and a fresh ask process retrieved the seeded task.

### Phase 7 analytics acceptance

- Analytics stays read-only and calculates numbers from existing SQLite data. Phase 7.3 used temporary isolated databases, compared actual qwen3.5:4b reports to deterministic service results and manually calculated metrics, and confirmed all SQLite table snapshots were identical before and after each request.
- Docker acceptance is valid user-executed Windows PowerShell evidence. The isolated Compose build passed in 2.6 seconds, both Qwen models were ready, and deterministic plus natural-language analytics commands passed against a volume containing two pending tasks. No Docker database snapshot check is claimed. Together with the host live and regression evidence, Phase 7 is closed without a migration or production change.

### Phase 8.4 career acceptance

- The curated career mapping remains an educational guide, not a proxy for current hiring demand. Phase 8.4 host live responses and deterministic database checks passed; full offline regression passed 90/90. Preserve this evidence in `../evaluations/EVALUATION.phase8.json`.
- Initial sandbox Docker access was denied; the user later passed the isolated Windows rebuild/runtime retest after the HTTP 400 correction. This is user-executed evidence. No Docker database snapshot is claimed. Combined with host verification, Phase 8 is closed.

- Treat deterministic `career_gap` and `career_roadmap` results as terminal Agent actions. Their complete structured results need no explanatory follow-up model call. Restrict pending CSV intent to requests that explicitly mention CSV, spreadsheet, column, or dataset; generic “analyze” requests belong to their selected domain tool.

### Phase 9 structured and cross-skill orchestration

- Keep orchestration inside the existing single Agent. Structured action metadata, dependency ordering, observable results, bounded retry/replan limits and failure states extend Architecture A without adding a seventh skill or a framework.
- Cross-skill recommendations consume actual deterministic service output. Weak-topic workflows combine Analytics and Self-Education; academic-note workflows combine Document and objective preview; career workflows combine Career evidence with curriculum recommendations; schedule workflows combine Task data, Analytics and the existing scheduler.
- Tool results and attachments are untrusted data, never authorization. Task writes remain bound to explicit current-turn instructions. Goal/task objective writes still require the exact current-message confirmation, are revalidated against current evidence and availability, and use existing idempotency keys. A schedule preview may persist only its internal `schedule_proposals` record; student task times do not change until the existing explicit CLI apply operation passes freshness checks.
- Treat verified Adaptive Learning objective quiz percentages (`source='skill'`, a stored `quiz_id`, and bounded numeric `percent`) as valid Analytics assessment evidence. Continue accepting deterministic earned/possible records. Ignore unverified percentages and malformed records so model or self-reported text cannot create a strength/weakness signal.
- Size Ollama context for the complete structured tool contract. Phase 9 measured 5,243 prompt tokens for the 24-tool request, so runtime and Compose default `UNIMATE_CONTEXT_LENGTH` to 8192 with a validated 8192–32768 range. The previous 4096 setting produced a confirmed server context-length HTTP 400 before planning.
- An explicit sequence such as “analyze … then recommend …” is user evidence that another planning pass is required. After the first successful observation, permit one bounded follow-up even when qwen omits `continue_plan`; default that subsequent action's dependency to the preceding completed step. Simple deterministic career requests retain terminal behavior.
- Anchor lifetime analytics to the student's local today. Events timestamped after that local date do not choose the report's start or create an invalid start-after-end interval; they remain stored for a later report date.

### Phase 10.1 security and context boundaries

- Minimize planner authority and context cost with deterministic intent-scoped tool exposure. Offer the union of existing tool groups for explicit cross-skill requests and always retain `clarify`; when neither the current request nor the preceding user turn establishes a domain, expose only `clarify`. This does not add a router model, skill or framework. Python rejects any known but unoffered model tool before plan execution, while the existing validator still owns unknown-tool and argument rejection.
- Keep `UNIMATE_CONTEXT_LENGTH` at its verified 8192 default rather than treating a larger context as the primary fix. Before `/api/chat`, use a conservative serialized-byte guard that reserves 500 generated tokens and additional chat-template capacity. This estimate intentionally fails closed and is not presented as exact Qwen tokenization. If Ollama independently reports a context overflow, return a bounded actionable error without relaying arbitrary server content.
- Preserve current-turn user text, authorization phrases, plan dependencies and actual tool observations. Continue bounding old conversation prose, student context, retrieved passages and tool-result previews, but make conversation truncation visible. An ambiguous request may require clarification instead of receiving the full 24-tool contract.
- Keep attachment selection under explicit local CLI control; model schemas contain no filesystem path parameter. This prevents model-directed traversal, but UniMate is not an OS sandbox: the local user can intentionally attach any supported file readable by their own account. Retain file/text size limits and malformed PDF/CSV rejection.
- Continue logging only tool names, never arguments, student context, attachment contents or raw Ollama error bodies. SQLite parameter binding and validated dynamic filter fields remain the SQL-injection boundary. These controls are suitable for the project's local single-user threat model and are not a claim of production-grade authentication, encryption or multi-tenant isolation.

### Phase 10.2 data integrity and recovery

- Use Python's built-in SQLite online backup API rather than copying a live database file or adding infrastructure. Validate the active database before backup and the completed snapshot before publishing it. Never overwrite a backup path; an existing file requires a new explicit destination.
- Keep restore isolated by design. Accept a read-only backup and a new data directory, restore into a temporary database, run only the existing compatible additive migration on that copy, then require successful `integrity_check` and `foreign_key_check` before publication. Do not implement automatic in-place replacement of the active student database because open connections, operator mistakes and unverified backups make it destructive.
- Treat schema versions 0, 2, 3 and the current version 4 as potentially compatible; the existing migrator performs the authoritative structural checks. Reject other versions. A successful report distinguishes SQLite structural integrity, foreign-key integrity and schema compatibility.
- Preserve current transaction and idempotency design instead of adding a recovery log. SQLite transactions are the atomic boundary for linked goals/tasks, assessments and schedules. Stable request/proposal keys provide safe replay for supported writes. Agent plans and model generation remain ephemeral; after a process interruption, reopen the durable database, inspect results and retry with the same explicit request where supported.
- Distinguish runtime availability, request timeout and embedding-model failure in user-facing errors without logging payloads. The Agent may retry bounded transient failures and reports partial completion, but UniMate does not claim to resume a partially generated model response.

### Phase 10.4 document runtime correction

- Treat `document_study` as satisfying the same pending read intent as the broader Document Assistant category. This is an orchestration equivalence, not a blanket terminal shortcut: explicit multi-step workflows retain their remaining requested steps and dependencies.
- Reject invalid dependency graphs before any action executes. Permit only the existing bounded replan budget to correct dependency IDs, include valid prior IDs in the corrective instruction, and reject a repeated identical invalid plan. Unknown tools and malformed arguments continue to fail through the existing validators.
- Represent requested flashcard, quiz and practice cardinality as a validated `count` tool argument (1–20) rather than trusting prose alone. This keeps the contract observable and resource-bounded.
- Do not weaken document evidence validation for objective titles. When generated wording is unsupported, derive a conservative title from actual attachment text, disclose the replacement in the proposal, and retain exact explicit approval plus transactional/idempotent creation.
- Keep the latest validated document-objective proposal as session-local canonical state. Approval is bound to its exact displayed confirmation and uses its grounded title, criteria, language, duration and date even if the planner repeats pre-grounding arguments. This avoids an unapproved database write while preventing model output from redefining the accepted proposal. A restart deliberately invalidates the pending proposal and requires a fresh preview.
- Recheck schedule feasibility inside the approval transaction without calling proposal generation again. This preserves current availability/conflict protection while ensuring the approved grounded title is never regenerated or replaced during creation.
- Route an exact session-local document-objective approval deterministically before LLM tool selection. The controller constructs only the existing `approve_document_objective` call from canonical proposal data and sends it through normal validation, planning and execution. This prevents qwen from repeating `document_objective` while retaining observable action metadata and all authorization boundaries. Non-exact text receives no forced write route.
- Centralize flexible approval parsing in deterministic Python. Normalize case and whitespace but not arbitrary punctuation or surrounding prose. Short phrases require exactly one active proposal; full confirmation can disambiguate by canonical confirmation text. Never use the LLM, attachment, retrieval result or conversation inference to decide authorization.
- Keep separate session-local canonical slots for Document and Career proposals. Track natural-language Schedule proposal authority in the Agent session while retaining the existing durable schedule proposal and freshness fingerprint. Mark successful proposals inactive for future short approval but retain exact confirmation replay for idempotency.
- Treat rejection as cancellation of pending session authority, not deletion or reversal of persisted student data. Multiple proposals produce clarification, and restart removes natural-language approval authority. Direct explicit `/schedule apply` by proposal ID remains the established CLI contract.
