"""Document extraction and RAG knowledge retrieval tools."""

from __future__ import annotations

from typing import Any

from app.core.errors import PermissionDeniedError
from app.core.security import Role, is_sensitive_filename, resolve_permitted_path
from app.db.session import get_session_factory
from app.memory.rag import extract_text_from_bytes, retrieve_documents
from app.tools.base import BaseTool, RiskLevel, ToolResult, ToolSpec


class ExtractDocumentTool(BaseTool):
    spec = ToolSpec(
        name="extract_document",
        description="Extract text from a permitted PDF, TXT, MD, CSV, or JSON document inside the sandbox.",
        category="documents",
        risk_level=RiskLevel.LOW,
        requires_approval=False,
        min_role=Role.OPERATOR,
        parameters_schema={
            "type": "object",
            "properties": {
                "path": {"type": "string", "description": "Document path inside permitted directories"},
            },
            "required": ["path"],
        },
    )

    async def execute(self, arguments: dict[str, Any], context: dict[str, Any]) -> ToolResult:
        raw_path = str(arguments.get("path", "")).strip()
        try:
            target = resolve_permitted_path(raw_path)
        except PermissionDeniedError as exc:
            return ToolResult(success=False, outcome_kind="failed", error=exc.message, validation_passed=False)
        if is_sensitive_filename(target):
            return ToolResult(success=False, outcome_kind="failed", error="Sensitive file blocked.", validation_passed=False)
        if not target.exists() or not target.is_file():
            return ToolResult(success=False, outcome_kind="failed", error=f"File not found: {target}", validation_passed=False)
        try:
            extracted = extract_text_from_bytes(target.name, target.read_bytes())
        except Exception as exc:
            return ToolResult(success=False, outcome_kind="failed", error=str(exc), validation_passed=False)
        return ToolResult(
            success=True,
            outcome_kind="executed",
            output={"path": str(target), "chars": len(extracted), "text": extracted[:8000]},
            summary=f"Extracted {len(extracted)} characters from {target.name}.",
            validation_passed=bool(extracted.strip()),
        )


class SearchKnowledgeTool(BaseTool):
    spec = ToolSpec(
        name="search_knowledge",
        description="Query JARVIS FAISS RAG vector store for relevant ingested document chunks.",
        category="memory",
        risk_level=RiskLevel.LOW,
        requires_approval=False,
        min_role=Role.VIEWER,
        parameters_schema={
            "type": "object",
            "properties": {
                "query": {"type": "string"},
                "top_k": {"type": "integer"},
            },
            "required": ["query"],
        },
    )

    async def execute(self, arguments: dict[str, Any], context: dict[str, Any]) -> ToolResult:
        query = str(arguments.get("query", "")).strip()
        top_k = min(max(int(arguments.get("top_k", 4)), 1), 10)
        scope = str(context.get("project_scope", "default"))
        db = get_session_factory()()
        try:
            hits = retrieve_documents(db, query, top_k=top_k, project_scope=scope)
        finally:
            db.close()
        return ToolResult(
            success=True,
            outcome_kind="executed",
            output={"query": query, "count": len(hits), "results": hits},
            summary=f"Retrieved {len(hits)} document chunk(s) for '{query}'.",
            validation_passed=True,
        )
