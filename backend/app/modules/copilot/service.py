import logging
import uuid
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.ai import guards
from app.ai.llm import ChatMessage, get_llm_provider
from app.core.config import settings
from app.core.errors import AppError, NotFoundError
from app.modules.assistant.service import record_usage
from app.modules.billing import credits as credits_service
from app.modules.copilot.agents import get_agent
from app.modules.copilot.models import Mission, MissionStep
from app.modules.documents import service as documents_service

logger = logging.getLogger(__name__)


def _provider_for(task: str):
    try:
        return get_llm_provider(task)
    except TypeError as exc:
        if "positional argument" in str(exc) or "takes" in str(exc):
            return get_llm_provider()
        raise


def create_mission(
    db: Session,
    *,
    organization_id: uuid.UUID,
    user_id: uuid.UUID,
    objective: str,
    document_ids: list[uuid.UUID] | None,
) -> Mission:
    clean_objective = objective.strip()
    scope = list(document_ids or [])
    for document_id in scope:
        documents_service.get_document(db, organization_id, document_id)

    mission = Mission(
        organization_id=organization_id,
        user_id=user_id,
        objective=clean_objective,
        document_ids=[str(item) for item in scope] if scope else None,
        status="running",
    )
    db.add(mission)
    db.flush()

    try:
        _run_mission(db, mission, scope)
    except Exception as exc:  # noqa: BLE001 - mission failure is persisted
        logger.exception("Mission %s failed", mission.id)
        mission.status = "failed"
        mission.error_message = str(exc)[:1000]
        db.flush()
    return mission


def list_missions(
    db: Session, *, organization_id: uuid.UUID, limit: int = 50
) -> list[Mission]:
    return list(
        db.execute(
            select(Mission)
            .where(Mission.organization_id == organization_id)
            .order_by(Mission.created_at.desc())
            .limit(limit)
        )
        .scalars()
        .all()
    )


def get_mission(
    db: Session, *, organization_id: uuid.UUID, mission_id: uuid.UUID
) -> Mission:
    mission = db.execute(
        select(Mission)
        .options(selectinload(Mission.steps))
        .where(Mission.id == mission_id, Mission.organization_id == organization_id)
    ).scalar_one_or_none()
    if mission is None:
        raise NotFoundError("Mission not found")
    return mission


def approve_mission(
    db: Session, mission: Mission, *, approver_id: uuid.UUID
) -> Mission:
    if mission.status != "awaiting_approval":
        raise AppError("Cette mission n'attend pas de validation.")
    now = datetime.now(UTC)
    approved = False
    for step in mission.steps:
        if step.requires_approval and step.status == "awaiting_approval":
            step.status = "approved"
            step.approved_by = approver_id
            step.approved_at = now
            approved = True
    if not approved:
        raise AppError("Aucune étape ne requiert de validation.")
    mission.status = "completed"
    mission.error_message = None
    db.flush()
    return mission


def reject_mission(db: Session, mission: Mission, *, approver_id: uuid.UUID) -> Mission:
    if mission.status != "awaiting_approval":
        raise AppError("Cette mission n'attend pas de validation.")
    now = datetime.now(UTC)
    for step in mission.steps:
        if step.requires_approval and step.status == "awaiting_approval":
            step.status = "rejected"
            step.approved_by = approver_id
            step.approved_at = now
    mission.status = "rejected"
    db.flush()
    return mission


def _run_mission(
    db: Session, mission: Mission, scope: list[uuid.UUID]
) -> None:
    _, results = documents_service.search_chunks(
        db,
        organization_id=mission.organization_id,
        query=mission.objective,
        limit=settings.RAG_TOP_K,
        document_ids=scope or None,
    )
    sources_block = _sources_block(results)

    def _researcher_step(index: int) -> None:
        db.add(
            MissionStep(
                mission_id=mission.id,
                organization_id=mission.organization_id,
                step_index=index,
                agent="researcher",
                title="Collecte des sources",
                status="completed",
                input_text=mission.objective,
                output_text=sources_block or "Aucune source pertinente trouvée.",
                requires_approval=False,
            )
        )
        db.flush()

    if not results:
        _researcher_step(0)
        mission.status = "failed"
        mission.error_message = settings.ABSTAIN_MESSAGE
        db.flush()
        return

    context = [str(item["content"]) for item in results]

    plan = _llm_step(
        db,
        mission,
        index=0,
        agent_key="planner",
        title="Plan d'exécution",
        task=(
            f"Objectif : {mission.objective}\n\n"
            "Décompose cet objectif en étapes courtes et vérifiables, "
            "en t'appuyant uniquement sur les sources fournies."
        ),
        context=context,
        sources_block=sources_block,
    )
    _researcher_step(1)

    analysis = _llm_step(
        db,
        mission,
        index=2,
        agent_key="document_analyst",
        title="Analyse documentaire",
        task=(
            f"Objectif : {mission.objective}\n\nPlan :\n{plan}\n\n"
            "Produis une analyse strictement fondée sur les sources et cite-les avec [n]."
        ),
        context=context,
        sources_block=sources_block,
    )
    review = _llm_step(
        db,
        mission,
        index=3,
        agent_key="reviewer",
        title="Revue qualité",
        task=(
            "Vérifie l'analyse suivante. Signale toute affirmation non sourcée "
            f"ou tout chiffre absent des sources.\n\nAnalyse :\n{analysis}"
        ),
        context=context,
        sources_block=sources_block,
    )
    _llm_step(
        db,
        mission,
        index=4,
        agent_key="writer",
        title="Livrable final",
        task=(
            f"Objectif : {mission.objective}\n\nAnalyse :\n{analysis}\n\n"
            f"Revue :\n{review}\n\nRédige le livrable final avec ses citations."
        ),
        context=context,
        sources_block=sources_block,
        requires_approval=True,
    )
    mission.status = "awaiting_approval"
    db.flush()


