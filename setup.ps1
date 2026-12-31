$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
$python = (Get-Command python -ErrorAction Stop).Source
& $python -c "import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)"
if ($LASTEXITCODE -ne 0) { throw 'Python 3.10 or newer is required.' }
if (Test-Path -LiteralPath (Join-Path $PSScriptRoot 'settings.json')) {
    & $python collect.py
} else {
    & $python collect.py --bind-latest
}
if ($LASTEXITCODE -ne 0) { throw 'Collection failed. See status.txt.' }
& (Join-Path $PSScriptRoot 'install-task.ps1')
Write-Output 'Open index.html to view the dashboard.'
