"""Uploaded chapter materials and their indexed text chunks (UC10)."""
from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.domain.base import Base, utcnow
from app.domain.enums import EmbedStatus

if TYPE_CHECKING:
    from app.domain.course import Chapter


class Material(Base):
    __tablename__ = "materials"

    id: Mapped[int] = mapped_column(primary_key=True)
    chapter_id: Mapped[int] = mapped_column(ForeignKey("chapters.id"))
    file_name: Mapped[str] = mapped_column(String(255))
    file_type: Mapped[str] = mapped_column(String(12))  # pdf | doc | ppt
    file_path: Mapped[str] = mapped_column(String(500))  # storage key
    size_bytes: Mapped[int] = mapped_column(Integer, default=0)
    embed_status: Mapped[str] = mapped_column(String(16), default=EmbedStatus.PENDING)
    uploaded_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)

    chapter: Mapped["Chapter"] = relationship(back_populates="materials")
    chunks: Mapped[list["DocumentChunk"]] = relationship(
        back_populates="material", cascade="all, delete-orphan"
    )

    @property
    def is_indexed(self) -> bool:
        return self.embed_status == EmbedStatus.EMBEDDED

    def start_indexing(self) -> None:
        self.embed_status = EmbedStatus.PROCESSING

    def index(self, contents: list[str]) -> None:
        """Replace this material's chunks (idempotent on retry) and mark it indexed."""
        self.chunks.clear()
        for i, content in enumerate(contents):
            self.chunks.append(
                DocumentChunk(
                    chapter_id=self.chapter_id,
                    chunk_index=i,
                    content=content,
                    source_label=f"{self.file_name} · part {i + 1}",
                    status=EmbedStatus.EMBEDDED,
                )
            )
        self.embed_status = EmbedStatus.EMBEDDED

    def fail_indexing(self) -> None:
        self.embed_status = EmbedStatus.FAILED


class DocumentChunk(Base):
    """A ~120-word passage of a material, the retrieval unit for RAG (UC19)."""

    __tablename__ = "document_chunks"

    id: Mapped[int] = mapped_column(primary_key=True)
    chapter_id: Mapped[int] = mapped_column(ForeignKey("chapters.id"))
    material_id: Mapped[int | None] = mapped_column(ForeignKey("materials.id"), nullable=True)
    chunk_index: Mapped[int] = mapped_column(Integer, default=0)
    content: Mapped[str] = mapped_column(Text)
    source_label: Mapped[str] = mapped_column(String(160), default="")
    status: Mapped[str] = mapped_column(String(16), default=EmbedStatus.EMBEDDED)

    chapter: Mapped["Chapter"] = relationship(back_populates="chunks")
    material: Mapped["Material | None"] = relationship(back_populates="chunks")
