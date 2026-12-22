import json
import uuid

from fastapi.testclient import TestClient

from app.ai.llm import ExtractiveChatProvider, LLMResult


class _FakeProvider:
    name = "fake"
    model = "fake-1"

    def __init__(self, text: str = "Texte suggéré.", captured: list | None = None) -> None:
        self._text = text
        self._captured = captured if captured is not None else []

    def chat(self, messages, *, context=None, max_tokens=None):
        self._captured.append({"messages": messages, "context": context, "max_tokens": max_tokens})
        return LLMResult(
            text=self._text,
            provider="fake",
            model="fake-1",
            prompt_tokens=10,
            completion_tokens=5,
            latency_ms=1,
        )


class _RaisingProvider:
    name = "fake"
    model = "fake-1"

    def chat(self, messages, *, context=None, max_tokens=None):
        raise ConnectionError("ollama down")


def _headers(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def _patch(monkeypatch, provider) -> None:
    monkeypatch.setattr(
        "app.modules.cv.ai_service.get_llm_provider", lambda: provider
    )


def test_suggest_success(client: TestClient, register, monkeypatch) -> None:
    account = register(email="cv-ai-ok@example.com")
    captured: list = []
    _patch(monkeypatch, _FakeProvider(captured=captured))

    response = client.post(
        "/api/v1/cv/ai/suggest",
        headers=_headers(account["access_token"]),
        json={"kind": "summary", "current_text": "Dev backend", "context": {"role": "Backend"}},
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body == {"text": "Texte suggéré.", "provider": "fake", "model": "fake-1"}
    assert captured[0]["max_tokens"] is None
    messages = captured[0]["messages"]
    assert messages[0].role == "system"
    assert "[à préciser]" in messages[0].content


def test_suggest_provider_failure_returns_503(client: TestClient, register, monkeypatch) -> None:
    account = register(email="cv-ai-503@example.com")
    _patch(monkeypatch, _RaisingProvider())

    response = client.post(
        "/api/v1/cv/ai/suggest",
        headers=_headers(account["access_token"]),
        json={"kind": "headline", "current_text": "Dev"},
    )
    assert response.status_code == 503, response.text
    assert response.json()["error"]["code"] == "ai_unavailable"


def test_suggest_extractive_provider_returns_503(client: TestClient, register, monkeypatch) -> None:
    account = register(email="cv-ai-extractive@example.com")
    _patch(monkeypatch, ExtractiveChatProvider())

    response = client.post(
        "/api/v1/cv/ai/suggest",
        headers=_headers(account["access_token"]),
        json={"kind": "summary", "current_text": "Dev"},
    )
    assert response.status_code == 503, response.text
    assert response.json()["error"]["code"] == "ai_unavailable"


def test_suggest_invalid_kind_returns_422(client: TestClient, register) -> None:
    account = register(email="cv-ai-422@example.com")
    response = client.post(
        "/api/v1/cv/ai/suggest",
        headers=_headers(account["access_token"]),
        json={"kind": "unknown"},
    )
    assert response.status_code == 422, response.text


def test_suggest_unauthenticated_returns_401(client: TestClient) -> None:
    response = client.post("/api/v1/cv/ai/suggest", json={"kind": "summary"})
    assert response.status_code == 401, response.text


def test_suggest_cover_letter_uses_resume_and_max_tokens(
    client: TestClient, register, monkeypatch
) -> None:
    account = register(email="cv-ai-cover@example.com")
    headers = _headers(account["access_token"])
    created = client.post(
        "/api/v1/cv/resumes",
        headers=headers,
        json={
            "title": "Mon CV",
            "content": {
                "basics": {
                    "first_name": "Marie",
                    "last_name": "Dupont",
                    "headline": "Data analyste",
                },
                "experiences": [
                    {"title": "Analyste", "company": "Acme", "description": "Dashboards BI"}
                ],
            },
        },
    )
    assert created.status_code == 201, created.text
    resume_id = created.json()["id"]

    captured: list = []
    _patch(monkeypatch, _FakeProvider(text="Madame, Monsieur,", captured=captured))
    response = client.post(
        "/api/v1/cv/ai/suggest",
        headers=headers,
        json={
            "kind": "cover_letter",
            "resume_id": resume_id,
            "context": {"company": "DataCo", "role": "Analyste senior"},
        },
    )
    assert response.status_code == 200, response.text
    assert captured[0]["max_tokens"] == 1500
    user_content = captured[0]["messages"][-1].content
    assert "Marie" in user_content
    assert "Acme" in user_content


def test_suggest_cover_letter_foreign_resume_returns_404(
    client: TestClient, register, monkeypatch
) -> None:
    owner = register(email="cv-ai-owner@example.com")
    stranger = register(email="cv-ai-stranger@example.com")
    created = client.post(
        "/api/v1/cv/resumes",
        headers=_headers(owner["access_token"]),
        json={"title": "CV proprio"},
    )
    assert created.status_code == 201, created.text
    _patch(monkeypatch, _FakeProvider())

    response = client.post(
        "/api/v1/cv/ai/suggest",
        headers=_headers(stranger["access_token"]),
        json={"kind": "cover_letter", "resume_id": created.json()["id"]},
    )
    assert response.status_code == 404, response.text
    # sanity: random uuid also 404
    response = client.post(
        "/api/v1/cv/ai/suggest",
        headers=_headers(stranger["access_token"]),
        json={"kind": "cover_letter", "resume_id": str(uuid.uuid4())},
    )
    assert response.status_code == 404, response.text


class _JSONFakeProvider:
    name = "fake"
    model = "fake-1"

    def __init__(self, text: str) -> None:
        self._text = text
        self.calls: list[dict] = []

    def chat(self, messages, *, context=None, max_tokens=None, json_mode=False):
        self.calls.append(
            {
                "messages": messages,
                "context": context,
                "max_tokens": max_tokens,
                "json_mode": json_mode,
            }
        )
        return LLMResult(
            text=self._text,
            provider="fake",
            model="fake-1",
            prompt_tokens=10,
            completion_tokens=5,
            latency_ms=1,
        )


class _RaisingJSONProvider:
    name = "fake"
    model = "fake-1"

    def chat(self, messages, *, context=None, max_tokens=None, json_mode=False):
        raise ConnectionError("ollama down")


def _create_ai_resume(
    client: TestClient, headers: dict[str, str], *, job_description: str = ""
) -> str:
    response = client.post(
        "/api/v1/cv/resumes",
        headers=headers,
        json={
            "title": "CV IA",
            "job_description": job_description,
            "content": {
                "basics": {
                    "first_name": "Marie",
                    "last_name": "Dupont",
                    "headline": "Analyste",
                },
                "summary": "Analyste de données avec 3 ans d'expérience.",
                "experiences": [
                    {
                        "title": "Analyste",
                        "company": "Acme",
                        "description": "Tableaux de bord BI.",
                        "achievements": ["Rapports automatisés"],
                    }
                ],
            },
        },
    )
    assert response.status_code == 201, response.text
    return response.json()["id"]


def test_suggest_variants_returns_three_and_aggregates_warnings(
    client: TestClient, register, monkeypatch
) -> None:
    account = register(email="cv-ai-variants@example.com")
    provider = _JSONFakeProvider(
        "1. Piloté 3 projets.\n"
        "2. Géré 3 projets avec +35 % de marge.\n"
        "3. Coordonné 3 projets."
    )
    _patch(monkeypatch, provider)

    response = client.post(
        "/api/v1/cv/ai/suggest",
        headers=_headers(account["access_token"]),
        json={
            "kind": "variants",
            "current_text": "Géré 3 projets.",
            "context": {"role": "PM"},
        },
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert len(body["variants"]) == 3
    assert body["text"] == body["variants"][0]
    assert body["provider"] == "fake"
    assert any("35" in warning for warning in body["warnings"])
    assert provider.calls[0]["max_tokens"] is None


def test_suggest_experience_full_parses_json_and_grounds(
    client: TestClient, register, monkeypatch
) -> None:
    account = register(email="cv-ai-expfull@example.com")
    description = "Piloté 4 projets avec +25 % de livraison."
    provider = _JSONFakeProvider(
        json.dumps(
            {
                "description": description,
                "achievements": ["Réduit les coûts de 20 %"],
            }
        )
    )
    _patch(monkeypatch, provider)

    response = client.post(
        "/api/v1/cv/ai/suggest",
        headers=_headers(account["access_token"]),
        json={
            "kind": "experience_full",
            "current_text": "Piloté 4 projets.",
            "context": {
                "title": "Chef de projet",
                "company": "Acme",
                "start_date": "2020-01",
                "basics": {"first_name": "Marie"},
            },
        },
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["text"] == description
    assert body["description"] == description
    assert body["achievements"] == ["Réduit les coûts de 20 %"]
    assert body["variants"] == []
    assert any("25" in warning for warning in body["warnings"])
    assert any("20" in warning for warning in body["warnings"])
    assert provider.calls[0]["json_mode"] is True


def test_suggest_experience_full_invalid_json_returns_503(
    client: TestClient, register, monkeypatch
) -> None:
    account = register(email="cv-ai-expfull-json@example.com")
    _patch(monkeypatch, _JSONFakeProvider("pas du json"))

    response = client.post(
        "/api/v1/cv/ai/suggest",
        headers=_headers(account["access_token"]),
        json={"kind": "experience_full", "current_text": "Dev"},
    )
    assert response.status_code == 503, response.text
    assert response.json()["error"]["code"] == "ai_unavailable"


def test_suggest_summary_reports_invented_metric(
    client: TestClient, register, monkeypatch
) -> None:
    account = register(email="cv-ai-ground@example.com")
    _patch(monkeypatch, _FakeProvider(text="J'ai augmenté les ventes de +35 %."))

    response = client.post(
        "/api/v1/cv/ai/suggest",
        headers=_headers(account["access_token"]),
        json={
            "kind": "summary",
            "current_text": "J'ai augmenté les ventes.",
        },
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["text"] == "J'ai augmenté les ventes de +35 %."
    assert any("35" in warning for warning in body["warnings"])


def test_rewrite_updates_fields_and_reports_changes(
    client: TestClient, register, monkeypatch
) -> None:
    account = register(email="cv-ai-rewrite@example.com")
    headers = _headers(account["access_token"])
    resume_id = _create_ai_resume(client, headers)

    provider = _JSONFakeProvider(
        json.dumps(
            {
                "headline": "Analyste de données senior",
                "summary": (
                    "Analyste de données avec 3 ans d'expérience, spécialisé en BI."
                ),
                "experiences": [
                    {
                        "description": "Tableaux de bord BI et pilotage de la performance.",
                        "achievements": ["Rapports automatisés"],
                    }
                ],
            }
        )
    )
    _patch(monkeypatch, provider)

    response = client.post(
        f"/api/v1/cv/resumes/{resume_id}/rewrite",
        headers=headers,
        json={"job_description": "Poste Python orienté data"},
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["provider"] == "fake"
    assert body["warnings"] == []
    assert body["content"]["basics"]["headline"] == "Analyste de données senior"
    assert "spécialisé en BI" in body["content"]["summary"]
    assert (
        body["content"]["experiences"][0]["description"]
        == "Tableaux de bord BI et pilotage de la performance."
    )
    fields = {change["field"] for change in body["changes"]}
    assert {"headline", "summary", "experiences[0].description"} <= fields
    summary_change = next(
        change for change in body["changes"] if change["field"] == "summary"
    )
    assert summary_change["before"] == "Analyste de données avec 3 ans d'expérience."
    assert "spécialisé en BI" in summary_change["after"]
    assert provider.calls[0]["json_mode"] is True
    assert provider.calls[0]["max_tokens"] == 4000
    assert "Poste Python orienté data" in provider.calls[0]["messages"][-1].content

    original = client.get(f"/api/v1/cv/resumes/{resume_id}", headers=headers).json()
    assert original["content"]["summary"] == "Analyste de données avec 3 ans d'expérience."


def test_rewrite_reverts_invented_metric_and_preserves_missing_fields(
    client: TestClient, register, monkeypatch
) -> None:
    account = register(email="cv-ai-rewrite-guard@example.com")
    headers = _headers(account["access_token"])
    resume_id = _create_ai_resume(client, headers)

    provider = _JSONFakeProvider(
        json.dumps(
            {
                "summary": "Analyste avec 3 ans d'expérience et +35 % de croissance.",
                "experiences": [
                    {"description": "Pilotage de tableaux de bord BI."}
                ],
            }
        )
    )
    _patch(monkeypatch, provider)

    response = client.post(
        f"/api/v1/cv/resumes/{resume_id}/rewrite",
        headers=headers,
        json={},
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["content"]["summary"] == "Analyste de données avec 3 ans d'expérience."
    assert (
        body["content"]["experiences"][0]["description"]
        == "Pilotage de tableaux de bord BI."
    )
    assert body["content"]["experiences"][0]["achievements"] == [
        "Rapports automatisés"
    ]
    assert any("35" in warning for warning in body["warnings"])
    fields = {change["field"] for change in body["changes"]}
    assert "summary" not in fields
    assert "experiences[0].description" in fields


def test_rewrite_invalid_json_returns_503(
    client: TestClient, register, monkeypatch
) -> None:
    account = register(email="cv-ai-rewrite-json@example.com")
    headers = _headers(account["access_token"])
    resume_id = _create_ai_resume(client, headers)
    _patch(monkeypatch, _JSONFakeProvider("pas du json"))

    response = client.post(
        f"/api/v1/cv/resumes/{resume_id}/rewrite", headers=headers, json={}
    )
    assert response.status_code == 503, response.text
    assert response.json()["error"]["code"] == "ai_unavailable"


def test_rewrite_provider_errors_return_503(
    client: TestClient, register, monkeypatch
) -> None:
    account = register(email="cv-ai-rewrite-503@example.com")
    headers = _headers(account["access_token"])
    resume_id = _create_ai_resume(client, headers)

    _patch(monkeypatch, _RaisingJSONProvider())
    raising = client.post(
        f"/api/v1/cv/resumes/{resume_id}/rewrite", headers=headers, json={}
    )
    assert raising.status_code == 503, raising.text

    _patch(monkeypatch, ExtractiveChatProvider())
    extractive = client.post(
        f"/api/v1/cv/resumes/{resume_id}/rewrite", headers=headers, json={}
    )
    assert extractive.status_code == 503, extractive.text
    assert extractive.json()["error"]["code"] == "ai_unavailable"


def test_rewrite_foreign_resume_returns_404(
    client: TestClient, register, monkeypatch
) -> None:
    owner = register(email="cv-ai-rewrite-owner@example.com")
    stranger = register(email="cv-ai-rewrite-stranger@example.com")
    resume_id = _create_ai_resume(client, _headers(owner["access_token"]))
    _patch(monkeypatch, _JSONFakeProvider("{}"))

    response = client.post(
        f"/api/v1/cv/resumes/{resume_id}/rewrite",
        headers=_headers(stranger["access_token"]),
        json={},
    )
    assert response.status_code == 404, response.text


def test_rewrite_unauthenticated_returns_401(client: TestClient) -> None:
    response = client.post(f"/api/v1/cv/resumes/{uuid.uuid4()}/rewrite", json={})
    assert response.status_code == 401, response.text


def test_coach_returns_reply_with_resume_context(
    client: TestClient, register, monkeypatch
) -> None:
    account = register(email="cv-ai-coach@example.com")
    headers = _headers(account["access_token"])
    resume_id = _create_ai_resume(client, headers, job_description="Offre stockée")
    provider = _JSONFakeProvider("Conseil concret : ajoutez vos résultats chiffrés.")
    _patch(monkeypatch, provider)

    response = client.post(
        "/api/v1/cv/ai/coach",
        headers=headers,
        json={
            "messages": [{"role": "user", "content": "Comment améliorer mon CV ?"}],
            "resume_id": resume_id,
            "job_description": "Poste Data Analyst",
            "language": "fr",
        },
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body == {
        "reply": "Conseil concret : ajoutez vos résultats chiffrés.",
        "provider": "fake",
        "model": "fake-1",
    }
    sent = provider.calls[0]["messages"]
    system_content = sent[0].content
    assert sent[0].role == "system"
    assert "Marie" in system_content
    assert "Poste Data Analyst" in system_content
    assert sent[-1].role == "user"
    assert sent[-1].content == "Comment améliorer mon CV ?"


def test_coach_falls_back_to_resume_job_description(
    client: TestClient, register, monkeypatch
) -> None:
    account = register(email="cv-ai-coach-jd@example.com")
    headers = _headers(account["access_token"])
    resume_id = _create_ai_resume(client, headers, job_description="Offre stockée")
    provider = _JSONFakeProvider("Conseil.")
    _patch(monkeypatch, provider)

    response = client.post(
        "/api/v1/cv/ai/coach",
        headers=headers,
        json={
            "messages": [{"role": "user", "content": "Que faire ?"}],
            "resume_id": resume_id,
        },
    )
    assert response.status_code == 200, response.text
    assert "Offre stockée" in provider.calls[0]["messages"][0].content


def test_coach_provider_unavailable_returns_503(
    client: TestClient, register, monkeypatch
) -> None:
    account = register(email="cv-ai-coach-503@example.com")
    headers = _headers(account["access_token"])

    _patch(monkeypatch, _RaisingJSONProvider())
    response = client.post(
        "/api/v1/cv/ai/coach",
        headers=headers,
        json={"messages": [{"role": "user", "content": "Aide"}]},
    )
    assert response.status_code == 503, response.text

    _patch(monkeypatch, ExtractiveChatProvider())
    response = client.post(
        "/api/v1/cv/ai/coach",
        headers=headers,
        json={"messages": [{"role": "user", "content": "Aide"}]},
    )
    assert response.status_code == 503, response.text
    assert response.json()["error"]["code"] == "ai_unavailable"


def test_coach_foreign_resume_returns_404(
    client: TestClient, register, monkeypatch
) -> None:
    owner = register(email="cv-ai-coach-owner@example.com")
    stranger = register(email="cv-ai-coach-stranger@example.com")
    resume_id = _create_ai_resume(client, _headers(owner["access_token"]))
    _patch(monkeypatch, _JSONFakeProvider("Conseil."))

    response = client.post(
        "/api/v1/cv/ai/coach",
        headers=_headers(stranger["access_token"]),
        json={
            "messages": [{"role": "user", "content": "Aide"}],
            "resume_id": resume_id,
        },
    )
    assert response.status_code == 404, response.text


def test_coach_validation_limits(client: TestClient, register) -> None:
    account = register(email="cv-ai-coach-422@example.com")
    headers = _headers(account["access_token"])

    too_long = client.post(
        "/api/v1/cv/ai/coach",
        headers=headers,
        json={"messages": [{"role": "user", "content": "x" * 4001}]},
    )
    assert too_long.status_code == 422, too_long.text

    too_many = client.post(
        "/api/v1/cv/ai/coach",
        headers=headers,
        json={
            "messages": [
                {"role": "user", "content": f"m{i}"} for i in range(21)
            ]
        },
    )
    assert too_many.status_code == 422, too_many.text


def test_coach_unauthenticated_returns_401(client: TestClient) -> None:
    response = client.post(
        "/api/v1/cv/ai/coach",
        json={"messages": [{"role": "user", "content": "Aide"}]},
    )
    assert response.status_code == 401, response.text
