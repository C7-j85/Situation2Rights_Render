# Dependency compatibility report

**Status: partially verified.** Your machine (Python 3.14.1, Windows) already installed and ran this stack (pytest ran; `/health` OK). In the fix sandbox (Python 3.12) FastAPI 0.168, Pydantic 2.14, LangGraph 1.3, google-genai 3.9, PyMuPDF 2.2, pypdfium2 5.15 and rank-bm25 were installed and used. FastEmbed/ChromaDB were not installed there.

Original note: The build sandbox had no internet access, Python 3.12.3 (not 3.14.1) and none of FastAPI,
ChromaDB, FastEmbed, LangGraph, google-genai, PyMuPDF or pytest. Python 3.14.1 and Windows wheel availability for the
selected stack (FastEmbed → ONNX Runtime, ChromaDB, PyMuPDF, LangGraph) were therefore **not checked**.

What *was* run (Python 3.12.3): pypdfium2, requests, beautifulsoup4/lxml, python-dotenv, plus the standard library.

Check on your machine, in this order, and tell me the first failure:
```powershell
python --version
python -m pip install --dry-run onnxruntime fastembed chromadb pymupdf langgraph google-genai fastapi uvicorn
```
If a package has no cp314 wheel, options that keep the architecture: install the same package on a Python 3.13 virtualenv
(a deviation from the mandatory 3.14.1 - your decision), or pin an older compatible release. Nothing was downgraded silently.
