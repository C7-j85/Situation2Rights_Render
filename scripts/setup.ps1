# One-time setup (run from the project root in PowerShell)
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
if (-not (Test-Path .env)) { Copy-Item .env.example .env; Write-Host "Created .env - edit it and add your GEMINI_API_KEY and ADMIN_SECRET" }
Push-Location frontend; npm install; npm run build; Pop-Location
Write-Host "Setup done. The legal indexes shipped in data\ are ready to use. Run scripts\run_all.ps1"
