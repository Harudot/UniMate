# UniMate container security

## Status

Container hardening is **PARTIALLY VERIFIED**. The candidate image was built and scanned by the owner, and the configured runtime controls were verified. The complete hardened six-skill, real-PDF, persistence and isolated-restore acceptance was not completed, so the hardened candidate is not promoted as a fully accepted release.

The recorded Scout results predate the Phase 11 Rich presentation dependency. The Phase 11 Docker build was blocked by an unavailable Docker engine in the managed environment, so the current Dockerfile has not been rebuilt or rescanned here. Existing hardening controls remain configured, but the historical scan must not be presented as the dependency inventory of the Phase 11 image.

The pre-hardening digest `6cce4a788b76` contained 244 packages and 110 findings: 0 critical, 4 high, 11 medium, 93 low and 2 unspecified; 8 were fixable. Candidate digest `sha256:76dae5e6c256a71b982861e6dc1f0f4572327a80a2e37c44d4539dae6732af93` contains 243 packages and 102 findings: 0 critical, 4 high, 6 medium and 92 low; Scout reports 0 fixable findings. Raw reports are preserved in `archive/evaluations/`.

## Implemented controls

- The build refreshes Debian package indexes and applies available distribution updates before installing `poppler-utils` and `tzdata`. The candidate contains fixed `shadow` `1:4.17.4-2+deb13u1`; targeted shadow CVE-2026-135901 and libzstd CVE-2026-124851 are no longer reported. Scout still reports one unrelated Low shadow issue.
- Production has no third-party Python dependency. `pip`, its launchers and bundled `ensurepip` copy are removed after the image is assembled. Package installation at runtime is intentionally unsupported.
- The process remains numeric UID/GID `10001:10001`, has no login shell or home directory, and receives no Linux capabilities.
- Compose enables `no-new-privileges`, a read-only root filesystem and a bounded 64 MiB `/tmp` tmpfs mounted `noexec,nosuid,nodev`. Only the named `/data` volume and explicitly mounted restore/attachment volumes are writable as configured.
- Ollama remains external over the existing network path. No application port is published. SQLite and backups remain in `/data`.
- Attachments remain limited to 2 MB and 250,000 extracted characters. `pdftotext` receives a 20-second timeout. Supported suffix and malformed-input checks remain unchanged.

`read_only` does not make `/data` immutable: this is required for SQLite persistence. The temporary filesystem mitigates disk exhaustion but does not impose a CPU or memory limit on the complete container. No seccomp override is added, so Docker's default seccomp profile remains active.

## Advisory review

- Debian DSA-6661-1 fixes `shadow` CVE-2026-135901 in trixie at `1:4.17.4-2+deb13u1`.
- Debian DSA-6657-1 fixes `libzstd` CVE-2026-124851 in trixie at `1.5.7+dfsg-1+deb13u1`.
- Debian's expat tracker and upstream changelog contain both fixed and still-open 2026 issues. Candidate Scout reports three unfixed High findings: CVE-2026-137992, CVE-2026-118370 and CVE-2026-117610.
- Debian currently records Poppler issues that remain open in stable releases, including CVE-2026-107705. PDF extraction is an intentional attack surface and is retained. Non-root execution, no capabilities, a read-only root, input limits and the subprocess timeout reduce impact but do not repair a native parser defect.

Official references:

- <https://security-tracker.debian.org/tracker/DSA-6661-1>
- <https://security-tracker.debian.org/tracker/DSA-6657-1>
- <https://security-tracker.debian.org/tracker/source-package/expat>
- <https://github.com/libexpat/libexpat/blob/master/expat/Changes>
- <https://security-tracker.debian.org/tracker/source-package/poppler>

## Reproducible candidate verification

Run from the repository in Windows PowerShell. This creates a separate image, Compose project and named volume; it does not address or delete the release volume.

