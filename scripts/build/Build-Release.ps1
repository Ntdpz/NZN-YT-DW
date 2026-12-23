param([string]$InnoCompiler = '', [switch]$SkipPortable, [string]$SingleDirectory = 'dist\single', [string]$ReleaseDirectory = 'dist\release')
$ErrorActionPreference = 'Stop'
$taskRoot = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '..\..')).Path
Set-Location -LiteralPath $taskRoot
$taskPython = Join-Path $taskRoot '.venv\Scripts\python.exe'
if (-not $InnoCompiler) {
    foreach ($taskCandidate in @('build\compiler\inno\ISCC.exe','C:\Program Files\Inno Setup 7\ISCC.exe','C:\Program Files (x86)\Inno Setup 6\ISCC.exe',
            (Join-Path $env:LOCALAPPDATA 'Programs\Inno Setup 7\ISCC.exe'), (Join-Path $env:LOCALAPPDATA 'Programs\Inno Setup 6\ISCC.exe'))) {
        if (Test-Path -LiteralPath $taskCandidate) { $InnoCompiler = (Resolve-Path -LiteralPath $taskCandidate).Path; break }
    }
}
if (-not $InnoCompiler) { throw 'Install Inno Setup or pass -InnoCompiler.' }
if (-not $SkipPortable) { & (Join-Path $PSScriptRoot 'Build.ps1') }
$taskPath = $env:PATH
try {
    $env:PATH = (Join-Path $taskRoot '.venv\Scripts')+';'+(Join-Path $taskRoot '.venv\Lib\site-packages\PySide6')+';'+(Join-Path $env:WINDIR 'System32')+';'+$env:WINDIR
    $env:YT_DW_ONEFILE = '1'
    & $taskPython -m PyInstaller --noconfirm --clean --distpath $SingleDirectory --workpath build\single scripts\build\application.spec
    if ($LASTEXITCODE -ne 0) { throw 'Single-file build failed.' }
} finally { $env:PATH = $taskPath; Remove-Item Env:YT_DW_ONEFILE -ErrorAction SilentlyContinue }
New-Item -ItemType Directory -Path $ReleaseDirectory -Force | Out-Null
Copy-Item -LiteralPath (Join-Path $SingleDirectory 'YT-DW.exe') -Destination (Join-Path $ReleaseDirectory 'YT-DW-Single-x64.exe') -Force
& $InnoCompiler ('/DReleaseDirectory='+(Resolve-Path -LiteralPath $ReleaseDirectory).Path) (Join-Path $PSScriptRoot 'installer.iss')
if ($LASTEXITCODE -ne 0) { throw 'Installer build failed.' }
& $taskPython scripts/build/package_release.py $ReleaseDirectory
if ($LASTEXITCODE -ne 0) { throw 'ZIP packaging failed.' }
