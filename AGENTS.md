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

## Windows Release

1. Choose a new stable `X.Y.Z` above the current GitHub release and use tag
   `vX.Y.Z`. Update `pyproject.toml`, `src/yt_dw/__init__.py`,
   `scripts/build/version-info.txt` (both tuples and both strings),
   `scripts/build/installer.iss`, and both macOS version fields in
   `scripts/build/application.spec`. The main screen reads the Python version.
   Keep the Inno AppId and the three asset filenames stable.
2. Run the architecture commands, unit tests, affected Qt and security tests,
   and record results in the release notes or release verification receipt.
   Run `./Build-Release.ps1` and then
   `.venv/Scripts/python.exe scripts/build/verify_release.py dist/release` and
   `.venv/Scripts/python.exe tests/integration/app_update_portable.py dist/release`.
   Use a disposable Windows user or VM for installation tests. Keep the
   source commit, generated artifacts and SHA-256 results together.
3. When publication is authorized, stage a GitHub draft for the tested commit.
   Attach exactly `YT-DW-Setup-x64.exe`, `YT-DW-Windows-x64.zip`,
   `YT-DW-Single-x64.exe`, and `SHA256SUMS.txt` from that build. For example:

   ```powershell
   gh release create vX.Y.Z --repo Ntdpz/NZN-YT-DW --target <tested-commit> --draft --title "YT-DW X.Y.Z" --notes-file <release-notes>
   gh release upload vX.Y.Z --repo Ntdpz/NZN-YT-DW dist/release/YT-DW-Setup-x64.exe dist/release/YT-DW-Windows-x64.zip dist/release/YT-DW-Single-x64.exe dist/release/SHA256SUMS.txt
   gh release edit vX.Y.Z --repo Ntdpz/NZN-YT-DW --draft=false --prerelease=false --latest
   ```

   Before publishing, download the draft assets to a fresh folder and compare
   them to the local SHA-256 results. After publishing, check that GitHub
   `releases/latest` serves the intended stable tag and those four assets.
   The app checks only the public latest stable release.
4. Before announcing the release as ready, start all three forms of the
   previous updater-enabled release in a disposable Windows environment.
   Keep a paused queue and a sample user file in each. Use **Check for updates**
   and record the two versions and the offered filename. Installer must offer
   Setup EXE, Portable ZIP must offer Windows ZIP, and single-file must offer
   Single EXE. Use **Update & restart** in each, then check the same path,
   current version, queue, files and Downloads setting after restart. Exercise
   failed Portable launch and verify the old app and files come back using a
   local verified fixture. Record the exact old/new builds and results.
5. For the first release with the updater, earlier public builds need a
   manual install. Use a lower-version test build of the updater to exercise
   this gate and label that baseline in the evidence. If selection, checksum
   or restart fails, hold the readiness announcement. Correct the issue with
   a higher version and repeat the gate. Keep published artifacts immutable.
