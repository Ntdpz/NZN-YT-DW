$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
if (-not (Test-Path -LiteralPath '.venv\Scripts\python.exe')) {
    & python -m venv .venv
    if ($LASTEXITCODE -ne 0) { throw 'Python 3.10+ is required.' }
}
& .\.venv\Scripts\python.exe -m pip install -r requirements.txt
if ($LASTEXITCODE -ne 0) { throw 'Package installation failed.' }
& .\.venv\Scripts\python.exe -m pip install --no-deps -e .
if ($LASTEXITCODE -ne 0) { throw 'Source package installation failed.' }
& .\.venv\Scripts\python.exe scripts/dev/fetch_tools.py
if ($LASTEXITCODE -ne 0) { throw 'Native dependency verification failed.' }
git config core.hooksPath .githooks
Write-Output 'Setup complete. Open Start.cmd.'
