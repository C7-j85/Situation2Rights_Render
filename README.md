# Situation2Rights (folder: AgenticSituation2Rights)

> Situation2Rights is an educational legal-awareness system. It does not provide legal advice, determine whether a legal violation has occurred, guarantee a legal remedy, or predict a court's decision. Consult a qualified legal professional for advice about your circumstances.

Describe a situation in plain language → urgency screen → fact extraction → one-at-a-time clarification → hybrid legal retrieval →
applicability classification → limitation/remedy check → counter-analysis → **independent verification** → action plan → report with the
**exact original wording** of each provision (always copied from the indexed source, never generated).

**Read `docs/implementation_status.md` for exactly what has been executed and what is still limited.**

## What is indexed (and what is not)
Constitution of India (edition as on 1 May 2026, 504 Articles + Preamble + 12 Schedules), BNSS 2023 (531 sections), BNS 2023 (357), Karnataka
Education Act 1983 (140, OCR), Karnataka Police Act 1963 (56 - **partial**), Karnataka Civil Services (General Recruitment) Rules 1977 (21 rules),
PCR Act 1955 (8 - **partial**), SC/ST (PoA) Act 1989 (21 - **partial**, abridged file), RTE Act 2009 (10 - **partial**, scanned). The "CCS Conduct Rules"
PDF you supplied is a slide deck, so it is registered but **not** used as evidence. Details and gaps: `docs/data_collection_report.md`.
This is **not** complete coverage of Indian or Karnataka law.

## 1. Prerequisites (Windows)
* Python 3.14.1 (as specified; if a package has no wheel for it see `docs/dependency_compatibility.md`)
* Node.js 20 or 22 LTS + npm, Git
* A Google AI Studio API key: https://aistudio.google.com/ → *Get API key*
* **Tesseract OCR** (only needed to re-OCR the two scanned PDFs; OCR results for the supplied files are already cached in `data/processed/ocr_cache`, so you can skip it unless you add new scanned PDFs): https://github.com/UB-Mannheim/tesseract/wiki

## 2. Backend setup (PowerShell, from the project root)
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1            # if blocked:  Set-ExecutionPolicy -Scope Process Bypass
python -m pip install --upgrade pip
pip install -r requirements.txt
Copy-Item .env.example .env
notepad .env                            # set GEMINI_API_KEY=<your key>, ADMIN_SECRET=<a long random string>
```
The default model `gemini-3.5-flash` was checked against Google's model list (Dec 2026). If Google retires or renames it, the backend
automatically tries `gemini-3.5-flash-lite`, `gemini-3.1-flash-lite` and `gemini-2.5-flash`. To see the models your key can use:
```powershell
python -c "from app.services.gemini_service import GeminiService as G; print('\n'.join(G().list_models()))"
```
After starting the backend, open http://127.0.0.1:8000/api/llm-check - `{"ok":true,"model":"..."}` means Gemini really works;
otherwise it shows the exact reason (bad key, quota, model).

The legal indexes (Constitution, BNSS, BNS, RTE, Karnataka Acts...) are **already included** in `data\`, so you can skip the next step
unless you add or change documents.

Rebuild the indexes only if you changed documents (≈1-3 minutes; the first run downloads the BGE embedding model, which needs internet):
```powershell
python -m app.rag.ingestion --ingest-all
# no internet / embedding problems?  keyword-only index:
python -m app.rag.ingestion --ingest-all --no-vectors
```
Success: each document prints `sections=… status=active`, the Constitution prints `validation passed=True`, and the last line shows
`vector index: ok (N vectors)` (or `UNAVAILABLE - …`; the app still works in keyword-only mode and says so in every report).

**PDF backend.** `S2R_EXTRACTION_BACKEND=auto` tries **pypdfium2 first** (the only backend the parser was validated on) and PyMuPDF second.
Your earlier test run used PyMuPDF and its different text ordering lost three Articles (174, 243N, 243O); the default now avoids that.
You can still force it (`pymupdf`) - ingestion validates against the PDF's own contents list and will fail loudly rather than index a damaged copy.

## 3. Run the full application
**Option A - one terminal (simplest, recommended).** Serves the web UI and the API together:
```powershell
.\scripts\run_all.ps1
```
Open **http://127.0.0.1:8000**. (First run builds the frontend; this needs Node.js.)

**Option B - two terminals (development with hot reload).** Both must stay open.
Terminal 1 (backend):
```powershell
.\.venv\Scripts\Activate.ps1
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```
Terminal 2 (frontend):
```powershell
cd frontend
npm install
npm run dev
```
| What | Option A | Option B |
|---|---|---|
| App | http://127.0.0.1:8000 | http://127.0.0.1:5173 |
| Admin panel | http://127.0.0.1:8000/admin | http://127.0.0.1:5173/admin (sign in with `ADMIN_SECRET`) |
| Swagger | http://127.0.0.1:8000/docs | same |
| Health / Gemini check | http://127.0.0.1:8000/health , /api/llm-check | same |

**How the frontend is connected.** The browser calls relative URLs (`/api/...`). In Option A FastAPI serves both, so they are the same origin.
In Option B the Vite dev server forwards `/api`, `/admin`, `/health` to `http://127.0.0.1:8000` (change with `VITE_BACKEND_URL` in
`frontend/.env`), and if that proxy is unavailable the app retries the backend directly (`VITE_API_BASE`, default `http://127.0.0.1:8000`; CORS allows any
localhost port). A red banner appears at the top of the site when the backend cannot be reached, and an amber banner when the Gemini key is missing.

