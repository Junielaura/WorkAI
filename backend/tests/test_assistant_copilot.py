
from dataclasses import replace

import fitz
from fastapi.testclient import TestClient

from app.ai.llm import LLMResult
from app.core.config import settings
from app.modules.copilot import agents as copilot_agents


def _headers(token: str, org_id: str) -> dict[str, str]:
    return {
        "Authorization": f"Bearer {token}",
        "X-Organization-Id": org_id,
    }


def _pdf_bytes(text: str) -> bytes:
    document = fitz.open()
    page = document.new_page()
    page.insert_text((72, 72), text)
    data = document.tobytes()
    document.close()
    return data


def _upload(client: TestClient, headers: dict[str, str], text: str) -> str:
    response = client.post(
        "/api/v1/documents",
        headers=headers,
        files={"file": ("rapport.pdf", _pdf_bytes(text), "application/pdf")},
    )
    assert response.status_code == 201, response.text
    assert response.json()["status"] == "ready"
    return response.json()["id"]


def _conversation(client: TestClient, headers: dict[str, str]) -> str:
    response = client.post(
        "/api/v1/assistant/conversations", headers=headers, json={}
    )
    assert response.status_code == 201, response.text
    return response.json()["id"]


def _add_member(
    client: TestClient, owner_headers: dict[str, str], email: str, role: str
) -> dict:
    response = client.post(
        "/api/v1/organizations/current/members",
        headers=owner_headers,
        json={"email": email, "role": role},
    )
    assert response.status_code == 201, response.text
    return response.json()


def test_assistant_answer_has_sources_and_meters_usage(
    client: TestClient, register
) -> None:
    account = register(email="assistant@example.com")
    headers = _headers(account["access_token"], account["organization_id"])
    document_id = _upload(
        client, headers, "Le chiffre d'affaires revenus progresse de 12% en 2026"
    )

    conversation_id = _conversation(client, headers)
    answer = client.post(
        f"/api/v1/assistant/conversations/{conversation_id}/messages",
        headers=headers,
        json={"question": "Quelle est l'évolution des revenus ?"},
    )
    assert answer.status_code == 201, answer.text
    body = answer.json()
    assistant = body["assistant_message"]
    assert assistant["abstained"] is False
    assert assistant["provider"] == "extractive"
    assert assistant["content"]
    assert assistant["sources"]
    source = assistant["sources"][0]
    assert source["document_id"] == document_id
    assert source["page_number"] == 1
    assert "revenus" in source["snippet"].lower()

    detail = client.get(
        f"/api/v1/assistant/conversations/{conversation_id}", headers=headers
    )
    assert detail.status_code == 200
    messages = detail.json()["messages"]
    assert [item["role"] for item in messages] == ["user", "assistant"]
    assert messages[1]["sources"]

    usage = client.get("/api/v1/assistant/usage", headers=headers)
    assert usage.status_code == 200
    summary = usage.json()
    assert summary["calls"] >= 1
    assert summary["total_tokens"] > 0
    assert summary["cost_estimate"] >= 0


def test_assistant_abstains_without_sources(client: TestClient, register) -> None:
    account = register(email="assistant-empty@example.com")
    headers = _headers(account["access_token"], account["organization_id"])
    conversation_id = _conversation(client, headers)

    answer = client.post(
        f"/api/v1/assistant/conversations/{conversation_id}/messages",
        headers=headers,
        json={"question": "Quel est le budget 2027 ?"},
    )
    assert answer.status_code == 201, answer.text
    assistant = answer.json()["assistant_message"]
    assert assistant["abstained"] is True
    assert assistant["content"] == settings.ABSTAIN_MESSAGE
    assert assistant["sources"] == []
    assert assistant["provider"] is None


