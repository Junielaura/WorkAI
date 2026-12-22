from dataclasses import dataclass

from app.core.permissions import Permission

_DOC_READ = (Permission.DOCUMENT_READ,)
_NO_LLM_BUDGET = 0


@dataclass(frozen=True)
class AgentSpec:
    """Registre d'un agent : périmètre, outils, permissions et budget bornés.

    Le budget (`max_tokens`, total prompt+complétion) est appliqué à chaque
    étape LLM de la mission : le dépassement fait échouer l'étape plutôt que
    de produire un résultat hors enveloppe.
    """

    key: str
    name: str
    description: str
    system_prompt: str
    tools: tuple[str, ...] = ()
    permissions: tuple[Permission, ...] = _DOC_READ
    max_tokens: int = _NO_LLM_BUDGET


AGENTS: dict[str, AgentSpec] = {
    "planner": AgentSpec(
        key="planner",
        name="Planificateur",
        description="Décompose un objectif en étapes vérifiables.",
        system_prompt=(
            "Tu es un planificateur. Décompose l'objectif en étapes courtes et vérifiables. "
            "N'invente pas de données."
        ),
        tools=("task_decomposition",),
        permissions=(),
        max_tokens=400,
    ),
    "researcher": AgentSpec(
        key="researcher",
        name="Chercheur documentaire",
        description="Retrouve les passages pertinents dans les documents autorisés.",
        system_prompt=(
            "Tu es un chercheur documentaire. Tu identifies uniquement les passages fournis "
            "et tu cites leurs sources."
        ),
        tools=("document_search",),
        max_tokens=0,
    ),
    "document_analyst": AgentSpec(
        key="document_analyst",
        name="Analyste documentaire",
        description="Synthétise les sources sans extrapolation.",
        system_prompt=(
            "Tu es un analyste documentaire. Réponds uniquement à partir des sources fournies, "
            "cite-les avec [n] et signale toute insuffisance. N'invente aucun chiffre."
        ),
        tools=("document_search",),
        max_tokens=800,
    ),
    "data_analyst": AgentSpec(
        key="data_analyst",
        name="Analyste de données",
        description="Exploite les chiffres présents dans les sources, sans estimation.",
        system_prompt=(
            "Tu es un analyste de données. Tu ne reprends que les valeurs explicitement "
            "présentes dans les sources et tu indiques leur provenance."
        ),
        tools=("document_search", "deterministic_aggregation"),
        max_tokens=800,
    ),
    "writer": AgentSpec(
        key="writer",
        name="Rédacteur",
        description="Rédige un livrable clair à partir de l'analyse validée.",
        system_prompt=(
            "Tu rédiges un livrable concis et professionnel en français, strictement fondé sur "
            "l'analyse et les sources fournies. Conserve les citations."
        ),
        tools=("document_search",),
        permissions=(Permission.DOCUMENT_READ, Permission.REPORT_READ),
        max_tokens=1200,
    ),
    "reviewer": AgentSpec(
        key="reviewer",
        name="Réviseur",
        description="Vérifie la fidélité aux sources et l'absence d'affirmation non étayée.",
        system_prompt=(
            "Tu es un réviseur. Vérifie que chaque affirmation est étayée par une source. "
            "Signale les affirmations non sourcées et propose une correction."
        ),
        tools=("document_search",),
        max_tokens=600,
    ),
    "compliance": AgentSpec(
        key="compliance",
        name="Conformité",
        description="Identifie les actions sensibles nécessitant une validation humaine.",
        system_prompt=(
            "Tu es un agent de conformité. Repère les actions sensibles (publication, envoi "
            "externe, suppression) et exige une validation humaine."
        ),
        tools=("policy_check",),
        permissions=(Permission.DOCUMENT_READ, Permission.REPORT_VALIDATE),
        max_tokens=400,
    ),
}


def get_agent(key: str) -> AgentSpec:
    agent = AGENTS.get(key)
    if agent is None:
        raise KeyError(f"Unknown agent: {key}")
    return agent


def list_agents() -> list[AgentSpec]:
    return list(AGENTS.values())
