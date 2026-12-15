"""Document-parsing subsystem (UC10 «include» Extract and index).

Factory Method: ``DocumentParserFactory.for_file_type`` returns the parser for
a material's type; each ``IDocumentParser`` turns raw bytes into plain text.
``TextChunker`` then splits the text into retrieval-sized passages.
"""
from __future__ import annotations

import io
import os
import re
from abc import ABC, abstractmethod

from app.core.errors import BusinessRuleViolation

# BR07: accepted extensions → coarse type stored on the material
_EXT_TYPE = {".pdf": "pdf", ".doc": "doc", ".docx": "doc", ".ppt": "ppt", ".pptx": "ppt"}


class IDocumentParser(ABC):
    @abstractmethod
    def extract_text(self, data: bytes) -> str: ...


class PdfParser(IDocumentParser):
    def extract_text(self, data: bytes) -> str:
        from pypdf import PdfReader

        reader = PdfReader(io.BytesIO(data))
        return "\n".join((page.extract_text() or "") for page in reader.pages)


class WordParser(IDocumentParser):
    def extract_text(self, data: bytes) -> str:
        from docx import Document

        doc = Document(io.BytesIO(data))
        return "\n".join(p.text for p in doc.paragraphs if p.text.strip())


class PowerPointParser(IDocumentParser):
    def extract_text(self, data: bytes) -> str:
        from pptx import Presentation

        prs = Presentation(io.BytesIO(data))
        out: list[str] = []
        for i, slide in enumerate(prs.slides, start=1):
            parts = [s.text for s in slide.shapes if s.has_text_frame and s.text.strip()]
            if parts:
                out.append(f"Slide {i}: " + " ".join(parts))
        return "\n".join(out)


class DocumentParserFactory:
    _parsers: dict[str, type[IDocumentParser]] = {
        "pdf": PdfParser,
        "doc": WordParser,
        "ppt": PowerPointParser,
    }

    @staticmethod
    def file_type_for(filename: str) -> str:
        """Map a file name to a material type, or reject it (BR07)."""
        _, ext = os.path.splitext(filename.lower())
        ftype = _EXT_TYPE.get(ext)
        if not ftype:
            raise BusinessRuleViolation(
                "Unsupported file type. Please upload PDF, DOC, DOCX, PPT, or PPTX files.",
                code="bad_type",
            )
        return ftype

    @classmethod
    def for_file_type(cls, file_type: str) -> IDocumentParser:
        try:
            return cls._parsers[file_type]()
        except KeyError:
            raise BusinessRuleViolation(f"No parser for file type {file_type!r}.", code="bad_type") from None


class TextChunker:
    """Split text into ~``target_words`` passages on paragraph boundaries."""

    def __init__(self, target_words: int = 120) -> None:
        self.target_words = target_words

    def split(self, text: str) -> list[str]:
        text = re.sub(r"[ \t]+", " ", text).strip()
        if not text:
            return []
        chunks: list[str] = []
        buf: list[str] = []
        for para in (p.strip() for p in re.split(r"\n+", text)):
            if not para:
                continue
            words = para.split()
            if len(buf) + len(words) > self.target_words and buf:
                chunks.append(" ".join(buf))
                buf = []
            buf.extend(words)
        if buf:
            chunks.append(" ".join(buf))
        return chunks
