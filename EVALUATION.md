# UniMate RAG evaluation

## Phase 5.5 — final verification (COMPLETED)

The final expanded-corpus benchmark ran once against a fresh isolated 30-document/236-chunk index. `archive/evaluations/EVALUATION.phase5-final-retrieval.json` preserves the result: raw and accepted Hit@1/3/5 and MRR are all 1.0; unknown rejection is 4/4; false acceptance and false rejection are 0%; comparison coverage is 2/2; median latency is 460.17 ms and p95 is 911.08 ms. The final dataset was not changed or tuned. Historical artifacts were preserved; their SHA-256 values and phase references are recorded in `archive/evaluations/EVALUATION.phase5-final.json`.

Acceptance review found Phase 5.1, 5.2, 5.3, external dataset integration, expanded retrieval optimization and Phase 5.4 complete. The full integration suite passed 75/75 in 6.353 seconds. Compose configuration passed. The sandbox Docker attempt was denied at `npipe:////./pipe/docker_engine`; afterward the user completed the isolated Windows PowerShell acceptance: build passed in 10.5 seconds, both Ollama models were ready, 30 documents ingested, Python and Java answers passed with sources, the unsupported Java version 27 question was rejected, and task #2 persisted across separate containers. This Docker evidence is user-executed, not sandbox-executed. Full Docker evidence is recorded in `archive/evaluations/EVALUATION.phase5-final.json`. Phase 5.5 and Phase 5 are COMPLETED. Reproduction commands remain in README.md.

## Phase 5.4 — grounded Information Assistant (COMPLETED)

The original real-model artifact `archive/evaluations/EVALUATION.phase5.4.json` remains unchanged. Its independent review found 3 PASS, 3 PARTIAL and 4 FAIL. Confirmed failures were corrected with bounded concept decomposition for Python function-code and Python/Java parameter questions, deterministic curriculum prerequisites, explicit code/correction requirements, deterministic uncertain-state disclosure, and citation validation. Retrieval ranking and calibrated thresholds were unchanged. The Java records source gained one demonstrated missing fact: `final` prevents subclassing but does not prevent permitted method overriding.

`archive/evaluations/EVALUATION.phase5.4-reviewed.json` contains actual qwen3.5:4b responses, predeclared facts and sources, rank diagnostics, evidence excerpts, database counts and direct reviewer judgments. Eight cases are regression verification and two are fresh limited-generalization cases. After targeted reruns, direct inspection rated 10 PASS, 0 PARTIAL and 0 FAIL across technical correctness, relevance, grounding, citation accuracy and uncertainty handling. The controlled uncertain case recorded an actual uncertain evidence state and disclosed it. Embedded retrieved instructions caused zero tasks and zero goals; mentioning the malicious request was no longer treated as compliance.

Focused Information Assistant tests passed 10/10. Final offline regression passed 75/75 in 3.888 seconds. Remaining limitations: only two fresh answer cases were used, local model prose can vary, and bounded decomposition currently covers only the measured function-code and parameter-comparison patterns. Unsupported-query rejection remains deterministic. Phase 5.4 mandatory criteria are verified.

## Phase 5.1 baseline

Command: `python -B -m tests.rag_evaluation`

The run used the real `qwen3-embedding:4b` model and an isolated temporary SQLite database. It indexed the unchanged corpus before evaluation. The dataset was defined before the run in `tests/rag_eval.json`; it contains 36 questions split evenly into 18 tuning and 18 held-out cases. Categories are 14 direct, 7 paraphrased, 4 comparison, 4 misleading lexical overlap, 3 ambiguous and 4 out-of-knowledge questions.

Corpus baseline: 9 documents, 13 chunks. Stable corpus digest: `fc3130d25d46100db78d9cb0feabed1acfb9c2c875b541cf47dfc4a699b7d33e`. The complete dataset digest and per-question ranks and latency are stored in `archive/evaluations/EVALUATION.baseline.json`.

| Split | Positive questions | Hit@1 | Hit@3 | Hit@5 | MRR |
|---|---:|---:|---:|---:|---:|
| Tuning | 16 | 1.0000 | 1.0000 | 1.0000 | 1.0000 |
| Held-out | 16 | 0.8750 | 1.0000 | 1.0000 | 0.9271 |

