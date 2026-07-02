"""
app.py

FastAPI backend for the Weekly Report Auditor MVP.

Endpoints:
    GET  /            -> Serves the single-page frontend.
    POST /audit        -> Accepts a PDF/DOCX/TXT upload, extracts its text,
                           sends it to Gemini, and returns the structured audit.
"""

from __future__ import annotations

import pathlib
import tempfile
import uuid

from dotenv import load_dotenv
from fastapi import FastAPI, File, HTTPException, Request, UploadFile
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from extractor import ExtractionError, extract_text
from gemini import GeminiError, audit_report

load_dotenv()  # Load GEMINI_API_KEY (and optional GEMINI_MODEL) from .env

BASE_DIR = pathlib.Path(__file__).resolve().parent
UPLOAD_DIR = BASE_DIR / "uploads"
UPLOAD_DIR.mkdir(exist_ok=True)

ALLOWED_EXTENSIONS = {".pdf", ".docx", ".txt"}
MAX_FILE_SIZE_BYTES = 10 * 1024 * 1024  # 10 MB safety cap

app = FastAPI(title="Weekly Report Auditor")

app.mount("/static", StaticFiles(directory=str(BASE_DIR / "static")), name="static")
templates = Jinja2Templates(directory=str(BASE_DIR / "templates"))


@app.get("/", response_class=HTMLResponse)
async def index(request: Request):
    """Serve the single-page frontend."""
    return templates.TemplateResponse("index.html", {"request": request})


@app.post("/audit")
async def audit(file: UploadFile = File(...)) -> dict:
    """
    Accept an uploaded weekly report, extract its text, and return an
    AI-generated structured audit.
    """
    suffix = pathlib.Path(file.filename or "").suffix.lower()
    if suffix not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file type '{suffix}'. Allowed: PDF, DOCX, TXT.",
        )

    # Save to a uniquely named temp file inside uploads/ to avoid collisions.
    temp_name = f"{uuid.uuid4().hex}{suffix}"
    temp_path = UPLOAD_DIR / temp_name

    try:
        contents = await file.read()
        if len(contents) > MAX_FILE_SIZE_BYTES:
            raise HTTPException(status_code=400, detail="File is too large (max 10 MB).")
        if not contents:
            raise HTTPException(status_code=400, detail="Uploaded file is empty.")

        temp_path.write_bytes(contents)

        report_text = extract_text(str(temp_path), file.filename or "")
        result = audit_report(report_text)
        return result

    except ExtractionError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except GeminiError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    except HTTPException:
        raise
    except Exception as exc:  # noqa: BLE001 - final safety net, never leak internals
        raise HTTPException(status_code=500, detail=f"Unexpected server error: {exc}") from exc
    finally:
        # Always clean up the temp file, even on failure.
        temp_path.unlink(missing_ok=True)
