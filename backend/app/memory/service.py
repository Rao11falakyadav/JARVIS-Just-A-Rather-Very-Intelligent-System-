"""Unified 5-tier memory service (short-term, preference, project, document RAG, execution history)."""

from __future__ import annotations

from typing import Any

from sqlalchemy import desc, func, or_, select
from sqlalchemy.orm import Session

from app.core.errors import ValidationError
from app.db.models import Document, MemoryItem, Message, Task
from app.memory.embeddings import get_embedding_provider
from app.memory.rag import retrieve_documents
from app.memory.redactor import check_sensitive_content
from app.memory.vector_store import get_vector_store


def create_memory_item(
    db: Session,
    *,
    tier: str,
    key: str,
    content: str,
    project_scope: str = "default",
    tags: list[str] | None = None,
    source: str = "user",
    created_by: str = "system",
    block_sensitive: bool = True,
) -> tuple[MemoryItem | None, list[str]]:
    """Create a memory entry, automatically blocking secrets/credentials/PII."""
    is_sensitive, reasons = check_sensitive_content(f"{key}: {content}")
    if block_sensitive and is_sensitive:
        return None, reasons

    item = MemoryItem(
        tier=tier,
        key=key[:180],
        content=content[:10000],
        project_scope=project_scope[:120],
        tags_json=tags or [],
        source=source[:120],
        created_by=created_by[:80],
    )
    db.add(item)
    db.commit()
    db.refresh(item)
    return item, []


def list_memories(
    db: Session,
    *,
    tier: str | None = None,
    project_scope: str | None = None,
    query: str | None = None,
    limit: int = 100,
) -> list[MemoryItem]:
    stmt = select(MemoryItem).order_by(desc(MemoryItem.updated_at)).limit(limit)
    if tier:
        stmt = stmt.where(MemoryItem.tier == tier)
    if project_scope and project_scope != "all":
        stmt = stmt.where(MemoryItem.project_scope == project_scope)
    if query:
        like = f"%{query}%"
        stmt = stmt.where(or_(MemoryItem.key.ilike(like), MemoryItem.content.ilike(like)))
    return list(db.scalars(stmt).all())


def delete_memory_item(db: Session, memory_id: int) -> bool:
    item = db.get(MemoryItem, memory_id)
    if item is None:
        return False
    db.delete(item)
    db.commit()
    return True


def record_execution_memory(db: Session, task: Task) -> MemoryItem | None:
    """Persist a safe execution summary (never raw secrets) into execution history memory."""
    summary_text = (
        f"Request: {task.user_request[:300]}\n"
        f"Intent: {task.intent} | Status: {task.status} | Summary: {task.summary[:500]}"
    )
    item, _ = create_memory_item(
        db,
        tier="execution",
        key=f"task:{task.id[:8]}:{task.intent}",
        content=summary_text,
        project_scope=task.project_scope,
        tags=[task.status.lower(), task.planner_mode],
        source="agent_engine",
        created_by="jarvis",
        block_sensitive=True,
    )
    return item


def build_agent_context(
    db: Session,
    *,
    query: str,
    conversation_id: int | None = None,
    project_scope: str = "default",
    top_k_docs: int = 4,
) -> dict[str, Any]:
    """Assemble short-term conversation, preferences, project memory, RAG docs, and recent executions."""
    short_term: list[dict[str, str]] = []
    if conversation_id is not None:
        msgs = list(
            db.scalars(
                select(Message)
                .where(Message.conversation_id == conversation_id)
                .order_by(desc(Message.id))
                .limit(8)
            ).all()
        )
        for m in reversed(msgs):
            short_term.append({"role": m.role, "content": m.content[:800]})

    preferences = list(
        db.scalars(
            select(MemoryItem)
            .where(MemoryItem.tier == "preference")
            .order_by(desc(MemoryItem.updated_at))
            .limit(10)
        ).all()
    )
    project_memories = list(
        db.scalars(
            select(MemoryItem)
            .where(
                MemoryItem.tier == "project",
                MemoryItem.project_scope.in_([project_scope, "default"]),
            )
            .order_by(desc(MemoryItem.updated_at))
            .limit(10)
        ).all()
    )

    docs = retrieve_documents(db, query, top_k=top_k_docs, project_scope=project_scope)

    tokens = [t.lower() for t in query.split() if len(t) >= 4][:5]
    exec_stmt = select(MemoryItem).where(MemoryItem.tier == "execution").order_by(desc(MemoryItem.updated_at)).limit(15)
    exec_candidates = list(db.scalars(exec_stmt).all())
    if tokens:
        matched_exec = [
            e for e in exec_candidates if any(tok in e.content.lower() for tok in tokens)
        ][:3]
    else:
        matched_exec = exec_candidates[:3]

    injection_warnings = sorted(
        {flag for d in docs for flag in d.get("injection_flags", [])}
    )
    return {
        "short_term_messages": short_term,
        "preferences": [{"id": p.id, "key": p.key, "content": p.content} for p in preferences],
        "project_memories": [{"id": m.id, "key": m.key, "content": m.content} for m in project_memories],
        "retrieved_documents": docs,
        "recent_executions": [{"id": e.id, "key": e.key, "content": e.content} for e in matched_exec],
        "injection_warnings": injection_warnings,
    }


def search_all_memory(
    db: Session,
    *,
    query: str,
    project_scope: str | None = None,
    top_k: int = 5,
    include_documents: bool = True,
) -> dict[str, Any]:
    if not query.strip():
        raise ValidationError("Search query cannot be empty.")
    memories = list_memories(db, project_scope=project_scope, query=query, limit=top_k * 2)
    docs = (
        retrieve_documents(db, query, top_k=top_k, project_scope=project_scope)
        if include_documents
        else []
    )
    return {
        "memories": [
            {
                "id": m.id,
                "tier": m.tier,
                "key": m.key,
                "content": m.content,
                "project_scope": m.project_scope,
                "tags": m.tags_json,
                "source": m.source,
                "created_at": m.created_at.isoformat(),
            }
            for m in memories[:top_k]
        ],
        "documents": docs,
    }


def get_memory_stats(db: Session) -> dict[str, Any]:
    counts: dict[str, int] = {}
    for tier in ("short_term", "preference", "project", "document", "execution"):
        counts[tier] = int(db.scalar(select(func.count(MemoryItem.id)).where(MemoryItem.tier == tier)) or 0)
    doc_count = int(db.scalar(select(func.count(Document.id))) or 0)
    store = get_vector_store()
    provider = get_embedding_provider()
    return {
        "tier_counts": counts,
        "total_memory_items": sum(counts.values()),
        "document_count": doc_count,
        "vector_count": store.count,
        "vector_backend": store.backend,
        "embedding_provider": provider.name,
        "embedding_dim": provider.dim,
    }
