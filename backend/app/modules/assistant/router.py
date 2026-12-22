import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, status

from app.core.deps import OrgContext, require_permission
from app.core.permissions import Permission, Role
from app.modules.assistant import service
from app.modules.assistant.schemas import (
    AgentOut,
    AskRequest,
    ConversationCreate,
    ConversationDetail,
    ConversationOut,
    ExchangeResponse,
    MessageOut,
    MessageWithSources,
    UsageOut,
)
from app.modules.copilot.agents import list_agents

router = APIRouter()

_VIEW_ALL_ROLES = {Role.OWNER, Role.ADMIN}


def _can_view_all(ctx: OrgContext) -> bool:
    return ctx.role in _VIEW_ALL_ROLES


@router.get("/agents", response_model=list[AgentOut])
def get_agents(
    ctx: Annotated[OrgContext, Depends(require_permission(Permission.DOCUMENT_READ))],
) -> list[AgentOut]:
    return [
        AgentOut(
            key=agent.key,
            name=agent.name,
            description=agent.description,
            tools=list(agent.tools),
            permissions=[permission.value for permission in agent.permissions],
            max_tokens=agent.max_tokens,
        )
        for agent in list_agents()
    ]


@router.get("/usage", response_model=UsageOut)
def get_usage(
    ctx: Annotated[OrgContext, Depends(require_permission(Permission.BILLING_READ))],
) -> UsageOut:
    summary = service.usage_summary(ctx.db, ctx.organization.id)
    return UsageOut(**summary)  # type: ignore[arg-type]


@router.post(
    "/conversations",
    response_model=ConversationOut,
    status_code=status.HTTP_201_CREATED,
)
def create_conversation(
    payload: ConversationCreate,
    ctx: Annotated[OrgContext, Depends(require_permission(Permission.DOCUMENT_READ))],
) -> ConversationOut:
    conversation = service.create_conversation(
        ctx.db,
        organization_id=ctx.organization.id,
        user_id=ctx.user.id,
        title=payload.title,
    )
    return ConversationOut.model_validate(conversation)


@router.get("/conversations", response_model=list[ConversationOut])
def list_conversations(
    ctx: Annotated[OrgContext, Depends(require_permission(Permission.DOCUMENT_READ))],
) -> list[ConversationOut]:
    conversations = service.list_conversations(
        ctx.db,
        organization_id=ctx.organization.id,
        user_id=ctx.user.id,
        can_view_all=_can_view_all(ctx),
    )
    return [ConversationOut.model_validate(item) for item in conversations]


@router.get(
    "/conversations/{conversation_id}", response_model=ConversationDetail
)
def get_conversation(
    conversation_id: uuid.UUID,
    ctx: Annotated[OrgContext, Depends(require_permission(Permission.DOCUMENT_READ))],
) -> ConversationDetail:
    conversation = service.get_conversation_with_messages(
        ctx.db,
        organization_id=ctx.organization.id,
        conversation_id=conversation_id,
        user_id=ctx.user.id,
        can_view_all=_can_view_all(ctx),
    )
    return ConversationDetail(
        conversation=ConversationOut.model_validate(conversation),
        messages=[MessageWithSources.model_validate(item) for item in conversation.messages],
    )


@router.delete(
    "/conversations/{conversation_id}", status_code=status.HTTP_204_NO_CONTENT
)
def delete_conversation(
    conversation_id: uuid.UUID,
    ctx: Annotated[OrgContext, Depends(require_permission(Permission.DOCUMENT_READ))],
) -> None:
    conversation = service.get_conversation(
        ctx.db,
        organization_id=ctx.organization.id,
        conversation_id=conversation_id,
        user_id=ctx.user.id,
        can_view_all=_can_view_all(ctx),
    )
    service.delete_conversation(ctx.db, conversation)


@router.post(
    "/conversations/{conversation_id}/messages",
    response_model=ExchangeResponse,
    status_code=status.HTTP_201_CREATED,
)
def send_message(
    conversation_id: uuid.UUID,
    payload: AskRequest,
    ctx: Annotated[OrgContext, Depends(require_permission(Permission.DOCUMENT_READ))],
) -> ExchangeResponse:
    conversation = service.get_conversation(
        ctx.db,
        organization_id=ctx.organization.id,
        conversation_id=conversation_id,
        user_id=ctx.user.id,
        can_view_all=_can_view_all(ctx),
    )
    user_message, assistant_message = service.answer_question(
        ctx.db,
        conversation=conversation,
        user_id=ctx.user.id,
        question=payload.question,
    )
    return ExchangeResponse(
        user_message=MessageOut.model_validate(user_message),
        assistant_message=MessageWithSources.model_validate(assistant_message),
    )
