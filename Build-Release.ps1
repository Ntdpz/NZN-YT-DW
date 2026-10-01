param([string]$InnoCompiler = '', [switch]$SkipPortable, [string]$SingleDirectory = 'dist\single', [string]$ReleaseDirectory = 'dist\release')
$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
$taskPython = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
if (-not $InnoCompiler) {
    foreach ($taskCandidate in @('build\compiler\inno\ISCC.exe', 'C:\Program Files\Inno Setup 7\ISCC.exe', 'C:\Program Files (x86)\Inno Setup 6\ISCC.exe')) {
        if (Test-Path -LiteralPath $taskCandidate) { $InnoCompiler = (Resolve-Path -LiteralPath $taskCandidate).Path; break }
    }
}
if (-not $InnoCompiler -or -not (Test-Path -LiteralPath $InnoCompiler)) { throw 'Install Inno Setup or specify -InnoCompiler with the path to ISCC.exe.' }
if (-not $SkipPortable) { & (Join-Path $PSScriptRoot 'Build.ps1') }
$taskQtDirectory = Join-Path $PSScriptRoot '.venv\Lib\site-packages\PySide6'
$taskOriginalPath = $env:PATH
try {
    $env:PATH = (Join-Path $PSScriptRoot '.venv\Scripts')+';'+$taskQtDirectory+';'+(Join-Path $env:WINDIR 'System32')+';'+$env:WINDIR
    $taskArguments = @('-m','PyInstaller','--noconfirm','--clean','--windowed','--onefile','--name','YT-DW','--distpath',$SingleDirectory,'--workpath','build\single','--specpath','build\single','--icon',(Join-Path $PSScriptRoot 'ui\app.ico'),'--manifest',(Join-Path $PSScriptRoot 'app.manifest'),'--version-file',(Join-Path $PSScriptRoot 'packaging\version-info.txt'))
    foreach ($taskResource in @(@('ui','ui'),@('tokens.css','.'),@('dist\YT-DW\tools','tools'),@('THIRD_PARTY.md','.'),@('README.md','.'),@('TEST_RESULTS.md','.'),@('docs','docs'))) {
        $taskArguments += @('--add-data',((Join-Path $PSScriptRoot $taskResource[0])+';'+$taskResource[1]))
    }
    Get-ChildItem -LiteralPath $taskQtDirectory -Filter '*140*.dll' | ForEach-Object { $taskArguments += @('--add-binary',($_.FullName+';.')) }
    $taskArguments += (Join-Path $PSScriptRoot 'main.py')
    & $taskPython @taskArguments
    if ($LASTEXITCODE -ne 0) { throw 'Single-file build failed.' }
} finally { $env:PATH = $taskOriginalPath }
New-Item -ItemType Directory -Path $ReleaseDirectory -Force | Out-Null
Copy-Item -LiteralPath (Join-Path $SingleDirectory 'YT-DW.exe') -Destination (Join-Path $ReleaseDirectory 'YT-DW-Single-x64.exe') -Force
& $InnoCompiler ('/DReleaseDirectory='+(Resolve-Path -LiteralPath $ReleaseDirectory).Path) (Join-Path $PSScriptRoot 'packaging\installer.iss')
if ($LASTEXITCODE -ne 0) { throw 'Installer compilation failed.' }
& $taskPython packaging\package_release.py $ReleaseDirectory
if ($LASTEXITCODE -ne 0) { throw 'Release packaging failed.' }
Write-Output ('Ready: '+$ReleaseDirectory+' (single EXE, ZIP, installer, SHA256SUMS.txt)')
