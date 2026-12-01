# UniMate terminal UX implementation

Phase 11 keeps Architecture A, the six skills, deterministic authorization and all data services unchanged. `unimate/ui.py` is the only presentation adapter; `unimate/__main__.py` delegates interactive `chat` rendering to it while one-shot commands preserve their previous stdout contracts.

## Visual system

- Original compact pixel robot-and-book mascot based on a 10-unit block grid; no third-party branding.
- Soft purple accent, green success, amber warning/approval, red error and gray secondary text.
- Rich panels, Markdown/code rendering and tables on an interactive color-capable TTY.
- Plain text for redirected output, `NO_COLOR`, missing Rich, or limited terminals.
- The startup grid places the mascot left and identity/status right. It uses the available width at 60 columns and is capped at 76 columns on 80- and 120-column terminals.
- Chat uses a lavender `❯` prompt, `✦ UniMate` response heading, one-line observed execution labels and a muted compact source line instead of a full-width response panel.

## Interaction

- `/help` documents commands; `/help COMMAND` and a bare command such as `/tasks` show action descriptions, valid syntax and beginner-friendly English examples instead of a bare action-name list.
- `/skills` uses a compact terminal-safe icon layout to explain the one-agent/six-skill model.
- Optional tab completion uses process-memory `readline` only. No history file or private prompt persistence is created.
- A factual two-second `/api/tags` probe reports Ollama and configured-model readiness once at startup.
- The generic processing indicator describes only an active request. Completed/failed tool names come from observable `Agent.last_plan` metadata; hidden reasoning is never shown.
- Interactive lists/dictionaries become tables. Assistant prose uses Markdown, including Python/Java fenced-code highlighting supplied by Rich.
- Tables cap their useful width, fold long Rich cells and switch to labeled stacked rows in narrow/plain terminals rather than breaking alignment or filling a wide terminal.
- Approval panels reuse the canonical proposal payload, show relevant fields and accepted confirmation/cancel commands, and explicitly state that no records exist before approval. They do not authorize or mutate anything.
- EOF and keyboard interruption end cleanly with a short message.

## Dependency and Docker

Rich `15.0.0` is pinned in `requirements.txt` (Python 3.9+). Docker copies the requirements file, installs Rich during the image build, and then removes production `pip` as before. UID/GID 10001, read-only root, `/data`, secure `/tmp`, dropped capabilities and `no-new-privileges` remain unchanged.

## Compatibility boundary

Human formatting is enabled only by interactive `chat`. Student/database commands, ingestion and other non-interactive interfaces retain JSON or existing deterministic text output. UI failure cannot weaken proposal validation, confirmation routing, transactions or idempotency.

## Verification

Final command-help polish:

- Focused presentation tests: `python -B -m unittest -q tests.test_ui` — 13/13 PASS. This includes command/action coverage, detailed task help, natural examples, compact skills, responsive 60-column output and unchanged non-interactive JSON.
- Short interactive smoke: isolated temporary SQLite data with `/tasks`, `/help analytics`, `/skills` and `/quit` — PASS, exit code 0. The factual startup probe reported both configured models ready; no model inference or database write was requested.
- The startup mascot, branding, horizontal layout and color theme were preserved unchanged. Agent orchestration, authorization and data behavior were not modified.

- Focused presentation tests: `python -B -m unittest tests.test_ui -q` — 9/9 PASS, including 60/80/120-column widths, purple prompt, compact sources and approval width.
- Interactive plain-fallback smoke: isolated temporary SQLite data, actual Ollama probe, `/help`, `/skills`, `/tasks list {}` and `/quit` — PASS; both configured models were reported ready.
- Full offline regression: `python -B -m unittest discover -q` — 152/152 PASS in 11.613 seconds.
- `docker compose config --quiet` — PASS.
- Docker build attempt — BLOCKED because `npipe:////./pipe/docker_engine` was unavailable in the managed environment. The Phase 11 image and Rich installation inside it are not claimed verified.

Owner-side PowerShell verification:

```powershell
docker compose -p unimate-phase11-ux build --pull unimate
docker compose -p unimate-phase11-ux run --rm --entrypoint python unimate -c "import importlib.metadata as m; print(m.version('rich'))"
docker compose -p unimate-phase11-ux run --rm unimate doctor
docker compose -p unimate-phase11-ux run --rm unimate chat
@('/help','/skills','/quit') | docker compose -p unimate-phase11-ux run --rm -e NO_COLOR=1 -T unimate chat
```

The expected Rich version is `15.0.0`. The fourth command is the interactive TTY visual check; the last verifies the non-TTY/`NO_COLOR` fallback using an isolated project volume.
