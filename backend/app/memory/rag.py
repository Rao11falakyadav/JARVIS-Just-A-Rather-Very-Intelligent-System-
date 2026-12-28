"""Document chunking, RAG ingestion, vector retrieval, and prompt-injection quarantine."""

from __future__ import annotations

import hashlib
import io
from typing import Any

from pypdf import PdfReader
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import ValidationError
from app.core.security import detect_prompt_injection, quarantine_untrusted_text
from app.db.models import Document, DocumentChunk
from app.memory.embeddings import get_embedding_provider
from app.memory.vector_store import get_vector_store


def chunk_text(text: str, chunk_size: int = 600, overlap: int = 100) -> list[str]:
    """Split text on paragraph/word boundaries with controlled overlap."""
    cleaned = "\n".join(line.rstrip() for line in text.replace("\r\n", "\n").splitlines()).strip()
    if not cleaned:
        return []
    if len(cleaned) <= chunk_size:
        return [cleaned]
    chunks: list[str] = []
    start = 0
    step = max(1, chunk_size - overlap)
    while start < len(cleaned):
        end = min(len(cleaned), start + chunk_size)
        if end < len(cleaned):
            # Prefer breaking on whitespace or newline
            boundary = max(cleaned.rfind("\n\n", start, end), cleaned.rfind("\n", start, end), cleaned.rfind(" ", start, end))
            if boundary > start + chunk_size // 3:
                end = boundary
        piece = cleaned[start:end].strip()
        if piece:
            chunks.append(piece)
        if end >= len(cleaned):
            break
        start = max(start + step, end - overlap)
    return chunks


def extract_text_from_bytes(filename: str, content: bytes, mime_type: str = "") -> str:
    lower = filename.lower()
    if lower.endswith(".pdf") or mime_type == "application/pdf":
        reader = PdfReader(io.BytesIO(content))
        pages = [page.extract_text() or "" for page in reader.pages]
        return "\n\n".join(p for p in pages if p.strip())
    if lower.endswith((".txt", ".md", ".csv", ".json", ".log", ".py", ".ts", ".js", ".yaml", ".yml", ".toml", ".ini", ".sql")):
        return content.decode("utf-8", errors="replace")
    # Fallback best-effort UTF-8 decode only if mostly printable
    decoded = content.decode("utf-8", errors="replace")
    printable_ratio = sum(1 for c in decoded[:1000] if c.isprintable() or c in "\n\r\t") / max(1, len(decoded[:1000]))
    if printable_ratio < 0.8:
        raise ValidationError(f"Unsupported binary file format for '{filename}'. Supported: PDF, TXT, MD, CSV, JSON, code, logs.")
    return decoded


def ingest_document(
    db: Session,
    *,
    filename: str,
    raw_text: str,
    mime_type: str = "text/plain",
    size_bytes: int | None = None,
    project_scope: str = "default",
    ingested_by: str = "system",
) -> Document:
    settings = get_settings()
    if not raw_text.strip():
        raise ValidationError("Document contains no extractable text.")

    content_bytes = raw_text.encode("utf-8")
    digest = hashlib.sha256(content_bytes).hexdigest()
    pieces = chunk_text(
        raw_text,
        chunk_size=settings.jarvis_rag_chunk_size,
        overlap=settings.jarvis_rag_chunk_overlap,
    )
    if not pieces:
        raise ValidationError("No text chunks produced from document.")

    doc_flags: set[str] = set()
    chunk_flags_list: list[list[str]] = []
    for piece in pieces:
        flags = detect_prompt_injection(piece)
        chunk_flags_list.append(flags)
        doc_flags.update(flags)

    doc = Document(
        filename=filename[:255],
        mime_type=mime_type[:120],
        size_bytes=size_bytes if size_bytes is not None else len(content_bytes),
        content_hash=digest,
        project_scope=project_scope,
        chunk_count=len(pieces),
        injection_flags_json=sorted(doc_flags),
        ingested_by=ingested_by,
    )
    db.add(doc)
    db.flush()

    max_vid = db.scalar(select(func.max(DocumentChunk.vector_id))) or 0
    next_vid = int(max_vid) + 1

    vector_ids: list[int] = []
    chunk_rows: list[DocumentChunk] = []
    for idx, (piece, flags) in enumerate(zip(pieces, chunk_flags_list)):
        vid = next_vid + idx
        vector_ids.append(vid)
        row = DocumentChunk(
            document_id=doc.id,
            vector_id=vid,
            chunk_index=idx,
            content=piece,
            injection_flags_json=flags,
        )
        db.add(row)
        chunk_rows.append(row)

    db.commit()
    db.refresh(doc)

    # Index embeddings into FAISS
    provider = get_embedding_provider()
    vectors = provider.embed(pieces)
    get_vector_store().add(vector_ids, vectors)
    return doc


def delete_document(db: Session, document_id: int) -> bool:
    doc = db.get(Document, document_id)
    if doc is None:
        return False
    vids = [c.vector_id for c in doc.chunks]
    if vids:
        get_vector_store().remove(vids)
    db.delete(doc)
    db.commit()
    return True


def retrieve_documents(
    db: Session,
    query: str,
    *,
    top_k: int | None = None,
    project_scope: str | None = None,
) -> list[dict[str, Any]]:
    """Retrieve matching chunks using FAISS and wrap each in untrusted delimiters."""
    settings = get_settings()
    k = top_k or settings.jarvis_rag_top_k
    store = get_vector_store()
    if store.count == 0 or not query.strip():
        return []

    provider = get_embedding_provider()
    q_vec = provider.embed([query])[0]
    hits = store.search(q_vec, top_k=max(k * 3, 10))
    if not hits:
        return []

    vid_to_score = {vid: score for vid, score in hits}
    stmt = (
        select(DocumentChunk, Document)
        .join(Document, DocumentChunk.document_id == Document.id)
        .where(DocumentChunk.vector_id.in_(list(vid_to_score.keys())))
    )
    if project_scope and project_scope != "all":
        stmt = stmt.where(Document.project_scope.in_([project_scope, "default"]))

    rows = db.execute(stmt).all()
    results: list[dict[str, Any]] = []
    for chunk, doc in rows:
        wrapped, flags = quarantine_untrusted_text(
            chunk.content,
            source=doc.filename,
            chunk_id=f"{doc.id}:{chunk.chunk_index}",
        )
        results.append(
            {
                "document_id": doc.id,
                "filename": doc.filename,
                "project_scope": doc.project_scope,
                "chunk_index": chunk.chunk_index,
                "score": vid_to_score.get(chunk.vector_id, 0.0),
                "content": chunk.content,
                "quarantined_content": wrapped,
                "injection_flags": sorted(set(chunk.injection_flags_json or []) | set(flags)),
            }
        )
    results.sort(key=lambda item: item["score"], reverse=True)
    return results[:k]
