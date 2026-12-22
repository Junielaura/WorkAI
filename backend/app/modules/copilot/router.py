import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, status

from app.core.deps import OrgContext, require_permission
from app.core.permissions import Permission
from app.modules.assistant.schemas import AgentOut
from app.modules.audit import service as audit_service
from app.modules.copilot import service
from app.modules.copilot.agents import list_agents
from app.modules.copilot.schemas import (
    MissionCreate,
    MissionDetail,
    MissionSummary,
)

router = APIRouter()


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


@router.post(
    "/missions", response_model=MissionDetail, status_code=status.HTTP_201_CREATED
)
def create_mission(
    payload: MissionCreate,
    ctx: Annotated[OrgContext, Depends(require_permission(Permission.DOCUMENT_WRITE))],
) -> MissionDetail:
    mission = service.create_mission(
        ctx.db,
        organization_id=ctx.organization.id,
        user_id=ctx.user.id,
        objective=payload.objective,
        document_ids=payload.document_ids,
    )
    audit_service.record(
        ctx.db,
        action="mission.create",
        resource_type="mission",
        resource_id=str(mission.id),
        organization_id=ctx.organization.id,
        actor_id=ctx.user.id,
    )
    return MissionDetail.model_validate(mission)


@router.get("/missions", response_model=list[MissionSummary])
def list_missions(
    ctx: Annotated[OrgContext, Depends(require_permission(Permission.DOCUMENT_READ))],
) -> list[MissionSummary]:
    missions = service.list_missions(ctx.db, organization_id=ctx.organization.id)
    return [MissionSummary.model_validate(item) for item in missions]


@router.get("/missions/{mission_id}", response_model=MissionDetail)
def get_mission(
    mission_id: uuid.UUID,
    ctx: Annotated[OrgContext, Depends(require_permission(Permission.DOCUMENT_READ))],
) -> MissionDetail:
    mission = service.get_mission(
        ctx.db, organization_id=ctx.organization.id, mission_id=mission_id
    )
    return MissionDetail.model_validate(mission)


@router.post("/missions/{mission_id}/approve", response_model=MissionDetail)
def approve_mission(
    mission_id: uuid.UUID,
    ctx: Annotated[OrgContext, Depends(require_permission(Permission.REPORT_VALIDATE))],
) -> MissionDetail:
    mission = service.get_mission(
        ctx.db, organization_id=ctx.organization.id, mission_id=mission_id
    )
    service.approve_mission(ctx.db, mission, approver_id=ctx.user.id)
    audit_service.record(
        ctx.db,
        action="mission.approve",
        resource_type="mission",
        resource_id=str(mission.id),
        organization_id=ctx.organization.id,
        actor_id=ctx.user.id,
    )
    return MissionDetail.model_validate(mission)


@router.post("/missions/{mission_id}/reject", response_model=MissionDetail)
def reject_mission(
    mission_id: uuid.UUID,
    ctx: Annotated[OrgContext, Depends(require_permission(Permission.REPORT_VALIDATE))],
) -> MissionDetail:
    mission = service.get_mission(
        ctx.db, organization_id=ctx.organization.id, mission_id=mission_id
    )
    service.reject_mission(ctx.db, mission, approver_id=ctx.user.id)
    audit_service.record(
        ctx.db,
        action="mission.reject",
        resource_type="mission",
        resource_id=str(mission.id),
        organization_id=ctx.organization.id,
        actor_id=ctx.user.id,
    )
    return MissionDetail.model_validate(mission)
