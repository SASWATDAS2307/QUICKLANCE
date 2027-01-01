import io
from typing import Optional
from fastapi import HTTPException, UploadFile
from pypdf import PdfReader

MAX_TEXT_BYTES = 50 * 1024  # 50 KB
MAX_FILE_BYTES = 10 * 1024 * 1024  # 10 MB
MIN_PDF_TEXT_CHARS = 10


async def extract_input_text(
    text: Optional[str] = None,
    file: Optional[UploadFile] = None,
) -> str:
    """Validate and extract raw text from pasted input or .txt/.pdf upload."""
    if file is not None and file.filename:
        filename = file.filename.lower()
        if not (filename.endswith(".txt") or filename.endswith(".pdf")):
            raise HTTPException(
                status_code=400,
                detail="Unsupported file type. Please upload a .txt or .pdf file.",
            )

        raw_bytes = await file.read()
        if len(raw_bytes) > MAX_FILE_BYTES:
            raise HTTPException(
                status_code=400,
                detail="File exceeds the 2 MB upload limit.",
            )

        if filename.endswith(".txt"):
            try:
                extracted = raw_bytes.decode("utf-8")
            except UnicodeDecodeError:
                extracted = raw_bytes.decode("latin-1", errors="replace")
            if not extracted.strip():
                raise HTTPException(status_code=400, detail="Uploaded .txt file is empty.")
            return extracted

        # .pdf: strictly in-memory via io.BytesIO
        try:
            reader = PdfReader(io.BytesIO(raw_bytes))
        except Exception as exc:
            raise HTTPException(
                status_code=400,
                detail=f"Could not read PDF file: {exc}",
            ) from exc

        if reader.is_encrypted:
            try:
                decrypt_result = reader.decrypt("")
                if decrypt_result == 0:
                    raise ValueError("Password required")
            except Exception as exc:
                raise HTTPException(
                    status_code=400,
                    detail="Password-protected PDFs are not supported. Please upload an unlocked PDF or paste the text.",
                ) from exc

        pages_text = []
        for page in reader.pages:
            page_str = page.extract_text() or ""
            if page_str:
                pages_text.append(page_str)

        extracted = "\n".join(pages_text).strip()
        if len(extracted) < MIN_PDF_TEXT_CHARS:
            raise HTTPException(
                status_code=400,
                detail=(
                    "Could not extract enough text from this PDF. "
                    "Image-only scanned PDFs are not supported in v1; please paste the text directly."
                ),
            )
        return extracted

    if text is not None and text.strip():
        if len(text.encode("utf-8")) > MAX_TEXT_BYTES:
            raise HTTPException(
                status_code=400,
                detail="Pasted text exceeds the 50 KB limit.",
            )
        return text

    raise HTTPException(
        status_code=400,
        detail="Please provide client request text or upload a .txt/.pdf file.",
    )