```powershell
$project = 'unimate-security-candidate'
$image = 'unimate-v2-security-candidate:latest'
$env:UNIMATE_IMAGE = $image

docker compose -p $project build --pull --no-cache unimate
docker image inspect $image --format '{{.Id}}'
docker scout cves --format markdown --output archive/evaluations/scout-security-after.md $image
docker scout cves --format sarif --output archive/evaluations/scout-security-after.sarif.json $image
docker scout cves --only-fixed --format markdown --output archive/evaluations/scout-security-fixable.md $image
docker scout cves --only-severity critical,high --format markdown --output archive/evaluations/scout-security-high-critical.md $image

docker compose -p $project run --rm --entrypoint sh unimate -c 'id; test "$(id -u)" = 10001; test "$(id -g)" = 10001; test ! -w /app; touch /data/write-test && rm /data/write-test; touch /tmp/write-test && rm /tmp/write-test; if python -m pip --version; then exit 1; else echo pip-not-installed; fi; dpkg-query -W passwd login libzstd1 libexpat1 poppler-utils'
docker compose -p $project run --rm unimate doctor
docker compose -p $project run --rm unimate ingest
docker compose -p $project run --rm unimate database check
docker compose -p $project run --rm unimate seed-demo
```

Run the full regression in the source checkout (the production image deliberately does not contain tests or pip):

```powershell
python -B -m unittest discover -q
```

Representative six-skill and cross-skill smoke requests:

```powershell
docker compose -p $project run --rm unimate ask 'Show my tasks for November 27, 2026.'
docker compose -p $project run --rm unimate ask 'Teach me Python lists and give me one exercise.'
docker compose -p $project run --rm unimate ask 'What does a Python function return when it has no return statement?'
docker compose -p $project run --rm unimate ask --file /app/examples/notes.md 'Summarize the document and generate two practice questions.'
docker compose -p $project run --rm unimate ask --file /app/examples/study.csv 'Analyze this CSV.'
docker compose -p $project run --rm unimate ask 'Analyze my Java developer skill gaps and recommend the next milestone.'
docker compose -p $project run --rm unimate ask 'Analyze my weak Java topics, recommend prerequisites, then propose practice tasks without creating them.'
```

For a real PDF, mount one selected host file read-only (replace the path only):

```powershell
$pdf = (Resolve-Path 'C:\path\to\lecture.pdf').Path
docker compose -p $project run --rm -v "${pdf}:/input/lecture.pdf:ro" unimate ask --file /input/lecture.pdf 'Summarize this document and cite its pages.'
```

Verify scheduling/approval in one interactive session so session-local authority is preserved. Preview a schedule or document objective, approve with its displayed phrase (or an allowed unambiguous short phrase), replay the approval to verify idempotency, then create a second proposal and cancel it. Inspect `/tasks` and `/goals` before and after; no write may occur before approval or after cancellation.

Persistence, backup and isolated restore:

```powershell
docker compose -p $project run --rm unimate tasks list
docker compose -p $project run --rm unimate database backup /data/security-backup.sqlite3
$restoreVolume = 'unimate-security-candidate-restore'
docker volume create $restoreVolume
docker compose -p $project run --rm --user 0:0 -v "${restoreVolume}:/restore" --entrypoint sh unimate -c 'chown 10001:10001 /restore && chmod 750 /restore'
docker compose -p $project run --rm -v "${restoreVolume}:/restore" unimate database restore /data/security-backup.sqlite3 --to /restore
docker compose -p $project run --rm -e UNIMATE_DATA=/restore -v "${restoreVolume}:/restore" unimate database check
docker compose -p $project run --rm -e UNIMATE_DATA=/restore -v "${restoreVolume}:/restore" unimate tasks list
```

Do not remove either volume until its contents are no longer needed. The scan and runtime-control evidence is recorded, but the remaining functional commands above are retained because full hardened functional acceptance is incomplete.

## Residual risks

- Unfixed Debian/Poppler/Expat CVEs remain until a compatible distribution package exists and is verified by a fresh scan.
- Poppler processes untrusted native-format input. Limits and sandbox-like container controls reduce but do not eliminate parser exploitation or denial of service.
- Docker's network path to host Ollama remains required; Compose does not authenticate or encrypt that local endpoint.
- SQLite data and backups are not encrypted at rest. The named volume is deliberately writable.
- Session-local approvals and long-context limitations documented by the release remain unchanged.

