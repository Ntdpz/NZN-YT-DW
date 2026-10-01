$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
$taskPython = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $taskPython)) { throw 'Run Setup.ps1 first.' }
# PyInstaller recreates its output folder. Preserve the user's files before collection.
$taskPortable = Join-Path $PSScriptRoot 'dist\YT-DW'
if (Get-Process -Name 'YT-DW' -ErrorAction SilentlyContinue | Where-Object { $_.Path -eq (Join-Path $taskPortable 'YT-DW.exe') }) {
    throw 'Close YT-DW before rebuilding the portable application.'
}
$taskBackup = Join-Path $PSScriptRoot ('build\user-data-'+(Get-Date -Format 'yyyyMMdd-HHmmss-fff'))
foreach ($taskUserDirectory in @('data','Downloads')) {
    $taskSource = Join-Path $taskPortable $taskUserDirectory
    if (Test-Path -LiteralPath $taskSource) {
        New-Item -ItemType Directory -Path $taskBackup -Force | Out-Null
        Copy-Item -LiteralPath $taskSource -Destination $taskBackup -Recurse -Force
    }
}
$taskOriginalPath = $env:PATH
$taskQtDirectory = Join-Path $PSScriptRoot '.venv\Lib\site-packages\PySide6'
try {
    # Keep unrelated native runtimes (for example Poppler ICU) out of DLL discovery.
    $env:PATH = (Join-Path $PSScriptRoot '.venv\Scripts')+';'+$taskQtDirectory+';'+(Join-Path $env:WINDIR 'System32')+';'+$env:WINDIR
    & $taskPython -m PyInstaller --noconfirm --clean --windowed --onedir --name YT-DW --icon ui/app.ico --manifest app.manifest --version-file packaging/version-info.txt --add-data 'ui;ui' --add-data 'tokens.css;.' main.py
    if ($LASTEXITCODE -ne 0) { throw 'Build failed.' }
} finally {
    $env:PATH = $taskOriginalPath
}
# Use the runtime shipped with Qt, which also supports the bundled Python.
Get-ChildItem -LiteralPath $taskQtDirectory -Filter '*140*.dll' | ForEach-Object {
    Copy-Item -LiteralPath $_.FullName -Destination (Join-Path $PSScriptRoot 'dist\YT-DW\_internal') -Force
}
Copy-Item -LiteralPath (Join-Path $PSScriptRoot 'tools') -Destination (Join-Path $PSScriptRoot 'dist\YT-DW') -Recurse -Force
foreach ($taskPackage in @('pyside6','pyside6_addons','pyside6_essentials','shiboken6')) {
    $taskLicenseSource = Join-Path $PSScriptRoot ('.venv\Lib\site-packages\'+$taskPackage+'-6.11.2.dist-info\licenses')
    if (Test-Path -LiteralPath $taskLicenseSource) {
        $taskLicenseTarget = Join-Path $PSScriptRoot ('dist\YT-DW\tools\licenses\'+$taskPackage)
        New-Item -ItemType Directory -Path $taskLicenseTarget -Force | Out-Null
        Copy-Item -LiteralPath $taskLicenseSource -Destination $taskLicenseTarget -Recurse -Force
    }
}
Copy-Item -LiteralPath (Join-Path $PSScriptRoot 'README.md'),(Join-Path $PSScriptRoot 'THIRD_PARTY.md') -Destination (Join-Path $PSScriptRoot 'dist\YT-DW') -Force
foreach ($taskUserDirectory in @('data','Downloads')) {
    $taskSaved = Join-Path $taskBackup $taskUserDirectory
    if (Test-Path -LiteralPath $taskSaved) {
        Copy-Item -LiteralPath $taskSaved -Destination $taskPortable -Recurse -Force
    }
}
Write-Output 'Ready: dist\YT-DW\YT-DW.exe'
