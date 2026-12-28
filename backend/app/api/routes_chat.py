"""Chat & conversation history routes wired to the autonomous agent engine."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import desc, func, select
from sqlalchemy.orm import Session

from app.agent.runner import create_task_record, run_task_pipeline
from app.api.deps import get_current_user, require_role
from app.core.errors import NotFoundError
from app.core.security import Role
from app.db.models import Conversation, Message, User
from app.db.session import get_db
from app.schemas.api import ChatSendRequest, ConversationOut, MessageOut

router = APIRouter(prefix="/api/chat", tags=["chat"])


@router.get("/conversations", response_model=list[ConversationOut])
def list_conversations(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[ConversationOut]:
    convs = list(
        db.scalars(
            select(Conversation)
            .where(Conversation.user_id == user.id)
            .order_by(desc(Conversation.updated_at))
            .limit(50)
        ).all()
    )
    out: list[ConversationOut] = []
    for c in convs:
        cnt = int(db.scalar(select(func.count(Message.id)).where(Message.conversation_id == c.id)) or 0)
        out.append(
            ConversationOut(
                id=c.id,
                title=c.title,
                project_scope=c.project_scope,
                created_at=c.created_at,
                updated_at=c.updated_at,
                message_count=cnt,
            )
        )
    return out


@router.get("/conversations/{conversation_id}/messages", response_model=list[MessageOut])
def get_messages(
    conversation_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[MessageOut]:
    conv = db.get(Conversation, conversation_id)
    if conv is None or conv.user_id != user.id:
        raise NotFoundError("Conversation not found.")
    msgs = list(
        db.scalars(
            select(Message)
            .where(Message.conversation_id == conversation_id)
            .order_by(Message.id.asc())
        ).all()
    )
    return [
        MessageOut(
            id=m.id,
            conversation_id=m.conversation_id,
            role=m.role,
            content=m.content,
            input_mode=m.input_mode,
            task_id=m.task_id,
            metadata_json=m.metadata_json,
            created_at=m.created_at,
        )
        for m in msgs
    ]


@router.post("/send")
async def send_chat(
    body: ChatSendRequest,
    user: User = Depends(require_role(Role.OPERATOR)),
    db: Session = Depends(get_db),
) -> dict:
    if body.conversation_id is not None:
        conv = db.get(Conversation, body.conversation_id)
        if conv is None or conv.user_id != user.id:
            raise NotFoundError("Conversation not found.")
    else:
        title = body.message.strip()[:60] or "New Conversation"
        conv = Conversation(user_id=user.id, title=title, project_scope=body.project_scope)
        db.add(conv)
        db.commit()
        db.refresh(conv)

    user_msg = Message(
        conversation_id=conv.id,
        role="user",
        content=body.message.strip(),
        input_mode=body.input_mode,
    )
    db.add(user_msg)
    db.commit()
    db.refresh(user_msg)

    task = create_task_record(
        db,
        user_id=user.id,
        user_request=body.message.strip(),
        conversation_id=conv.id,
        project_scope=body.project_scope,
    )
    user_msg.task_id = task.id
    db.commit()

    task_result = await run_task_pipeline(task.id, actor=user.username, actor_role=user.role, user_id=user.id)

    assistant_msg = db.scalar(
        select(Message)
        .where(Message.conversation_id == conv.id, Message.task_id == task.id, Message.role == "assistant")
        .order_by(desc(Message.id))
        .limit(1)
    )
    return {
        "conversation_id": conv.id,
        "user_message": {
            "id": user_msg.id,
            "role": "user",
            "content": user_msg.content,
            "input_mode": user_msg.input_mode,
            "task_id": task.id,
            "created_at": user_msg.created_at.isoformat(),
        },
        "assistant_message": (
            {
                "id": assistant_msg.id,
                "role": assistant_msg.role,
                "content": assistant_msg.content,
                "task_id": assistant_msg.task_id,
                "metadata_json": assistant_msg.metadata_json,
                "created_at": assistant_msg.created_at.isoformat(),
            }
            if assistant_msg
            else None
        ),
        "task": task_result,
    }


@router.delete("/conversations/{conversation_id}")
def delete_conversation(
    conversation_id: int,
    user: User = Depends(require_role(Role.OPERATOR)),
    db: Session = Depends(get_db),
) -> dict:
    conv = db.get(Conversation, conversation_id)
    if conv is None or conv.user_id != user.id:
        raise NotFoundError("Conversation not found.")
    db.delete(conv)
    db.commit()
    return {"deleted": True}
