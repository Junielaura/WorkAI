import json

from fastapi.testclient import TestClient

from app.ai.llm import ExtractiveChatProvider, LLMResult


class _FakeProvider:
    name = "fake"
    model = "fake-1"

    def __init__(self, text: str, captured: list | None = None) -> None:
        self._text = text
        self._captured = captured if captured is not None else []

    def chat(self, messages, *, context=None, max_tokens=None, json_mode=False):
        self._captured.append(
            {"messages": messages, "max_tokens": max_tokens, "json_mode": json_mode}
        )
        return LLMResult(
            text=self._text,
            provider="fake",
            model="fake-1",
            prompt_tokens=10,
            completion_tokens=5,
            latency_ms=1,
        )


def _headers(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def _patch(monkeypatch, provider) -> None:
    monkeypatch.setattr(
        "app.modules.cv.ai_service.get_llm_provider", lambda: provider
    )


def _create_resume(client: TestClient, headers: dict[str, str]) -> str:
    response = client.post(
        "/api/v1/cv/resumes",
        headers=headers,
        json={
            "title": "Mon CV",
            "language": "fr",
            "content": {
                "basics": {
                    "first_name": "Marie",
                    "last_name": "Dupont",
                    "headline": "Data analyste",
                },
                "summary": "Analyste de données expérimentée.",
                "experiences": [
                    {
                        "title": "Analyste",
                        "company": "Acme",
                        "start_date": "2020-01",
                        "description": "Tableaux de bord BI.",
                        "achievements": ["Rapports automatisés"],
                    }
                ],
                "skills": [{"name": "Python"}],
            },
        },
    )
    assert response.status_code == 201, response.text
    return response.json()["id"]


def test_translate_success_keeps_proper_nouns(
    client: TestClient, register, monkeypatch
) -> None:
    account = register(email="cv-tr-ok@example.com")
    headers = _headers(account["access_token"])
    resume_id = _create_resume(client, headers)

    translated = {
        "headline": "Data analyst",
        "summary": "Experienced data analyst.",
        "experiences": [
            {
                "title": "Analyst",
                "description": "BI dashboards.",
                "achievements": ["Automated reports"],
            }
        ],
    }
    captured: list = []
    _patch(monkeypatch, _FakeProvider(json.dumps(translated), captured))

    response = client.post(
        f"/api/v1/cv/resumes/{resume_id}/translate",
        headers=headers,
        json={"target_language": "en"},
    )
    assert response.status_code == 200, response.text
    content = response.json()["content"]
    assert content["basics"]["headline"] == "Data analyst"
    assert content["summary"] == "Experienced data analyst."
    assert content["experiences"][0]["title"] == "Analyst"
    assert content["experiences"][0]["description"] == "BI dashboards."
    assert content["experiences"][0]["achievements"][0] == "Automated reports"
    # Champs conservés : noms propres, entreprises, dates, compétences.
    assert content["experiences"][0]["company"] == "Acme"
    assert content["experiences"][0]["start_date"] == "2020-01"
    assert content["skills"][0]["name"] == "Python"
    assert content["basics"]["first_name"] == "Marie"
    assert captured[0]["json_mode"] is True
    assert captured[0]["max_tokens"] == 4000

    # Non persisté : le CV d'origine reste en français.
    original = client.get(f"/api/v1/cv/resumes/{resume_id}", headers=headers).json()
    assert original["language"] == "fr"
    assert original["content"]["summary"] == "Analyste de données expérimentée."


def test_translate_missing_field_falls_back(
    client: TestClient, register, monkeypatch
) -> None:
    account = register(email="cv-tr-fallback@example.com")
    headers = _headers(account["access_token"])
    resume_id = _create_resume(client, headers)
    _patch(monkeypatch, _FakeProvider(json.dumps({"summary": "Experienced data analyst."})))

    response = client.post(
        f"/api/v1/cv/resumes/{resume_id}/translate",
        headers=headers,
        json={"target_language": "en"},
    )
    assert response.status_code == 200, response.text
    content = response.json()["content"]
    assert content["summary"] == "Experienced data analyst."
    assert content["experiences"][0]["description"] == "Tableaux de bord BI."


def test_translate_invalid_json_returns_503(
    client: TestClient, register, monkeypatch
) -> None:
    account = register(email="cv-tr-json@example.com")
    headers = _headers(account["access_token"])
    resume_id = _create_resume(client, headers)
    _patch(monkeypatch, _FakeProvider("pas du json"))

    response = client.post(
        f"/api/v1/cv/resumes/{resume_id}/translate",
        headers=headers,
        json={"target_language": "en"},
    )
    assert response.status_code == 503, response.text
    assert response.json()["error"]["code"] == "ai_unavailable"


def test_translate_extractive_returns_503(
    client: TestClient, register, monkeypatch
) -> None:
    account = register(email="cv-tr-extract@example.com")
    headers = _headers(account["access_token"])
    resume_id = _create_resume(client, headers)
    _patch(monkeypatch, ExtractiveChatProvider())

    response = client.post(
        f"/api/v1/cv/resumes/{resume_id}/translate",
        headers=headers,
        json={"target_language": "en"},
    )
    assert response.status_code == 503, response.text
    assert response.json()["error"]["code"] == "ai_unavailable"


def test_translate_same_language_returns_400(
    client: TestClient, register, monkeypatch
) -> None:
    account = register(email="cv-tr-same@example.com")
    headers = _headers(account["access_token"])
    resume_id = _create_resume(client, headers)
    _patch(monkeypatch, _FakeProvider("{}"))

    response = client.post(
        f"/api/v1/cv/resumes/{resume_id}/translate",
        headers=headers,
        json={"target_language": "fr"},
    )
    assert response.status_code == 400, response.text


def test_translate_foreign_resume_returns_404(
    client: TestClient, register, monkeypatch
) -> None:
    owner = register(email="cv-tr-owner@example.com")
    stranger = register(email="cv-tr-stranger@example.com")
    resume_id = _create_resume(client, _headers(owner["access_token"]))
    _patch(monkeypatch, _FakeProvider("{}"))

    response = client.post(
        f"/api/v1/cv/resumes/{resume_id}/translate",
        headers=_headers(stranger["access_token"]),
        json={"target_language": "en"},
    )
    assert response.status_code == 404, response.text