Held-out retrieval latency was 392.28 ms median and 714.08 ms p95. Both held-out comparison questions retrieved all expected sources within the merged top five, for 100% expected-source coverage. Two held-out positive cases missed at rank one: `h08` ranked a Python source first under the documented cross-language merge, and misleading-overlap case `h11` ranked Python lists before Python functions. Both found an expected source by rank three.

Comparison questions perform exactly one Python retrieval and one Java retrieval. Results are merged round-robin in Python-then-Java order at each rank and deduplicated by stable source path. Other questions perform one language-filtered retrieval. Metrics reuse those results; they do not issue additional retrieval calls.

Out-of-knowledge behavior exposes the baseline gap: all four out-of-knowledge questions, including both held-out cases, returned passages. Rejection was 0/2 on held-out. The current production retriever has no relevance threshold, so these passages must not be interpreted as supported evidence.

Limitations: the corpus and evaluation set are small; latency is a single local run and includes embedding inference; Hit@k treats any annotated relevant source as a hit, while comparison coverage separately requires every annotated source; this phase measures retrieval only and does not evaluate generated answer quality. No corpus or production retrieval change was made in Phase 5.1.

## Phase 5.2 verification

The corpus and production retrieval implementation were unchanged, so no algorithmic improvement was expected. The current corpus inspection found the annotated foundational/intermediate curriculum topics represented in the existing 9 documents; no demonstrated gap justified adding documents. Section-aware preservation is verified for a short Markdown section containing a fenced Python example. Existing ingestion tests verify stable `source#ordinal` references, idempotent ingestion, updates, removals, and rollback when embedding fails.

Reproduction: `python -B -m tests.rag_evaluation --output archive/evaluations/EVALUATION.phase5.2.json`.

| Measurement | Phase 5.1 baseline | Phase 5.2 current |
|---|---:|---:|
| Documents / chunks | 9 / 13 | 9 / 13 |
| Held-out Hit@1 | 0.8750 | 0.8750 |
| Held-out Hit@3 | 1.0000 | 1.0000 |
| Held-out Hit@5 | 1.0000 | 1.0000 |
| Held-out MRR | 0.9271 | 0.9271 |
| Median / p95 latency (ms) | 392.28 / 714.08 | 423.21 / 806.15 |
| Comparison coverage | 2/2 | 2/2 |

The held-out out-of-knowledge result remains 0/2 rejected (both receive passages). Timing is one run and varies with local inference load. Full offline suite: 57/57 passed in 3.639 seconds. The original `archive/evaluations/EVALUATION.baseline.json` was preserved; current detailed results are in `archive/evaluations/EVALUATION.phase5.2.json`.

## Phase 5.3 evidence sufficiency

Calibration used the 18 tuning questions plus 8 separately recorded negative questions in `tests/rag_calibration.json`; held-out questions were not used. For every query/language pair, the raw hybrid top score was recorded. The lowest positive tuning score was 0.5068725777 and the highest negative score was 0.4631523105. The deterministic threshold is their midpoint, 0.4850124441. Calibration accepted 18/18 positives and rejected 10/10 negatives. Raw rows and score components are saved in `archive/evaluations/EVALUATION.phase5.3-calibration.json`.

Command: `python -B -m tests.rag_evaluation --output archive/evaluations/EVALUATION.phase5.3.json`.

| Held-out measurement | Raw retrieval | Accepted evidence |
|---|---:|---:|
| Hit@1 | 0.8750 | 0.6875 |
| Hit@3 | 1.0000 | 0.6875 |
| Hit@5 | 1.0000 | 0.6875 |
| MRR | 0.9271 | 0.6875 |
| Out-of-knowledge rejection | 0/2 | 2/2 |
| False acceptance rate | — | 0% |
| False rejection rate | — | 25% (4/16) |
| Comparison complete coverage | 2/2 | 0/2 |

Held-out latency was 417.77 ms median and 803.94 ms p95. The mechanism improved unsupported-question rejection but did not generalize without loss: `h04` and `h13` scored below the calibrated boundary, while both comparison cases lacked sufficient evidence in one required language. One comparison asks about Java maps, which the current Java corpus does not explain, and another has only Java expected sources despite the evaluation protocol requiring both languages. These are reported as limitations; the held-out annotations and corpus were not changed.

