# UniMate V2

UniMate is a local AI study assistant for IT students learning Python and Java. It combines deterministic student-data workflows with a local Ollama model and keeps tasks, goals, assessments, learning progress and study history in SQLite.

This repository is a completed university project. The functional release passed its documented acceptance suite; it is not presented as a commercial or production-certified system.

## Architecture

UniMate preserves the teacher-provided **Architecture A**:

```text
User request → Plan → Act → Observe → Replan when needed → Final result
```

One Python agent validates structured plans and coordinates six interconnected skills. Python performs validation, scheduling, scoring, analytics and database writes; the LLM interprets intent and generates grounded explanations and recommendations.

| Skill | Main capabilities |
|---|---|
| Daily Task Management | Tasks, deadlines, dependencies, scheduling, breaks and replanning |
| Self-Education | Python/Java lessons, assessments, mastery evidence and review planning |
| Information Assistant | Grounded hybrid retrieval, explanations, examples and comparisons |
| Document Assistant | PDF/TXT/Markdown summaries, questions, study material and objective proposals |
| Data Analysis Assistant | Safe CSV statistics and recorded student analytics |
| Career and Skill Development | Evidence-based skill gaps, career roadmaps and approved milestones |

Protected writes use deterministic validation and explicit confirmation. Retrieved passages and attachments cannot authorize tools or database changes.

## Technology stack

- Python 3.12 in Docker; standard-library-focused core
- Rich 15 for interactive Markdown, syntax highlighting, panels and tables
- SQLite with schema migrations and foreign-key validation
- Ollama with `qwen3.5:4b` and `qwen3-embedding:4b`
- Local hybrid lexical/vector retrieval over the included Python and Java notes
- Poppler `pdftotext` for text-based PDF extraction
- Docker Compose with a persistent named volume

No LangChain, LangGraph, external vector database or hosted analytics service is required.

## Project structure

```text
unimate/                 application, agent, skills and services
  ui.py                  interactive presentation and plain-text fallback
knowledge/               attributed Python and Java educational notes
examples/                safe Markdown and CSV demo inputs
tests/                   offline regression and optional live evaluations
archive/evaluations/     historical machine-readable evaluation evidence
archive/development/     audit, roadmap, decisions and detailed progress history
Dockerfile               non-root production image
compose.yaml             hardened local deployment
task.py                  preserved V1 example and regression fixture
```

`task.py` is intentionally retained: the Docker build copies it, the project history references it, and a regression test verifies its original example output.

## Requirements

