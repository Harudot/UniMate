# UniMate V2 release demonstration

Run from the repository root in Windows PowerShell. The Compose project name creates the isolated volume `unimate-v2-final-release_unimate-data`; these commands do not mount or modify the normal UniMate data directory.

## 0. Terminal experience

Start an interactive session after `doctor` and `ingest`:

```powershell
docker compose -p unimate-v2-final-release run --rm unimate chat
```

The startup card shows the original UniMate robot/book mascot, actual Ollama/model readiness, configured LLM and local runtime. Try `/help`, `/skills`, bare `/tasks` for its beginner guide, and `Show my tasks for tomorrow.` as a normal English request. Approval proposals state that no records exist before approval and show exact/short approval plus cancellation commands. Set `$env:NO_COLOR=1` before launch to demonstrate the plain-text accessibility fallback; remove it afterward with `Remove-Item Env:NO_COLOR`.

## 1. Build and runtime checks

```powershell
docker compose -p unimate-v2-final-release config -q
docker compose -p unimate-v2-final-release build
docker compose -p unimate-v2-final-release run --rm --entrypoint sh unimate -c 'id; test "$(id -u)" -ne 0'
docker compose -p unimate-v2-final-release run --rm unimate doctor
docker compose -p unimate-v2-final-release run --rm unimate ingest
docker compose -p unimate-v2-final-release run --rm unimate database check
docker compose -p unimate-v2-final-release run --rm unimate seed-demo
```

Expected: UID is not zero; both Qwen models are ready; ingestion reports 30 documents; database integrity, foreign keys and schema compatibility pass.

## 2. Six skills and orchestration

```powershell
docker compose -p unimate-v2-final-release run --rm unimate ask "Show my tasks for November 27, 2026."
docker compose -p unimate-v2-final-release run --rm unimate learn path --json '{"language":"java"}'
docker compose -p unimate-v2-final-release run --rm unimate ask "What is the difference between a Java array and ArrayList?"
docker compose -p unimate-v2-final-release run --rm unimate ask "Summarize the attached Java notes." --file /app/examples/notes.md
docker compose -p unimate-v2-final-release run --rm unimate ask "Analyze the attached study CSV." --file /app/examples/study.csv
docker compose -p unimate-v2-final-release run --rm unimate analytics --period weekly
docker compose -p unimate-v2-final-release run --rm unimate ask "Analyze my Java developer career skill gaps."
docker compose -p unimate-v2-final-release run --rm unimate ask "Analyze my Java career skill gaps, then recommend the next learning milestone."
```

These cover Daily Task Management, Self-Education, Information Assistant, Document Assistant, Data Analysis/Analytics, Career Development, and one dependent cross-skill workflow.

## 3. Flexible approval, cancellation and duplicate prevention

```powershell
docker compose -p unimate-v2-final-release run --rm unimate profile set --json "{\"preferred_language\":\"java\",\"weekly_availability\":[{\"weekday\":\"wednesday\",\"start\":\"09:00\",\"end\":\"12:00\"},{\"weekday\":\"thursday\",\"start\":\"09:00\",\"end\":\"12:00\"}]}"

@'
Propose a Java developer career milestone and practice task for 2026-12-02, 30 minutes.
cancel
Propose a Java developer career milestone and practice task for 2026-12-03, 30 minutes.
approve
approve
/quit
'@ | docker compose -p unimate-v2-final-release run --rm -T unimate chat

docker compose -p unimate-v2-final-release run --rm unimate goals list
docker compose -p unimate-v2-final-release run --rm unimate tasks list
```

Expected: cancellation writes nothing; the second proposal creates two linked goals and one task; the repeated short approval is rejected and creates no duplicate.

## 4. Persistence, backup and isolated restore

The first command is a separate container and therefore verifies named-volume persistence.

```powershell
docker compose -p unimate-v2-final-release run --rm unimate ask "Show my tasks for November 27, 2026."
docker compose -p unimate-v2-final-release run --rm unimate database check

$stamp = (Get-Date).ToString('yyyyMMdd-HHmmss')
$backupName = "release-backup-$stamp.sqlite3"
$restoreVolume = "unimate-v2-final-release-restore-$stamp"
docker compose -p unimate-v2-final-release run --rm unimate database backup "/data/$backupName"
docker compose -p unimate-v2-final-release run --rm --user 0:0 -v "${restoreVolume}:/restore" --entrypoint sh unimate -c 'chown 10001:10001 /restore && chmod 750 /restore'
docker compose -p unimate-v2-final-release run --rm -v "unimate-v2-final-release_unimate-data:/data" -v "${restoreVolume}:/restore" unimate database restore "/data/$backupName" --to /restore
docker compose -p unimate-v2-final-release run --rm -e UNIMATE_DATA=/restore -v "${restoreVolume}:/restore" unimate database check
docker compose -p unimate-v2-final-release run --rm -e UNIMATE_DATA=/restore -v "${restoreVolume}:/restore" unimate tasks list
```

The restore target is a separate volume initialized for uid 10001, matching the image's non-root user. PowerShell JSON arguments use escaped double quotes. Keep command output as release evidence. Do not remove any existing volume as part of acceptance. The recorded release acceptance used Markdown inside Docker; real PDF acceptance was verified on the host.