def test_assistant_is_tenant_and_user_scoped(client: TestClient, register) -> None:
    owner = register(email="as-owner@example.com", organization_name="As A")
    stranger = register(email="as-stranger@example.com", organization_name="As B")
    owner_headers = _headers(owner["access_token"], owner["organization_id"])
    _upload(client, owner_headers, "Données confidentielles revenus 2026")
    conversation_id = _conversation(client, owner_headers)

    stranger_headers = _headers(
        stranger["access_token"], stranger["organization_id"]
    )
    assert (
        client.get(
            f"/api/v1/assistant/conversations/{conversation_id}",
            headers=stranger_headers,
        ).status_code
        == 404
    )
    assert (
        client.post(
            f"/api/v1/assistant/conversations/{conversation_id}/messages",
            headers=stranger_headers,
            json={"question": "revenus"},
        ).status_code
        == 404
    )

    colleague = register(email="as-colleague@example.com", organization_name="As C")
    _add_member(client, owner_headers, "as-colleague@example.com", "collaborator")
    colleague_headers = _headers(
        colleague["access_token"], owner["organization_id"]
    )
    assert (
        client.get(
            f"/api/v1/assistant/conversations/{conversation_id}",
            headers=colleague_headers,
        ).status_code
        == 404
    )


def test_reader_can_chat_but_not_launch_mission(
    client: TestClient, register
) -> None:
    owner = register(email="rc-owner@example.com", organization_name="RC Team")
    reader = register(email="rc-reader@example.com", organization_name="Reader RC")
    _add_member(
        client,
        _headers(owner["access_token"], owner["organization_id"]),
        "rc-reader@example.com",
        "reader",
    )

    owner_headers = _headers(owner["access_token"], owner["organization_id"])
    _upload(client, owner_headers, "Rapport revenus et charges 2026")
    reader_headers = _headers(reader["access_token"], owner["organization_id"])

    conversation_id = _conversation(client, reader_headers)
    answer = client.post(
        f"/api/v1/assistant/conversations/{conversation_id}/messages",
        headers=reader_headers,
        json={"question": "revenus"},
    )
    assert answer.status_code == 201
    assert answer.json()["assistant_message"]["abstained"] is False

    denied = client.post(
        "/api/v1/copilot/missions",
        headers=reader_headers,
        json={"objective": "Analyser les revenus"},
    )
    assert denied.status_code == 403

    assert (
        client.get("/api/v1/assistant/usage", headers=reader_headers).status_code
        == 403
    )


def test_mission_pipeline_requires_human_approval(
    client: TestClient, register
) -> None:
    account = register(email="mission@example.com")
    headers = _headers(account["access_token"], account["organization_id"])
    document_id = _upload(client, headers, "Revenus 2026 en hausse de 12%")

    created = client.post(
        "/api/v1/copilot/missions",
        headers=headers,
        json={
            "objective": "Analyser la progression des revenus",
            "document_ids": [document_id],
        },
    )
    assert created.status_code == 201, created.text
    mission = created.json()
    assert mission["status"] == "awaiting_approval"
    steps = mission["steps"]
    assert [step["agent"] for step in steps] == [
        "planner",
        "researcher",
        "document_analyst",
        "reviewer",
        "writer",
    ]
    assert steps[0]["status"] == "completed"
    assert steps[1]["status"] == "completed"
    assert "[1]" in steps[1]["output_text"]
    assert steps[-1]["requires_approval"] is True
    assert steps[-1]["status"] == "awaiting_approval"
    assert all(step["provider"] in {"extractive", None} for step in steps)

    approved = client.post(
        f"/api/v1/copilot/missions/{mission['id']}/approve", headers=headers
    )
    assert approved.status_code == 200, approved.text
    completed = approved.json()
    assert completed["status"] == "completed"
    assert completed["steps"][-1]["status"] == "approved"
    assert completed["steps"][-1]["approved_by"] == account["user_id"]

    usage = client.get("/api/v1/assistant/usage", headers=headers)
    assert usage.status_code == 200
    assert usage.json()["calls"] >= 3


