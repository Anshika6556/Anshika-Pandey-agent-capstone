$ErrorActionPreference = "Stop"
Set-Location (Split-Path $PSScriptRoot -Parent)
python -m scripts.seed_repo
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
python -m streamlit run src/app.py
exit $LASTEXITCODE
