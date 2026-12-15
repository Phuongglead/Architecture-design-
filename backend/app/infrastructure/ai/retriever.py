"""Retrieval subsystem for grounded Q&A (UC19 step 4).

``KeywordRetriever`` scores a chapter's chunks against the question with a small
TF-IDF overlap metric — no vector database needed. A vector-store retriever
would implement the same ``IRetriever`` interface.
"""
from __future__ import annotations

import math
import re
from abc import ABC, abstractmethod
from collections import Counter

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.domain import DocumentChunk, EmbedStatus

_WORD = re.compile(r"[a-z0-9]+")
_STOP = {
    "the", "a", "an", "is", "are", "was", "were", "be", "been", "to", "of",
    "and", "or", "in", "on", "for", "with", "as", "by", "at", "it", "this",
    "that", "these", "those", "what", "why", "how", "when", "which", "who",
    "do", "does", "did", "can", "could", "i", "you", "we", "they", "about",
}


class IRetriever(ABC):
    @abstractmethod
    def retrieve(self, db: Session, chapter_id: int, question: str, *, k: int = 4) -> list[tuple[str, str]]:
        """Up to ``k`` ``(source_label, content)`` passages most relevant to ``question``."""


def _tokens(text: str) -> list[str]:
    return [t for t in _WORD.findall(text.lower()) if t not in _STOP and len(t) > 1]


class KeywordRetriever(IRetriever):
    def retrieve(self, db: Session, chapter_id: int, question: str, *, k: int = 4) -> list[tuple[str, str]]:
        rows = list(
            db.scalars(
                select(DocumentChunk).where(
                    DocumentChunk.chapter_id == chapter_id,
                    DocumentChunk.status == EmbedStatus.EMBEDDED,
                )
            )
        )
        if not rows:
            return []

        q_set = set(_tokens(question))
        if not q_set:
            return [(c.source_label or "Material", c.content) for c in rows[:k]]

        doc_tokens = [_tokens(c.content) for c in rows]
        df: Counter[str] = Counter()
        for toks in doc_tokens:
            df.update(set(toks))
        n_docs = len(rows)

        scored: list[tuple[float, DocumentChunk]] = []
        for chunk, toks in zip(rows, doc_tokens):
            if not toks:
                continue
            tf = Counter(toks)
            score = sum(
                (tf[term] / len(toks)) * (math.log((n_docs + 1) / (df[term] + 1)) + 1.0)
                for term in q_set
                if term in tf
            )
            if score > 0:
                scored.append((score, chunk))

        scored.sort(key=lambda x: x[0], reverse=True)
        top = [c for _, c in scored[:k]] or rows[:k]
        return [(c.source_label or "Material", c.content) for c in top]