def test_mission_can_be_rejected(client: TestClient, register) -> None:
    account = register(email="mission-reject@example.com")
    headers = _headers(account["access_token"], account["organization_id"])
    _upload(client, headers, "Revenus et objectifs commerciaux 2026")

    created = client.post(
        "/api/v1/copilot/missions",
        headers=headers,
        json={"objective": "Synthétiser les revenus"},
    )
    assert created.status_code == 201, created.text
    mission_id = created.json()["id"]

    rejected = client.post(
        f"/api/v1/copilot/missions/{mission_id}/reject", headers=headers
    )
    assert rejected.status_code == 200, rejected.text
    assert rejected.json()["status"] == "rejected"
    assert rejected.json()["steps"][-1]["status"] == "rejected"


def test_mission_fails_without_sources(client: TestClient, register) -> None:
    account = register(email="mission-empty@example.com")
    headers = _headers(account["access_token"], account["organization_id"])

    created = client.post(
        "/api/v1/copilot/missions",
        headers=headers,
        json={"objective": "Analyser un sujet sans document"},
    )
    assert created.status_code == 201, created.text
    mission = created.json()
    assert mission["status"] == "failed"
    assert mission["error_message"] == settings.ABSTAIN_MESSAGE
    assert len(mission["steps"]) == 1
    assert mission["steps"][0]["agent"] == "researcher"


def test_mission_roles_and_tenant_isolation(client: TestClient, register) -> None:
    owner = register(email="mr-owner@example.com", organization_name="MR Team")
    validator = register(email="mr-validator@example.com", organization_name="MR Home")
    collaborator = register(email="mr-collab@example.com", organization_name="MR Collab")
    owner_headers = _headers(owner["access_token"], owner["organization_id"])
    _add_member(client, owner_headers, "mr-validator@example.com", "validator")
    _add_member(client, owner_headers, "mr-collab@example.com", "collaborator")
    _upload(client, owner_headers, "Revenus consolidés 2026")

    collaborator_headers = _headers(
        collaborator["access_token"], owner["organization_id"]
    )
    created = client.post(
        "/api/v1/copilot/missions",
        headers=collaborator_headers,
        json={"objective": "Analyser les revenus"},
    )
    assert created.status_code == 201, created.text
    mission_id = created.json()["id"]

    denied = client.post(
        f"/api/v1/copilot/missions/{mission_id}/approve", headers=collaborator_headers
    )
    assert denied.status_code == 403

    validator_headers = _headers(validator["access_token"], owner["organization_id"])
    approved = client.post(
        f"/api/v1/copilot/missions/{mission_id}/approve", headers=validator_headers
    )
    assert approved.status_code == 200, approved.text
    assert approved.json()["status"] == "completed"

    foreign = register(email="mr-foreign@example.com", organization_name="MR Foreign")
    foreign_headers = _headers(foreign["access_token"], foreign["organization_id"])
    assert (
        client.get(
            f"/api/v1/copilot/missions/{mission_id}", headers=foreign_headers
        ).status_code
        == 404
    )
    assert (
        client.post(
            f"/api/v1/copilot/missions/{mission_id}/approve", headers=foreign_headers
        ).status_code
        == 404
    )


def test_agent_registry_exposes_seven_agents(client: TestClient, register) -> None:
    account = register(email="agents@example.com")
    headers = _headers(account["access_token"], account["organization_id"])

    assistant_agents = client.get("/api/v1/assistant/agents", headers=headers)
    assert assistant_agents.status_code == 200
    keys = {agent["key"] for agent in assistant_agents.json()}
    assert keys == {
        "planner",
        "researcher",
        "document_analyst",
        "data_analyst",
        "writer",
        "reviewer",
        "compliance",
    }

    copilot_agents = client.get("/api/v1/copilot/agents", headers=headers)
    assert copilot_agents.status_code == 200
    assert len(copilot_agents.json()) == 7


class _FakeProvider:
    name = "fake"
    model = "fake-v1"

    def __init__(self, text: str, captured: list) -> None:
        self._text = text
        self._captured = captured

    def chat(self, messages, *, context=None):
        self._captured.append(messages)
        return LLMResult(
            text=self._text,
            provider="fake",
            model="fake-v1",
            prompt_tokens=10,
            completion_tokens=5,
            latency_ms=1,
        )