## 4. Testing
```powershell
python -m pytest                                     # all backend tests (68 passed in the final build run)
python -m pytest tests/test_pipeline.py -q           # agents/orchestrator with a scripted fake LLM
python -m pytest tests/test_acts.py -q               # Act parsing + cross-document retrieval on the real PDFs
python scripts/run_tests_fallback.py                 # runs pytest if installed (the old standalone mode cannot run fixture-based tests and skips them)
Invoke-RestMethod http://127.0.0.1:8000/health
$b = @{description="I received a government appointment letter, joined the department, but my appointment was cancelled without a proper explanation."; jurisdiction="Karnataka"} | ConvertTo-Json
Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8000/api/analyze -ContentType "application/json" -Body $b
cd frontend; npm run build                           # type-checks and builds the frontend
```
Tests build the indexes automatically if they are missing. Success = `passed` with no failures. Frontend success = `npm run build` ends with `built in …`.

## 4b. Speed
Typical analysis time is 10-30 s with Gemini (several model calls run in sequence). This version: keeps one shared ChromaDB client instead of reopening it for
every query, caches query embeddings, reuses the Gemini HTTP client, limits Gemini "thinking" (`thinking_level=low`), shortens the evidence sent to the model,
runs the rights and limitation calls in parallel, and times out a hung Gemini call after 60 s. Every response from `/api/analyze` includes `timings`
(seconds per stage) - open it in Swagger (`/docs`) to see which stage is slow. If it is still slow: (1) set `GEMINI_MODEL=gemini-3.5-flash-lite` in `.env` (faster, cheaper),
(2) free-tier rate limits cause automatic 2.5 s retries - check `/api/llm-check`, (3) the very first request after start-up loads the embedding model (a few seconds).

## 4c. Reading the result
The report is now short by design: a one-sentence summary, compact rights cards (one plain sentence each; conditions, exceptions and the exact legal wording are behind
"Details"), a numbered step-by-step flow diagram, and small panels for documents to keep, deadlines, who can help and what to avoid. Everything else is under "More detail".
Clarification is limited to 3 questions, and answering them does not call Gemini again until the last one.

