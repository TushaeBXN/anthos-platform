"""File parsing — PDF, DOCX, plain text. Validates MIME before parsing."""
import os
import magic  # python-magic
from fastapi import HTTPException

ALLOWED_MIME = {
    "application/pdf",
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "text/plain",
    "text/markdown",
    "text/csv",
}

MAX_BYTES = 10 * 1024 * 1024  # 10 MB


def validate_and_parse(tmp_path: str, original_filename: str,
                       raw_bytes: bytes) -> str:
    # 1. Size check
    if len(raw_bytes) > MAX_BYTES:
        raise HTTPException(status_code=413, detail="File too large (max 10 MB).")

    # 2. MIME check against magic bytes — not the filename
    mime = magic.from_buffer(raw_bytes[:2048], mime=True)
    if mime not in ALLOWED_MIME:
        raise HTTPException(
            status_code=415,
            detail=f"File type not allowed: {mime}"
        )

    # 3. Parse
    ext = os.path.splitext(original_filename)[1].lower()
    if mime == "application/pdf":
        return _parse_pdf(tmp_path)
    elif mime == "application/vnd.openxmlformats-officedocument.wordprocessingml.document":
        return _parse_docx(tmp_path)
    else:
        return raw_bytes.decode("utf-8", errors="replace")[:50_000]


def _parse_pdf(path: str) -> str:
    import fitz  # PyMuPDF
    text_parts = []
    with fitz.open(path) as doc:
        for page in doc:
            text_parts.append(page.get_text())
    return "\n".join(text_parts)[:50_000]


def _parse_docx(path: str) -> str:
    from docx import Document
    doc = Document(path)
    return "\n".join(p.text for p in doc.paragraphs)[:50_000]