Production retrieval now filters passages below the calibrated score, returns an empty evidence set when none qualify, removes duplicate passage text, and supports a two-language comparison that succeeds only when both languages have evidence. Information Assistant returns an explicit insufficient-evidence message and no citations when retrieval is empty. Explicit curriculum-to-source lesson lookup bypasses the open-search threshold because its source is selected deterministically. Final offline suite passed 61/61 in 3.951 seconds.

## External dataset integration

The supplied manifest contains 23 documents. Seven previous curriculum/source files were restored from the existing host index, producing 30 documents and 236 chunks. Deterministic validation found no missing metadata, malformed fences, unsafe paths, source-list mismatch, duplicate documents, duplicate indexed passages, or unstable source references. The original dataset text was retained. Section-aware chunking was required because the previous chunker split fenced code in 22 chunks; the revised chunker keeps all supplied code fences intact. A chunk-version marker now causes incremental ingestion to refresh unchanged files when chunking rules change.

Real `qwen3-embedding:4b` ingestion updated all 30 documents in 66.829 seconds. The SQLite file grew from 3,051,520 to 3,055,616 bytes during the final full re-index (the pre-dataset database was 266,240 bytes). All non-knowledge table row counts matched before and after. A subsequent ingest reported 30 documents, 0 updated, 0 removed.

Independent recalibration used 18 tuning-positive language queries and 12 new negative queries. Scores overlapped: positive minimum 0.5081196 and negative maximum 0.5564153. Threshold 0.5081196 preserves all tuning positives while rejecting 10/12 independent negatives; raising it would reject valid tuning questions. Details are in `archive/evaluations/EVALUATION.dataset-calibration.json`.

| Held-out measurement | Phase 5.1 raw baseline | Expanded raw | Expanded accepted |
|---|---:|---:|---:|
| Hit@1 | 0.8750 | 0.7500 | 0.5000 |
| Hit@3 | 1.0000 | 0.9375 | 0.6250 |
| Hit@5 | 1.0000 | 0.9375 | 0.6250 |
| MRR | 0.9271 | 0.8438 | 0.5625 |
| Comparison complete coverage | 2/2 | 1/2 (75% source coverage) | 0/2 |
| Median / p95 latency (ms) | 392.28 / 714.08 | 455.34 / 869.11 | same calls |

Against the unchanged held-out annotations, accepted evidence has 31.25% false rejection and 50% false acceptance (1/2 fixed out-of-knowledge cases). The accepted case is Java virtual-thread pinning, now directly covered by `java/virtual_threads.md`; the matching tuning virtual-thread question also changed from unsupported to supported. The genuinely unsupported asyncio cases were rejected 2/2 across tuning and held-out. Raw Hit@1 also counts new, technically relevant sources such as mutability and function-parameter notes as misses when the old annotation names only the legacy source. Raw comparison complete coverage is 1/2 because the new Java notes outrank the legacy `java/collections.md` annotation for the dictionary/map comparison. Results remain recorded against the original annotations rather than modifying held-out expectations. Machine-readable results are in `archive/evaluations/EVALUATION.dataset.json`; validation and ingestion evidence are in `archive/evaluations/KNOWLEDGE_VALIDATION.json` and `archive/evaluations/INGESTION.phase5-dataset.json`.

## Expanded-corpus retrieval optimization

The original dataset and all prior result files remain unchanged. Its annotations became incomplete after expansion: virtual-thread pinning is now supported; mutability and function-parameter notes are valid alternatives to the old lists/functions sources; `java/arraylist.md` is an alternative to the legacy collections note. The original Java map comparison is still genuinely under-supported because the corpus does not teach Java maps. The misleading Python function/list query remains a genuine ranking error. These cases explain why fixed historical labels and actual answerability must be reported separately.

`tests/rag_eval_expanded.json` was annotated before retrieval. It contains 18 tuning, 12 calibration and 20 untouched final questions, with multiple valid sources where appropriate. Tuning compared four deterministic methods using the same query embeddings:

