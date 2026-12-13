# ONE-TERMINAL MODE: builds the frontend once and serves UI + API from http://127.0.0.1:8000
# Run from the project root.
.\.venv\Scripts\Activate.ps1
if (-not (Test-Path frontend\dist\index.html)) {
  Push-Location frontend
  if (-not (Test-Path node_modules)) { npm install }
  npm run build
  Pop-Location
}
Write-Host "Open http://127.0.0.1:8000  (Swagger: /docs, Gemini check: /api/llm-check)"
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