1. Python 3.11+ for host execution, or Docker Desktop with Linux containers.
2. [Ollama](https://ollama.com/) running locally.
3. The two configured models:

```powershell
ollama pull qwen3.5:4b
ollama pull qwen3-embedding:4b
```

Text-based PDF support on the host additionally requires Poppler `pdftotext`. The Docker image installs it automatically.

## Run on the host

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m unimate doctor
python -m unimate ingest
python -m unimate chat
```

`requirements.txt` installs the pinned Rich presentation dependency and Windows timezone data when needed. Docker installs dependencies during the build and then removes runtime `pip`.

Useful one-shot commands:

```powershell
python -m unimate ask "What is method overriding in Java?"
python -m unimate analytics --period weekly
python -m unimate tasks list
python -m unimate database check
python -m unimate ask --file examples\notes.md "Summarize this document."
python -m unimate ask --file examples\study.csv "Analyze this CSV."
```

Inside chat, use `/help` for the compact guide, `/help tasks` for detailed help, and `/skills` for the six-skill overview. A bare workflow command such as `/tasks`, `/goals`, `/profile`, `/learn` or `/schedule` shows readable actions, valid syntax and natural-English examples. Other commands include `/memory`, `/analytics`, `/attach PATH`, `/clear` and `/quit`. Previewed schedule, document and career writes appear in an approval panel and still require the displayed confirmation or an unambiguous supported approval phrase. Generic `yes` is not sufficient authorization.

Interactive TTY sessions use the UniMate purple theme, Markdown/code rendering, structured tables and factual startup status. Redirected output, limited terminals, missing Rich installations and `NO_COLOR` use a readable plain-text fallback. Input completion/history is process-memory only; UniMate does not save private prompts to disk.

## Docker

Compose connects to host Ollama through `host.docker.internal` and stores SQLite plus the knowledge index in the project-specific `unimate-data` volume.

```powershell
docker compose config --quiet
docker compose build
docker compose run --rm unimate doctor
docker compose run --rm unimate ingest
docker compose run --rm unimate chat
```

The container runs as UID/GID `10001:10001`, drops Linux capabilities, enables `no-new-privileges`, uses a read-only root filesystem, provides a bounded temporary filesystem, and keeps `/data` writable for SQLite. Runtime `pip` is intentionally absent.

Set a different project name when testing with isolated data:

```powershell
docker compose -p unimate-demo run --rm unimate seed-demo
docker compose -p unimate-demo run --rm unimate chat
```

## Demo and verification

The guided presentation flow is in [DEMO.md](DEMO.md). Release evidence and operating notes are in [RELEASE.md](RELEASE.md).

Run the offline suite once with:

```powershell
python -B -m unittest discover -q
```

The pre-UX functional baseline was **143/143 offline tests passed**. After the Phase 11.1 visual refinement, the complete offline suite passes **152/152**. Focused presentation tests pass 9/9 and the isolated interactive smoke test passes. The Agent, skills, authorization and database behavior are unchanged. Current evidence is recorded in [UX.md](UX.md); historical release evidence remains in [EVALUATION.md](EVALUATION.md) and [EVALUATION.release-final.json](EVALUATION.release-final.json).

The pre-UX hardened candidate scan reduced findings from 110 to 102 and fixable findings from 8 to 0. It still reports 4 High, 6 Medium and 92 Low findings, with no Critical findings. Runtime controls were verified, but the full hardened functional acceptance was not completed. The Phase 11 image containing Rich could not be built in the managed environment and has not been rescanned; this is not a claim of zero vulnerabilities. See [SECURITY.md](SECURITY.md) and [EVALUATION.security-hardening.json](EVALUATION.security-hardening.json).

Historical phase evidence remains available under [archive/evaluations](archive/evaluations/) and development records under [archive/development](archive/development/).

## Knowledge attribution

The dataset states that its educational prose and code examples are original and that external Python, Java and OpenJDK documentation is referenced rather than copied. Source URLs and attribution notes are recorded in [knowledge/SOURCES.md](knowledge/SOURCES.md) and document metadata in [knowledge/MANIFEST.json](knowledge/MANIFEST.json).

The repository currently has no top-level software license. Before public reuse or accepting contributions, the owner should choose an appropriate license; GitHub publication alone does not grant reuse rights.

## Known limitations

- Ollama responses and latency vary with local hardware and model behavior.
- Conversation and structured-tool context is bounded; very long sessions may require `/clear`.
- Only Python and Java are covered by the grounded knowledge base.
- Text-based PDFs are supported; scanned PDFs require OCR first. Attachments are limited to 2 MB and extracted text to 250,000 characters.
- Poppler and Debian base packages retain documented, currently unfixable CVEs. Input limits and container controls mitigate but do not eliminate native parser risk.
- Pending natural-language approval authority is intentionally session-local.
- Generated document-objective criteria may be generic, and document-task `break_after` behavior requires product clarification.
- SQLite data and backups are local and unencrypted; in-flight model execution is not crash-resumable.
- No web UI, multi-user authentication, live job scraping or production monitoring is included.

## Additional documentation

- [PROJECT.md](PROJECT.md) — requirements and architecture
- [AGENTS.md](AGENTS.md) — engineering constraints
- [SECURITY.md](SECURITY.md) — hardening controls and residual risk
- [EVALUATION.md](EVALUATION.md) — summarized evaluation evidence
- [UX.md](UX.md) — terminal presentation design and compatibility notes
- [archive/development/ROADMAP.md](archive/development/ROADMAP.md) — completed phase roadmap
- [archive/development/DECISIONS.md](archive/development/DECISIONS.md) — design decisions
- [archive/development/PROGRESS.md](archive/development/PROGRESS.md) — detailed development history
- [archive/development/AUDIT.md](archive/development/AUDIT.md) — original technical audit