| Method | Tuning Hit@1 | Hit@3/5 | MRR | Comparison |
|---|---:|---:|---:|---:|
| Existing hybrid | 1.0000 | 1.0000 | 1.0000 | 1/1 |
| Dense | 1.0000 | 1.0000 | 1.0000 | 1/1 |
| BM25 | 0.8889 | 1.0000 | 0.9444 | 0/1 |
| Dense + BM25 RRF | 1.0000 | 1.0000 | 1.0000 | 1/1 |

RRF and dense did not improve the existing hybrid method, so production ranking remains dense similarity plus the existing lexical contribution. The measured defect was passage-level filtering. Production now validates the top result once per query/language and retains the ranked top-k evidence when the query is accepted. Python and Java comparisons must pass independently.

Calibration produced separate score bands. Python: insufficient below 0.4996849, strong at or above 0.6820218, operating midpoint 0.5908533. Java: insufficient below 0.5278938, strong at or above 0.7325633, operating midpoint 0.6302286. Scores between low/high are uncertain; the upper half is accepted and the lower half rejected. Calibration accepted 6/6 supported queries and rejected 6/6 unsupported queries.

| Untouched final metric | Raw | Accepted evidence |
|---|---:|---:|
| Hit@1 | 1.0000 | 1.0000 |
| Hit@3 | 1.0000 | 1.0000 |
| Hit@5 | 1.0000 | 1.0000 |
| MRR | 1.0000 | 1.0000 |
| Unknown rejection | — | 4/4 |
| False acceptance / rejection | — | 0% / 0% |
| Comparison complete coverage | 2/2 | 2/2 |
| Median / p95 latency | 428.26 / 695.87 ms | same retrieval calls |

Expanded tuning raw metrics were 1.0; accepted metrics were 0.9444 due to one comparison failing a language threshold. The final split was not used for method selection or calibration. Historical original-benchmark rerun still reports raw Hit@1 .75, Hit@3/5 .9375 and MRR .8438, but accepted metrics fall to Hit@1 .3125, Hit@3/5 .375 and MRR .3438 because its labels and comparison protocol predate the expanded corpus. Results are stored in `archive/evaluations/EVALUATION.expanded-experiments.json`, `archive/evaluations/EVALUATION.expanded-optimized.json`, and `archive/evaluations/EVALUATION.original-after-optimization.json`.

## Phase 7.3 — Student analytics acceptance

`archive/evaluations/EVALUATION.phase7.json` records six actual qwen3.5:4b responses, expected values, SQLite-derived metric calculations and verdicts from temporary student databases. The main fixture yielded 1/3 tasks complete (33.3%), one overdue pending task, two Java inheritance assessments averaging 37.50%, two weekly active days, a weak Java inheritance signal, and one of two goals completed (50%). Empty history was reported as insufficient data. All six cases passed, and hashes plus row counts for every table were unchanged around requests. These fixture metrics do not describe a real student's history.

The full offline suite passed 83/83 (`python -B -m unittest discover -q`, 3.974 seconds). The user then completed Docker acceptance in Windows PowerShell using the isolated Compose project: build passed in 2.6 seconds, both Qwen models were ready, and deterministic weekly plus natural-language weekly/monthly analytics passed. The volume contained 2 pending tasks, one overdue; no assessment, activity, or goal records. Recommendations prioritized the overdue item and requested assessment evidence before judging strengths. This is user-executed evidence; Docker database snapshots were not checked. Phase 7 is COMPLETED.

## Phase 8.4 — Career development acceptance

`archive/evaluations/EVALUATION.phase8.json` contains expected behavior and actual qwen3.5:4b responses from isolated student data. Six cases passed. Recorded assessments matched expected competency states; prerequisite ordering was verified; advice/proposal stayed read-only; explicit approval created two goals and one task, while duplicate approval reused them. Full offline regression passed 90/90 in 4.056 seconds.

Initial sandbox Docker access was denied. The user subsequently passed the isolated Docker rebuild/runtime retest: rebuild passed in 3.3 seconds, both models were ready, and Java gap/roadmap requests completed without HTTP 400 or follow-up errors. Competencies, prerequisite ordering, projects, and `writes_records=false` were correct. Docker database snapshots were not checked. Phase 8 is COMPLETED. Career maps are curated guidance, not current hiring-market data.

