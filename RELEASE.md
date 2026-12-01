# UniMate V2 release status

## Current status: RELEASE ACCEPTANCE PASS

Feature freeze is active. No new features or architecture changes are permitted; only confirmed release-blocking corrections may be made.

## Verified host evidence

- Full offline regression: 143/143 PASS in 7.440 seconds.
- Focused confirmation/workflow tests: 26/26 PASS.
- Real qwen3.5 confirmation acceptance: reviewed 3/3 PASS; all protected approval turns used zero model calls.
- Host doctor: PASS for `qwen3.5:4b` and `qwen3-embedding:4b`.
- Compose configuration: PASS for isolated project `unimate-v2-final-release`; resolved data volume is `unimate-v2-final-release_unimate-data`.
- User-reported manual acceptance: real PDF attachment/document workflow PASS; exact and short approval PASS; goal/task creation PASS; repeated short approval rejected; database inspection found no duplicate records.

## Final Docker acceptance

The user completed the isolated Docker release acceptance in Windows PowerShell. Engine connectivity, latest image build, isolated volume, non-root uid 10001, both-model doctor, 30-document initial ingestion and unchanged incremental ingestion passed. All six skills, output-level multi-skill orchestration, flexible approval, cancellation, duplicate prevention and restart persistence passed. SQLite integrity and foreign keys were `ok`; schema version was 4 with 11 tables. Online backup and restore to a separate volume passed; both files were 3,014,656 bytes and restored task, goal, goal-task and parent-child relationships were verified. The offline suite passed 143/143.

Complete evidence is recorded in [EVALUATION.release-final.json](EVALUATION.release-final.json). Docker document acceptance used Markdown. Real PDF acceptance was verified on the host. Docker orchestration evidence was checked at output level; internal container traces were not independently inspected. Earlier environment, quoting and restore-permission failures and their resolutions are preserved in the evaluation artifact and progress history. Reproduction commands remain in [DEMO.md](DEMO.md).

## Known limitations

- Long conversation history plus broad tool schemas can reach the configured context budget. UniMate fails closed and asks for shorter/cleared context; it does not silently remove authorization or evidence.
- Generated document-objective completion criteria can be generic and should be reviewed before approval.
- The intended `break_after` behavior for document-created study tasks needs product clarification; current document objective creation does not invent a break.
- Document and Career pending approval authority, and natural-language Schedule approval authority, are intentionally session-local. Restart requires a fresh proposal or the existing explicit Schedule proposal-ID command.
- Local SQLite files and backups are not encrypted. In-flight model generation and Agent plans are not durable.

## Release decision

The documented mandatory release gates are PASS. Historical evaluation artifacts remain unchanged. Feature freeze remains active.

## Optional Docker workspace cleanup

Docker cleanup was not executed. Preserve `unimate-v2-final-release-unimate:latest`, `unimate-v2-security-candidate:latest`, active database/backup/restore volumes, and both host Ollama models. After inspecting labels and mounts, old phase containers and networks can be removed without deleting volumes:

```powershell
docker ps -a --filter "label=com.docker.compose.project=unimate-phase7-acceptance"
docker ps -a --filter "label=com.docker.compose.project=unimate-phase8-acceptance"
docker ps -a --filter "label=com.docker.compose.project=unimate-phase9-acceptance"
docker volume ls --format "{{.Name}}"

docker compose -p unimate-phase7-acceptance down --remove-orphans
docker compose -p unimate-phase8-acceptance down --remove-orphans
docker compose -p unimate-phase9-acceptance down --remove-orphans
```

The commands intentionally omit `--volumes`. Once `docker image ls` confirms that no retained container uses the old phase tags, remove only tags that actually exist:

```powershell
docker image rm unimate-phase7-acceptance-unimate:latest
docker image rm unimate-phase8-acceptance-unimate:latest
docker image rm unimate-phase9-acceptance-unimate:latest
```

Do not run `docker system prune -a --volumes`. Do not remove any volume until its contents and mount consumers have been explicitly inspected.
