# Start the backend (API + built web UI if frontend\dist exists). Run from the project root.
.\.venv\Scripts\Activate.ps1
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
