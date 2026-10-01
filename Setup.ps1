$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
if (-not (Test-Path -LiteralPath '.venv\Scripts\python.exe')) {
    & python -m venv .venv
    if ($LASTEXITCODE -ne 0) { throw 'Python 3.10+ is required.' }
}
& .\.venv\Scripts\python.exe -m pip install -r requirements.txt
if ($LASTEXITCODE -ne 0) { throw 'Package installation failed.' }
New-Item -ItemType Directory -Path (Join-Path $PSScriptRoot 'tools') -Force | Out-Null
foreach ($toolName in @('yt-dlp','ffmpeg','ffprobe','deno')) {
    $taskDestination = Join-Path $PSScriptRoot ('tools\' + $toolName + '.exe')
    if (Test-Path -LiteralPath $taskDestination) { continue }
    $taskCommand = Get-Command ($toolName+'.exe') -ErrorAction SilentlyContinue
    if ($taskCommand) { Copy-Item -LiteralPath $taskCommand.Source -Destination $taskDestination }
}
if (-not (Test-Path -LiteralPath 'tools\yt-dlp.exe')) {
    $taskRelease = 'https://github.com/yt-dlp/yt-dlp/releases/latest/download/'
    Invoke-WebRequest -Uri ($taskRelease+'yt-dlp.exe') -OutFile 'tools\yt-dlp.exe'
    $taskSums = (Invoke-WebRequest -Uri ($taskRelease+'SHA2-256SUMS')).Content
    $taskExpected = ($taskSums -split "`n" | Where-Object { $_ -match '\s+yt-dlp.exe\s*$' }) -split '\s+' | Select-Object -First 1
    $taskActual = (Get-FileHash -LiteralPath 'tools\yt-dlp.exe' -Algorithm SHA256).Hash
    if (-not $taskExpected -or $taskActual -ne $taskExpected) { throw 'yt-dlp checksum verification failed. Do not run tools\yt-dlp.exe.' }
}
$taskMissing = @('ffmpeg','ffprobe','deno') | Where-Object { -not (Test-Path -LiteralPath ('tools\'+$_+'.exe')) }
if ($taskMissing) { throw ('Missing tools: '+($taskMissing -join ', ')+'. Install FFmpeg and Deno or place their executables in tools, then run Setup.ps1 again.') }
Write-Output 'Setup complete. Open Start.cmd.'
