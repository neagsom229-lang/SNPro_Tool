Write-Host "Running Ruff linter..." -ForegroundColor Cyan
python -m ruff check .
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

Write-Host "Running Pytest test suite..." -ForegroundColor Cyan
python -m pytest
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

Write-Host "All checks passed successfully!" -ForegroundColor Green
