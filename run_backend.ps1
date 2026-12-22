Write-Host "Ajna now starts all local services together."
& python -B (Join-Path $PSScriptRoot "start.py") @args
exit $LASTEXITCODE
