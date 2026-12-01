# UniMate roadmap

## V1 release

| Phase | Work | Current state |
|---|---|---|
| 1 | Inspect prototype, environment and architecture evidence | COMPLETED |
| 2 | Configure local runtime, validate models, persist tasks | COMPLETED |
| 3 | Ingest Python and Java notes, index with Qwen embeddings, evaluate retrieval | COMPLETED |
| 4 | Implement six skills, bounded tool execution and conversation | COMPLETED — verified against Architecture A from the teacher's lecture |
| 5 | Integrate CLI, host Ollama and Docker Compose | COMPLETED — host integration, image build and container doctor verified |
| 6 | Verify offline tests, live evaluation, deployment and demo | COMPLETED — host checks and the student's end-to-end Docker demo passed |

See PROGRESS.md for the current verification record.

Repository cleanup and GitHub preparation: **COMPLETED**. Historical evidence is archived, documentation links and ignores are updated, required source/data/tests are preserved, and the final offline suite passes 143/143. Git initialization, license selection, commit and push remain owner actions.

Phase 11 — Terminal UX & Visual Identity: **COMPLETED ON HOST / DOCKER BUILD BLOCKED**. Rich/plain rendering, startup status, help, six-skill overview, structured results and approval panels are implemented. Initial Phase 11 verification passed before the Phase 11.1 refinement below. Compose validates; owner-side Docker build commands are in `UX.md`.

Phase 11.1 visual refinement: **COMPLETED ON HOST**. The startup card is responsive at 60 columns and capped at 76 columns on wider terminals; mascot/identity are horizontal, prompt/assistant/source hierarchy is distinct, and approval remains compact. Focused UI tests pass 9/9; full regression passes 152/152. The existing Phase 11 Docker build blocker remains.

## V2 upgrade

| Work | State |
|---|---|
| Record V2 architecture, data-preservation and phase execution rules | COMPLETED |
| Phase 1 — technical audit and reproducible V1 baseline | COMPLETED — see [AUDIT.md](AUDIT.md) for findings, measurements and prioritized acceptance criteria |
| Phase 2 — stabilization and shared student infrastructure | COMPLETED on the host — migrations, restart, offline regressions and live skills verified. Fresh V2 container verification remains BLOCKED in this session. |
| Phase 3 — task and time management | COMPLETED on the host. Scheduler tests, CLI approval and restart, and Ollama proposal routing verified. A fresh container run remains BLOCKED by Docker engine access. |
| Phase 4 — adaptive self-education | COMPLETED on the host. Placement, grading, topic progress, review scheduling and the Java inheritance workflow verified. A fresh container run remains BLOCKED by the unavailable Docker engine. |
| Phase 5 — Advanced RAG and Information Assistant (V2) | COMPLETED. Phases 5.1–5.5 verified. Final benchmark Hit@1/3/5/MRR 1.0, unknown rejection 4/4, comparison 2/2; offline tests 75/75; reviewed answer quality 10/10. Docker build and runtime acceptance was completed by the user in Windows PowerShell; see PROGRESS.md and ../evaluations/EVALUATION.phase5-final.json. |
| Phase 6 — academic document assistant | COMPLETED ON HOST. Real-model Java PDF/TXT and Python Markdown acceptance, all document study outputs, grounding, absent dates, injection handling, no task/goal writes, proposal approval and restart persistence verified. Docker runtime also verified by the owner in PowerShell: `doctor` found both models, ingestion completed, demo seeding succeeded, and `ask` retrieved the persisted demo task. |
| Phase 7 — student analytics and performance intelligence | COMPLETED — 7.1/7.2 service and integration verified; Phase 7.3 live Qwen 6/6, offline 83/83, and user-executed isolated Docker build/model/CLI acceptance passed. Docker database snapshot was not checked. |
| Phase 8 — Career Development Assistant | COMPLETED — corrected live retest 3/3, focused 8/8, offline 91/91, and user-executed isolated Docker rebuild/runtime passed. Docker DB snapshot not checked. |
| Phase 9 — Structured agent orchestration | COMPLETED — host qwen3.5 acceptance 6/6, offline 119/119 and user-executed post-fix Docker single/multi-step runtime requests passed. Post-fix Docker build/ingest not claimed. |
| Phase 10 — Security, reliability and final system acceptance | COMPLETED — security/context and backup/restore checks passed; six-skill final acceptance passed; Phase 10.4 corrected Document Assistant termination, dependency recovery and grounded objective proposals with real-model 3/3 and offline 138/138. |
