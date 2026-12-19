$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
$Python = Join-Path $Root ".venv\Scripts\python.exe"
if (-not (Test-Path -LiteralPath $Python)) {
    Write-Host "Project virtual environment not found. Recreate .venv and install requirements.txt." -ForegroundColor Red
    exit 1
}
$env:PYTHONPATH = Join-Path $Root "src"
& $Python (Join-Path $Root "run.py") @args
exit $LASTEXITCODE