def _llm_step(
    db: Session,
    mission: Mission,
    *,
    index: int,
    agent_key: str,
    title: str,
    task: str,
    context: list[str],
    sources_block: str,
    requires_approval: bool = False,
) -> str:
    agent = get_agent(agent_key)
    messages = [
        ChatMessage(role="system", content=f"{agent.system_prompt}\n\nSources :\n{sources_block}"),
        ChatMessage(role="user", content=task),
    ]
    step = MissionStep(
        mission_id=mission.id,
        organization_id=mission.organization_id,
        step_index=index,
        agent=agent.key,
        title=title,
        status="running",
        input_text=task[:4000],
        requires_approval=requires_approval,
    )
    db.add(step)
    db.flush()

    operation = f"copilot.{agent.key}"
    guards.enforce_ai_rate_limit(str(mission.organization_id), operation=operation)
    provider = _provider_for(operation)
    prompt_tokens_est = sum(len(message.content) for message in messages) // 4
    reservation = credits_service.reserve_llm_credits(
        db,
        organization_id=mission.organization_id,
        user_id=mission.user_id,
        operation=operation,
        provider=provider.name,
        model=provider.model,
        prompt_tokens_est=prompt_tokens_est,
        max_tokens=settings.LLM_MAX_TOKENS,
    )
    try:
        with guards.ai_task_slot(str(mission.organization_id)):
            result = provider.chat(messages, context=context)
    except Exception as exc:  # noqa: BLE001 - surfaced to mission failure
        credits_service.release_llm_reservation(db, reservation)
        step.status = "failed"
        step.output_text = f"Échec de l'agent {agent.name}."
        db.flush()
        raise RuntimeError(f"Agent {agent.name} indisponible") from exc

    step.output_text = result.text
    step.provider = result.provider
    step.model = result.model
    step.prompt_tokens = result.prompt_tokens
    step.completion_tokens = result.completion_tokens
    step.cost_estimate = result.cost_estimate
    step.latency_ms = result.latency_ms
    step.status = "awaiting_approval" if requires_approval else "completed"
    # La consommation est métrologée même si le budget de l'agent est dépassé.
    record_usage(
        db,
        organization_id=mission.organization_id,
        user_id=mission.user_id,
        operation=operation,
        result=result,
        reservation=reservation,
    )
    db.flush()
    if agent.max_tokens > 0 and result.total_tokens > agent.max_tokens:
        step.status = "failed"
        step.output_text = (
            f"Budget de l'agent {agent.name} dépassé : "
            f"{result.total_tokens} tokens utilisés, {agent.max_tokens} autorisés."
        )
        db.flush()
        raise RuntimeError(f"Budget de l'agent {agent.name} dépassé")
    return result.text


def _sources_block(results: list[dict[str, object]]) -> str:
    blocks: list[str] = []
    for index, item in enumerate(results, start=1):
        label = _locator_label(
            item.get("page_number"),  # type: ignore[arg-type]
            item.get("sheet_name"),  # type: ignore[arg-type]
            item.get("locator"),  # type: ignore[arg-type]
        )
        blocks.append(f"[{index}] ({label}) {item['content']}")
    return "\n\n".join(blocks)


def _locator_label(
    page_number: int | None, sheet_name: str | None, locator: str | None
) -> str:
    if page_number:
        return f"page {page_number}"
    if sheet_name:
        return f"feuille {sheet_name}"
    return locator or "extrait"
