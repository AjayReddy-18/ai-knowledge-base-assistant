from __future__ import annotations

import io
import logging
import time

from pypdf import PdfReader

from app.services.interfaces.document_processing_service import (
    DocumentProcessingServiceInterface,
)

logger = logging.getLogger(__name__)


class PDFDocumentProcessingService(DocumentProcessingServiceInterface):
    async def parse(self, file_content: bytes) -> dict:
        start = time.monotonic()
        try:
            reader = PdfReader(io.BytesIO(file_content))
            if reader.is_encrypted:
                raise ValueError("PDF is encrypted and cannot be read without a password")

            page_texts: list[str] = []
            for page in reader.pages:
                text = page.extract_text() or ""
                page_texts.append(text)

            combined = "\n".join(page_texts)
            page_count = len(reader.pages)

            elapsed = time.monotonic() - start
            logger.info(
                "parse ok pages=%d chars=%d latency=%.3fs",
                page_count,
                len(combined),
                elapsed,
            )
            return {"text": combined, "page_count": page_count}

        except Exception as exc:
            elapsed = time.monotonic() - start
            logger.error(
                "parse error error=%s latency=%.3fs",
                type(exc).__name__,
                elapsed,
            )
            raise
