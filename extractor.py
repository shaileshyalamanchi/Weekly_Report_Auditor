"""
extractor.py

Handles text extraction from uploaded report files.
Supports PDF (PyMuPDF), DOCX (python-docx), and TXT (UTF-8) formats.
"""

from __future__ import annotations

import pathlib

import fitz  # PyMuPDF
from docx import Document


class ExtractionError(Exception):
    """Raised when text cannot be extracted from a file."""


def extract_text(file_path: str, original_filename: str) -> str:
    """
    Extract raw text from a file on disk, dispatching by file extension.

    Args:
        file_path: Path to the file saved on disk (temp/uploads location).
        original_filename: The original filename, used to determine file type.

    Returns:
        The extracted plain text content.

    Raises:
        ExtractionError: If the file type is unsupported or extraction fails,
            or if no readable text could be found in the file.
    """
    suffix = pathlib.Path(original_filename).suffix.lower()

    if suffix == ".pdf":
        text = _extract_pdf(file_path)
    elif suffix == ".docx":
        text = _extract_docx(file_path)
    elif suffix == ".txt":
        text = _extract_txt(file_path)
    else:
        raise ExtractionError(
            f"Unsupported file type '{suffix}'. Only PDF, DOCX, and TXT are supported."
        )

    text = text.strip()
    if not text:
        raise ExtractionError(
            "No readable text could be extracted from this file. "
            "It may be empty, scanned/image-based, or corrupted."
        )

    return text


def _extract_pdf(file_path: str) -> str:
    """Extract text from a PDF using PyMuPDF."""
    try:
        chunks: list[str] = []
        with fitz.open(file_path) as doc:
            for page in doc:
                chunks.append(page.get_text())
        return "\n".join(chunks)
    except Exception as exc:  # noqa: BLE001 - surface as a clean ExtractionError
        raise ExtractionError(f"Failed to read PDF file: {exc}") from exc


def _extract_docx(file_path: str) -> str:
    """Extract text from a DOCX file using python-docx (paragraphs + tables)."""
    try:
        doc = Document(file_path)
        chunks: list[str] = [p.text for p in doc.paragraphs if p.text.strip()]

        # Also pull text out of any tables, since weekly reports often use them.
        for table in doc.tables:
            for row in table.rows:
                row_text = " | ".join(cell.text.strip() for cell in row.cells)
                if row_text.strip(" |"):
                    chunks.append(row_text)

        return "\n".join(chunks)
    except Exception as exc:  # noqa: BLE001
        raise ExtractionError(f"Failed to read DOCX file: {exc}") from exc


def _extract_txt(file_path: str) -> str:
    """Read a plain UTF-8 text file."""
    try:
        with open(file_path, "r", encoding="utf-8", errors="replace") as f:
            return f.read()
    except Exception as exc:  # noqa: BLE001
        raise ExtractionError(f"Failed to read TXT file: {exc}") from exc
