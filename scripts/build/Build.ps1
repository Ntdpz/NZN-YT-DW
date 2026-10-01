$ErrorActionPreference = 'Stop'
$taskRoot = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '..\..')).Path
Set-Location -LiteralPath $taskRoot
$taskPython = Join-Path $taskRoot '.venv\Scripts\python.exe'
$taskPortable = Join-Path $taskRoot 'dist\YT-DW'
if (Get-Process -Name 'YT-DW' -ErrorAction SilentlyContinue | Where-Object { $_.Path -eq (Join-Path $taskPortable 'YT-DW.exe') }) { throw 'Close YT-DW before rebuilding.' }
$taskBackup = Join-Path $taskRoot ('build\user-data-'+(Get-Date -Format 'yyyyMMdd-HHmmss-fff'))
foreach ($taskName in @('data','Downloads')) {
    $taskSource = Join-Path $taskPortable $taskName
    if (Test-Path -LiteralPath $taskSource) {
        New-Item -ItemType Directory -Path $taskBackup -Force | Out-Null
        Copy-Item -LiteralPath $taskSource -Destination $taskBackup -Recurse -Force
    }
}
$taskPath = $env:PATH
$taskQt = Join-Path $taskRoot '.venv\Lib\site-packages\PySide6'
try {
    $env:PATH = (Join-Path $taskRoot '.venv\Scripts')+';'+$taskQt+';'+(Join-Path $env:WINDIR 'System32')+';'+$env:WINDIR
    $env:YT_DW_ONEFILE = '0'
    & $taskPython -m PyInstaller --noconfirm --clean --workpath build\portable scripts\build\application.spec
    if ($LASTEXITCODE -ne 0) { throw 'Portable build failed.' }
} finally { $env:PATH = $taskPath; Remove-Item Env:YT_DW_ONEFILE -ErrorAction SilentlyContinue }
Get-ChildItem -LiteralPath $taskQt -Filter '*140*.dll' | ForEach-Object { Copy-Item -LiteralPath $_.FullName -Destination (Join-Path $taskPortable '_internal') -Force }
Copy-Item -LiteralPath (Join-Path $taskRoot 'vendor\tools') -Destination $taskPortable -Recurse -Force
foreach ($taskPackage in @('pyside6','pyside6_addons','pyside6_essentials','shiboken6')) {
    $taskSource = Join-Path $taskRoot ('.venv\Lib\site-packages\'+$taskPackage+'-6.11.2.dist-info\licenses')
    if (Test-Path -LiteralPath $taskSource) {
        $taskTarget = Join-Path $taskPortable ('tools\licenses\'+$taskPackage)
        New-Item -ItemType Directory -Path $taskTarget -Force | Out-Null
        Copy-Item -LiteralPath $taskSource -Destination $taskTarget -Recurse -Force
    }
}
Copy-Item -LiteralPath (Join-Path $taskRoot 'README.md'),(Join-Path $taskRoot 'THIRD_PARTY.md') -Destination $taskPortable -Force
foreach ($taskName in @('data','Downloads')) {
    $taskSource = Join-Path $taskBackup $taskName
    if (Test-Path -LiteralPath $taskSource) { Copy-Item -LiteralPath $taskSource -Destination $taskPortable -Recurse -Force }
}
Write-Output 'Ready: dist\YT-DW\YT-DW.exe'