## 5. Admin: updating legal documents
Admin panel → upload a PDF with an existing *doc id* → it is parsed and validated as a **new version** (historical files are never overwritten) →
compare with the previous version → **Activate** → press *Re-ingest* to rebuild vectors → *Roll back* if needed. Updating the Constitution itself is done with
`python -m app.rag.ingestion --constitution PATH`.

## 6. Troubleshooting
* **`No matching distribution` / wheel error on Python 3.14** - install packages one by one (`pip install <name>`), note the failing one and read `docs/dependency_compatibility.md`.
* **onnxruntime / fastembed errors** - install the Microsoft Visual C++ Redistributable; meanwhile use `--no-vectors`.
* **chromadb install fails** - needs a wheel or C++ build tools; use `--no-vectors` (keyword search still works; reports say semantic search is off).
* **`GEMINI_API_KEY is not set` / Gemini errors** - edit `.env`, restart the backend. Without Gemini the app still lists provisions with their exact text but cannot classify applicability or ask questions (stated in the report).
* **401 on admin** - `ADMIN_SECRET` in `.env` must not be `change-me`; restart the backend after editing.
* **Port in use** - `python -m uvicorn app.main:app --port 8001`, then in `frontend\\.env` put `VITE_BACKEND_URL=http://127.0.0.1:8001` (Option B) or open port 8001 (Option A).
* **Frontend shows 'Cannot reach the server'** - the backend is not running or crashed: look at the backend terminal; check http://127.0.0.1:8000/health in a browser.
* **Report says 'provisions listed without applicability analysis'** - Gemini is not configured or failing: open /api/llm-check for the reason.
* **`PermissionError WinError 32` in tests** - fixed in this version (SQLite connections are now always closed).
* **`npm install` errors** - use Node 20/22 LTS, delete `frontend/node_modules` and retry.
* **Scanned PDF OCR fails** - install Tesseract and set `TESSERACT_CMD` in `.env`.
* **Ingestion fails validation with PyMuPDF** - run with `--backend pypdfium2`.

## 7. Known limitations
See `docs/implementation_status.md`. Highlights: partial coverage of several Acts; no judgments or government orders; no verified limitation rules
(deadlines always say "cannot calculate" until rules with official sources are added to `data/legal_rules/limitation_rules.json`); no emergency phone numbers
are shipped (add verified ones to `data/manifests/emergency_resources.json`); English only; Karnataka only.

## 6. Deploying to GitHub and Render
**GitHub** (PowerShell, project root; create an EMPTY repository on github.com first - no README/.gitignore):
```powershell
git init
git branch -M main
git add .
git status                      # check: no .env, .venv, node_modules, data\indexes
git commit -m "Initial commit: Situation2Rights"
git remote add origin https://github.com/<your-user>/<your-repo>.git
git push -u origin main
```
**Render** - New + > Web Service > connect the repository, then fill in:

| Field | Value |
|---|---|
| Language / Runtime | Python 3 |
| Branch | main |
| Root Directory | (leave empty) |
| Build Command | `bash scripts/render_build.sh` |
| Start Command | `python -m uvicorn app.main:app --host 0.0.0.0 --port $PORT` |
| Health Check Path | `/health` |
| Instance type | Starter or larger (Free = 512 MB RAM, likely too small) |

Environment variables: `PYTHON_VERSION=3.14.1` (use a 3.12.x value if a package has no wheel for 3.14), `GEMINI_API_KEY`, `ADMIN_SECRET`,
`GEMINI_MODEL=gemini-3.5-flash`, `FASTEMBED_CACHE_PATH=/opt/render/project/src/.fastembed`.
The disk is ephemeral: saved analysis sessions and admin uploads are lost on every deploy/restart. The site is then at `https://<service>.onrender.com`
(Swagger at `/docs`, Gemini check at `/api/llm-check`).

**Low-memory / Render free plan:** set `S2R_DENSE=off`. The build then skips the embedding model and ChromaDB, and the app uses keyword (BM25) retrieval only
(reports say so). Retrieval is less able to match everyday wording to legal text, but the app runs in 512 MB.