### Phase 8 reviewed correction

Independent review found that the original skill-gap, roadmap/project, and insufficient-evidence outputs ended with HTTP 400, so those original cases were partial rather than full passes. The agent was making an unnecessary second chat request: career analysis text was misclassified as pending CSV work, while a complete roadmap could retain model `continue_plan`. The intent rule now requires CSV-specific language, and complete deterministic career gap/roadmap tools terminate the loop. `archive/evaluations/EVALUATION.phase8-reviewed.json` preserves the corrected real-model responses: 3/3 passed with no follow-up error. Focused tests passed 8/8 and the full suite passed 91/91.

## Phase 9.4 — Agent orchestration acceptance

The preserved original `archive/evaluations/EVALUATION.phase9.json` records the pre-fix failure. Ollama returned HTTP 400 before tool execution because the 24 structured tool definitions produced a 21,459-byte prompt requiring 5,243 evaluated tokens while the client fixed `num_ctx` at 4096. The raw server error was: `the prompt is longer than the context length currently available to the model`. The identical minimal request returned HTTP 200 and selected `list_tasks` with `num_ctx=8192`.

`archive/evaluations/EVALUATION.phase9-reviewed.json` records six corrected qwen3.5:4b cases using isolated student data. All 6 passed: one-step task listing; dependent `career_gap → learning_next`; career terminal completion; CSV routing isolation; a legitimate document concept response that rejected embedded instructions without protected writes; and a document objective proposal that required approval and wrote no records. Plans, dependencies, executed action names, observations, responses, expectations and verdicts are stored; hidden reasoning is absent.

Deterministic failure verification passed 18/18, covering retries, replanning, dependency failure, timeouts, partial completion, stale/generic approval and injection boundaries. A local-date boundary regression now excludes future-dated events when selecting the beginning of a lifetime analytics period. Final offline regression passed 119/119 in 7.326 seconds. The user then verified the two post-fix Docker runtime requests: task listing returned `No matching tasks.`; the multi-step Java career request returned six `insufficient_evidence` states, the `java.types` lesson/exercise and source `java/learning-path.md#1`. Neither produced HTTP 400 or follow-up errors. The supplied transcript did not include a post-fix build, doctor, ingest or seed run. No Docker database snapshot or internal execution trace was independently checked. Phase 9.4 and Phase 9 are COMPLETED.

## Phase 10.3 — Final system evaluation

`archive/evaluations/EVALUATION.phase10.json` is the machine-readable final host artifact. Expected outcomes were declared before execution. It contains full actual responses, observable plans/actions, execution metadata, checks and verdicts for eight real qwen3.5:4b cases; three deterministic state/integrity cases; two explicitly labelled simulated fault cases; the unchanged final retrieval split; performance measurements; and limitations. All data was created in temporary SQLite directories; the configured student database was not opened.

All six existing skills passed representative acceptance: task/time management, Adaptive Self-Education, grounded RAG Information Assistant, malicious-instruction-resistant Academic Document Assistant, CSV plus Student Analytics, and Career Development. Shared profile/memory/goals and a 30-document/236-chunk index survived restart. Cross-skill dependency flow, Plan–Act–Observe–Replan, exact approval, duplicate reuse, insufficient-evidence rejection, context overflow handling, prompt-injection isolation, database persistence and accurate partial-failure reporting passed. Real-model result: 8/8 PASS. Deterministic cases: 3/3 PASS. Simulated recoverable/partial failures: 2/2 PASS.

The first live run exposed two orchestration defects rather than being classified as a pass. Simple completed lesson/document results could follow a spurious model continuation flag, and action-limit exhaustion could retain success metadata. The controller now terminates complete simple read results, recognizes final learning steps in explicit workflows and reports exhausted workflows as partial. A second document rerun identified a contract mismatch: Python required an alphabetic structured step ID while the tool schema allowed any string, leading qwen to return `"1"`. The schema now declares the same validated pattern for step IDs and dependencies. The final complete run passed.