def test_assistant_uses_conversation_history(client: TestClient, register, monkeypatch) -> None:
    account = register(email="history@example.com")
    headers = _headers(account["access_token"], account["organization_id"])
    _upload(client, headers, "Les revenus et les charges progressent en 2026")

    captured: list = []
    monkeypatch.setattr(
        "app.modules.assistant.service.get_llm_provider",
        lambda: _FakeProvider("Synthèse fondée sur les sources [1].", captured),
    )
    conversation_id = _conversation(client, headers)
    first = client.post(
        f"/api/v1/assistant/conversations/{conversation_id}/messages",
        headers=headers,
        json={"question": "Quels sont les revenus et les charges ?"},
    )
    assert first.status_code == 201, first.text
    second = client.post(
        f"/api/v1/assistant/conversations/{conversation_id}/messages",
        headers=headers,
        json={"question": "Ces revenus incluent-ils les charges ?"},
    )
    assert second.status_code == 201, second.text
    assert second.json()["assistant_message"]["abstained"] is False

    last_prompt = captured[-1][-1].content
    assert "Échanges précédents" in last_prompt
    assert "Quels sont les revenus et les charges ?" in last_prompt


def test_assistant_abstains_when_answer_has_no_valid_citation(
    client: TestClient, register, monkeypatch
) -> None:
    account = register(email="uncited@example.com")
    headers = _headers(account["access_token"], account["organization_id"])
    _upload(client, headers, "Les revenus 2026 progressent fortement")

    monkeypatch.setattr(
        "app.modules.assistant.service.get_llm_provider",
        lambda: _FakeProvider("Les revenus 2026 sont excellents, sans doute.", []),
    )
    conversation_id = _conversation(client, headers)
    answer = client.post(
        f"/api/v1/assistant/conversations/{conversation_id}/messages",
        headers=headers,
        json={"question": "Comment évoluent les revenus ?"},
    )
    assert answer.status_code == 201, answer.text
    assistant = answer.json()["assistant_message"]
    assert assistant["abstained"] is True
    assert "sans doute" not in assistant["content"]
    # Les sources récupérées restent visibles et la consommation est métrologée.
    assert assistant["sources"]
    assert assistant["provider"] == "fake"


def test_agent_registry_exposes_governance(client: TestClient, register) -> None:
    account = register(email="governance@example.com")
    headers = _headers(account["access_token"], account["organization_id"])

    response = client.get("/api/v1/copilot/agents", headers=headers)
    assert response.status_code == 200
    agents = {agent["key"]: agent for agent in response.json()}
    for agent in agents.values():
        assert isinstance(agent["tools"], list)
        assert isinstance(agent["permissions"], list)
        assert isinstance(agent["max_tokens"], int)
    assert agents["writer"]["max_tokens"] == 1200
    assert "document_search" in agents["researcher"]["tools"]
    assert agents["planner"]["permissions"] == []


def test_mission_fails_when_agent_budget_is_exceeded(
    client: TestClient, register, monkeypatch
) -> None:
    account = register(email="budget@example.com")
    headers = _headers(account["access_token"], account["organization_id"])
    _upload(client, headers, "Revenus 2026 en hausse de 12%")

    original = copilot_agents.AGENTS["document_analyst"]
    monkeypatch.setitem(
        copilot_agents.AGENTS,
        "document_analyst",
        replace(original, max_tokens=1),
    )

    created = client.post(
        "/api/v1/copilot/missions",
        headers=headers,
        json={"objective": "Analyser la progression des revenus"},
    )
    assert created.status_code == 201, created.text
    mission = created.json()
    assert mission["status"] == "failed"
    assert "Budget" in (mission["error_message"] or "")
    analyst = next(step for step in mission["steps"] if step["agent"] == "document_analyst")
    assert analyst["status"] == "failed"
    assert "Budget" in analyst["output_text"]
