# Working on YT-DW

Keep Thai UI text readable and retain keyboard accessibility, the inline player,
download formats, queue recovery and Windows Downloads default.

## Security is a product requirement

Read `SECURITY.md` before changing networking, preview playback, bridge slots,
subprocesses, file handling, dependencies or update/build behavior. Review the
affected trust boundary alongside performance and maintenance. Keep remote pages
away from the privileged WebChannel, retain Chromium sandbox/TLS checks, validate
inputs at the backend and pass subprocess argument lists without a shell. Do not
execute downloaded files or add credential/cookie access or telemetry silently.
Record which security checks were actually performed and which remain planned.
Explain that local conversion still requires source/CDN access for downloads and
YouTube access for inline playback; do not promise offline or anonymous operation.

## Required architecture hook

When updating or adding functionality, review and update the affected Archify
specifications in `docs/architecture/` and the behavior/source mapping in its README.
Explain new paths, states, dependencies or failure handling; do not merely refresh
hashes. Run:

```powershell
.venv/Scripts/python.exe scripts/maintenance/architecture.py update
.venv/Scripts/python.exe scripts/maintenance/architecture.py check
```

Open both delivered HTML files. For visual/layout changes run Archify `visual-check`
and inspect its light/dark screenshots. The pre-commit hook checks the staged
source, specifications and HTML against `manifest.json`; CI repeats the check.
Install the local hook with `git config core.hooksPath .githooks`.
The hash check detects stale documents, but cannot prove that a diagram describes
the behavior correctly. Agents and maintainers must make that semantic review.

## Layout and validation

- `src/yt_dw/core`: queue state and scheduling rules.
- `src/yt_dw/services`: subprocesses, tool arguments, metadata and OS paths.
- `src/yt_dw/desktop`: Qt bridge and isolated YouTube player.
- `assets/ui`: local HTML/CSS/JS and fonts.
- `scripts/build`: one packaging policy, installer and release verification.
- `tests/unit`, `tests/ui`, `tests/integration`: increasing validation scope.
- `vendor/tools`: downloaded Windows dependencies; licenses are tracked.
- `build` and `dist`: generated outputs; never use these as source folders.

Run unit tests after functional changes:
`.venv/Scripts/python.exe -m unittest discover -s tests/unit -v`.
Run the affected real Qt/integration checks. Verify distributables with
`scripts/build/verify_release.py` after packaging changes.

Never delete user `data`, `Downloads`, custom download destinations, or backups
containing unique user files during cleanup. Confirm recursive targets are inside
the repository. Preserve Qt software rendering and WebEngine native dependencies.
Do not remove codecs or player support just to reduce file size.
