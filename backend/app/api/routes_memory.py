"""5-tier memory manager and RAG document ingestion/retrieval routes."""

from __future__ import annotations

from fastapi import APIRouter, Depends, File, Form, Query, UploadFile
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, require_role
from app.core.errors import NotFoundError, ValidationError
from app.core.security import Role
from app.db.models import AuditLog, Document, User
from app.db.session import get_db
from app.memory.rag import delete_document, extract_text_from_bytes, ingest_document
from app.memory.service import (
    create_memory_item,
    delete_memory_item,
    get_memory_stats,
    list_memories,
    search_all_memory,
)
from app.schemas.api import MemoryCreateRequest, MemorySearchRequest

router = APIRouter(prefix="/api/memory", tags=["memory"])


@router.get("/stats")
def memory_stats(_user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> dict:
    return get_memory_stats(db)


@router.get("/items")
def get_items(
    tier: str | None = Query(default=None),
    project_scope: str | None = Query(default=None),
    q: str | None = Query(default=None),
    limit: int = Query(default=100, ge=1, le=300),
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[dict]:
    items = list_memories(db, tier=tier, project_scope=project_scope, query=q, limit=limit)
    return [
        {
            "id": m.id,
            "tier": m.tier,
            "key": m.key,
            "content": m.content,
            "project_scope": m.project_scope,
            "tags_json": m.tags_json,
            "source": m.source,
            "created_by": m.created_by,
            "created_at": m.created_at.isoformat(),
            "updated_at": m.updated_at.isoformat(),
        }
        for m in items
    ]


@router.post("/items")
def add_item(
    body: MemoryCreateRequest,
    user: User = Depends(require_role(Role.OPERATOR)),
    db: Session = Depends(get_db),
) -> dict:
    item, blocked_reasons = create_memory_item(
        db,
        tier=body.tier,
        key=body.key,
        content=body.content,
        project_scope=body.project_scope,
        tags=body.tags,
        source=body.source,
        created_by=user.username,
        block_sensitive=True,
    )
    if item is None:
        raise ValidationError(
            f"Memory blocked by sensitive-data guard ({', '.join(blocked_reasons)}). "
            "JARVIS does not store passwords, tokens, API keys, or private credentials in memory."
        )
    return {
        "id": item.id,
        "tier": item.tier,
        "key": item.key,
        "content": item.content,
        "project_scope": item.project_scope,
        "tags_json": item.tags_json,
        "source": item.source,
        "created_by": item.created_by,
        "created_at": item.created_at.isoformat(),
        "updated_at": item.updated_at.isoformat(),
    }


@router.delete("/items/{memory_id}")
def remove_item(
    memory_id: int,
    user: User = Depends(require_role(Role.OPERATOR)),
    db: Session = Depends(get_db),
) -> dict:
    ok = delete_memory_item(db, memory_id)
    if not ok:
        raise NotFoundError("Memory item not found.")
    db.add(
        AuditLog(
            actor=user.username,
            actor_role=user.role,
            action="memory.deleted",
            resource_type="memory_item",
            resource_id=str(memory_id),
            status="ok",
        )
    )
    db.commit()
    return {"deleted": True, "id": memory_id}


@router.post("/search")
def search_memory(
    body: MemorySearchRequest,
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    return search_all_memory(
        db,
        query=body.query,
        project_scope=body.project_scope,
        top_k=body.top_k,
        include_documents=body.include_documents,
    )


@router.get("/documents")
def list_documents(_user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> list[dict]:
    docs = list(db.scalars(select(Document).order_by(desc(Document.created_at))).all())
    return [
        {
            "id": d.id,
            "filename": d.filename,
            "mime_type": d.mime_type,
            "size_bytes": d.size_bytes,
            "project_scope": d.project_scope,
            "chunk_count": d.chunk_count,
            "injection_flags": d.injection_flags_json,
            "ingested_by": d.ingested_by,
            "created_at": d.created_at.isoformat(),
        }
        for d in docs
    ]


@router.post("/documents/upload")
async def upload_document(
    file: UploadFile = File(...),
    project_scope: str = Form(default="default"),
    user: User = Depends(require_role(Role.OPERATOR)),
    db: Session = Depends(get_db),
) -> dict:
    content = await file.read()
    if len(content) > 10 * 1024 * 1024:
        raise ValidationError("Maximum document size is 10 MB.")
    filename = file.filename or "uploaded.txt"
    text = extract_text_from_bytes(filename, content, file.content_type or "")
    doc = ingest_document(
        db,
        filename=filename,
        raw_text=text,
        mime_type=file.content_type or "text/plain",
        size_bytes=len(content),
        project_scope=project_scope,
        ingested_by=user.username,
    )
    return {
        "id": doc.id,
        "filename": doc.filename,
        "chunk_count": doc.chunk_count,
        "project_scope": doc.project_scope,
        "injection_flags": doc.injection_flags_json,
        "created_at": doc.created_at.isoformat(),
    }


@router.delete("/documents/{document_id}")
def remove_document(
    document_id: int,
    user: User = Depends(require_role(Role.OPERATOR)),
    db: Session = Depends(get_db),
) -> dict:
    ok = delete_document(db, document_id)
    if not ok:
        raise NotFoundError("Document not found.")
    db.add(
        AuditLog(
            actor=user.username,
            actor_role=user.role,
            action="document.deleted",
            resource_type="document",
            resource_id=str(document_id),
            status="ok",
        )
    )
    db.commit()
    return {"deleted": True, "id": document_id}