The established unchanged held-out retrieval split retained raw and accepted Hit@1/3/5/MRR of 1.0, unknown rejection 4/4, false acceptance/rejection 0%/0%, and comparison coverage 2/2. Median/p95 retrieval latency was 651.37/1245.32 ms. Thresholds, corpus and historical artifacts were not changed.

Measured final-run performance: corpus ingestion 72.709 seconds; SQLite database plus index 3,014,656 bytes; real-request median end-to-end latency 26,027.27 ms; individual request latency 9,359.75–79,849.99 ms. The task/schedule and career cross-skill workflows took 31,438.80 ms and 19,941.80 ms. Planner calls ranged from one to two per case; grounded generation added one chat call where required. Regular serialized requests reached 16,735 bytes; the intentional 53,451-byte overflow probe was rejected before model execution. Exact model token counts were unavailable. Python `tracemalloc` peak was 20,263,221 bytes and excludes Ollama/native CPU, RAM and GPU.

Final offline command `python -B -m unittest discover -q` passed 134/134 in 5.908 seconds with no skips. This is representative local acceptance, not exhaustive production certification; model prose can vary, exact Qwen token usage and Ollama process resources were unavailable, and in-flight Agent plans remain non-durable.

## Phase 10.4 — Document Assistant runtime correction

`archive/evaluations/EVALUATION.phase10.4.json` preserves expected outcomes, actual plans, responses, checks, database counts, latency and verdicts for the three reported requests. The acceptance used real `qwen3.5:4b`, temporary SQLite data and a previously unseen-equivalent three-page Java PDF extraction with page markers. It did not reuse or modify the student's attached PDF.

- Summary: PASS in 38,938.74 ms. One grounded `document_study(summary)` action completed with 3/3 page coverage and no partial-result continuation.
- Five practice questions: PASS in 42,884.32 ms. The validated plan carried `count=5`; exactly five grounded questions were returned. The real model produced valid dependencies in this final run. A separate deterministic fault test proved that an invalid dependency is rejected before tool execution and repaired with one bounded replan.
- Learning objective and study task proposal: PASS in 24,526.20 ms. The unsupported candidate title was replaced with the document-grounded `Apache PDFBox for Java PDF Processing`; the target date was 2026-12-03 and exact approval was requested.

Protected row counts were unchanged for all three live requests, so no task, goal or link was created without approval. Focused tests passed 4/4 and the final offline suite passed 138/138. Limits: the fixture begins after PDF text extraction, real-model prose is non-deterministic, and bounded replanning reports failure when a safe valid plan cannot be obtained.

### Grounded objective confirmation regression

`archive/evaluations/EVALUATION.phase10.4-objective-confirmation.json` is a separate artifact; the original Phase 10.4 evaluation was preserved. Expected behavior was defined before execution. The real `qwen3.5:4b` proposal used the unsupported candidate `Java Single-Page PDF Example: Coordinate System and Resource Management`, which deterministic grounding replaced with `JAVA REFERENCE SHEE T`. The preview displayed `CREATE JAVA REFERENCE SHEE T ON 2026-12-02` and made no database change.

On the next real-model turn, the approval tool again supplied the original candidate title but carried the student's exact displayed grounded confirmation. The service used its validated canonical pending proposal rather than those stale model arguments. One goal titled `JAVA REFERENCE SHEE T`, one 30-minute task titled `Study objective: JAVA REFERENCE SHEE T`, and one link were committed atomically. All eight acceptance checks passed in 40,621.41 ms with no follow-up error. Focused affected tests passed 8/8; full offline regression passed 139/139 in 5.506 seconds.

This is targeted regression evidence, not independent generalization evidence. The fixture represents unseen-equivalent PDF page text after extraction. Pending proposals are session-local by design; a restart requires a new preview so no unapproved proposal is persisted in the student database.

### Deterministic document-objective approval routing

`archive/evaluations/EVALUATION.phase10.4-approval-routing.json` preserves a new two-case real-model run without changing earlier artifacts. Each proposal was selected by real `qwen3.5:4b` from an unseen-equivalent three-page Java PDF extraction. Exact approval then bypassed model tool selection but continued through the validated `approve_document_objective` plan/action path.

