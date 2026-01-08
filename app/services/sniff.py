from __future__ import annotations

import os
import zipfile
from io import BytesIO
from typing import Literal, Optional


SupportedType = Literal["pdf", "docx"]


def sniff_supported_type(filename: str, content: bytes) -> Optional[SupportedType]:
    """
    Best-effort validation:
    - PDF: starts with %PDF-
    - DOCX: zip that contains word/document.xml
    """
    ext = os.path.splitext(filename or "")[1].lower()

    if ext == ".pdf" and content.startswith(b"%PDF-"):
        return "pdf"

    if ext == ".docx":
        try:
            with zipfile.ZipFile(BytesIO(content)) as zf:
                # Word docx should contain this entry.
                zf.getinfo("word/document.xml")
            return "docx"
        except Exception:
            return None

    return None