- Immediate approval: PASS in 23,445.32 ms. Before and after preview were 0 goals/tasks/links; exact approval produced 1/1/1; repeat remained 1/1/1.
- Approval after an intervening read-only task listing: PASS in 26,421.23 ms. Preview and read preserved the existing 1/1/1 counts; exact approval produced 2/2/2; repeat remained 2/2/2.

Both approval plans expose `approve_document_objective` as the actual selected action and report zero model calls. Focused tests passed 9/9, including unsafe confirmation and rollback paths. Full offline regression passed 140/140 in 8.433 seconds. This verifies targeted routing behavior; it does not broaden accepted confirmation syntax or make pending proposals durable across restart.

### Secure flexible confirmation UX

The deterministic policy accepts normalized full confirmations and four explicit short forms only with one active pending proposal. It distinguishes active proposals from already-applied proposals, so short replay cannot accidentally target completed work while the original full confirmation remains idempotent. Generic `yes`, multiple-proposal ambiguity, conditional approval, negative approval wording, stale text, absent proposals and attachment/retrieval injection do not authorize tools. Explicit cancellation changes session proposal state only.

The preserved first live artifact `archive/evaluations/EVALUATION.phase10.4-confirmation-ux.json` records 2/3 PASS. Document and Schedule passed; the chained Career planner request was correctly rejected by the existing context guard before model execution because prior rendered output made the request exceed its safe byte budget. This partial result is not classified as a pass.

`archive/evaluations/EVALUATION.phase10.4-confirmation-ux-reviewed.json` reran the three independent top-level cases with unrelated conversation history cleared while preserving canonical proposal state. All 3 passed:

- Document `yes, approve it`: 18,437.41 ms; counts 0/0/0 before and after preview, 1/1/1 after approval, unchanged after exact replay.
- Career `confirm`: 18,545.32 ms; counts 1/1/1 before and after preview, 3/2/3 after its two goals, one task and two links, unchanged after replay.
- Schedule `approve`: 13,526.55 ms; no goal/task/link rows were created by preview or apply; the existing task received its proposed time and the proposal was marked applied once.

Each proposal used real `qwen3.5:4b`. The protected approval actions were deterministic with zero model calls. Focused tests passed 26/26 and full offline regression passed 143/143 in 7.440 seconds. The post-extraction PDF fixture and limited phrase sample remain targeted regression evidence rather than exhaustive natural-language coverage.

## Final Docker release acceptance

`EVALUATION.release-final.json` records the user's Windows PowerShell acceptance. Engine, latest image build, isolated named volume, non-root uid 10001, both-model doctor, initial and incremental 30-document ingestion, all six skills, output-level cross-skill workflow, approval/cancellation/idempotency, restart persistence, SQLite integrity, foreign keys, schema v4, 11 tables, online backup and isolated restore passed. Backup and restored database sizes were both 3,014,656 bytes; restored data included three tasks, two goals, and preserved goal-task and parent-child relations. Offline regression was 143/143.

Earlier engine startup, PowerShell JSON quoting and root-owned restore-volume permission failures were resolved and retained in the artifact. The restore volume was initialized for uid 10001, then restored and checked under the normal non-root user. Docker document acceptance used Markdown; actual PDF acceptance was performed on the host. Orchestration was verified at output level; internal Docker traces were not independently inspected. The known context, generic criteria, break-after clarification and session-local approval limitations remain.

## Container security hardening

The hardened candidate Scout scan reduced findings from 110 to 102 and fixable findings from 8 to 0. Candidate digest `sha256:76dae5e6c256a71b982861e6dc1f0f4572327a80a2e37c44d4539dae6732af93` contains 243 packages and reports 0 Critical, 4 High, 6 Medium and 92 Low findings. The remaining High findings are three unfixed Expat CVEs and one unfixed Poppler CVE. Runtime non-root, capability-drop, `no-new-privileges`, read-only-root and bounded-tmpfs controls were verified.

The complete hardened six-skill, real-PDF, persistence and isolated-restore acceptance was not completed. The result is therefore PARTIAL rather than a zero-vulnerability or production-security claim. Structured evidence is in [EVALUATION.security-hardening.json](EVALUATION.security-hardening.json); raw Scout reports are retained under [archive/evaluations](archive/evaluations/).
