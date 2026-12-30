import json

from fastapi.testclient import TestClient

from app.ai.llm import LLMResult
from app.modules.cv.analysis import analyze_content
from app.modules.cv.rich_text import rich_text_to_plain_text
from app.modules.cv.schemas import ResumeContent


class _FakeProvider:
    name = "fake"
    model = "fake-1"

    def __init__(self, text: str, captured: list | None = None) -> None:
        self._text = text
        self._captured = captured if captured is not None else []

    def chat(self, messages, *, context=None, max_tokens=None, json_mode=False):
        self._captured.append(
            {
                "messages": messages,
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


def _headers(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def _patch(monkeypatch, provider) -> None:
    monkeypatch.setattr("app.modules.cv.ai_service.get_llm_provider", lambda: provider)


def _rich_resume(client: TestClient, headers: dict[str, str]) -> str:
    response = client.post(
        "/api/v1/cv/resumes",
        headers=headers,
        json={
            "title": "CV riche",
            "language": "fr",
            "content": {
                "basics": {
                    "first_name": "Camille",
                    "last_name": "Martin",
                    "headline": "Développeuse backend",
                },
                "summary": (
                    '<p><b>Profil</b> développeuse backend expérimentée.</p>'
                    "<ul><li>API robustes</li></ul>"
                ),
                "experiences": [
                    {
                        "title": "Développeuse",
                        "company": "Acme",
                        "start_date": "2020-01",
                        "description": (
                            '<p data-align="center"><i>Description</i> riche en '
                            "backend.</p>"
                        ),
                        "achievements": ["<ul><li>API fiables</li></ul>"],
                    }
                ],
                "education": [
                    {
                        "degree": "Master",
                        "school": "Université",
                        "description": "<p>Formation riche en informatique.</p>",
                    }
                ],
                "custom_sections": [
                    {
                        "title": "Projets",
                        "items": [
                            {
                                "title": "Projet",
                                "description": "<p>Section riche et utile.</p>",
                            }
                        ],
                    }
                ],
            },
        },
    )
    assert response.status_code == 201, response.text
    return response.json()["id"]


def test_suggest_uses_plain_text_for_html_inputs(
    client: TestClient, register, monkeypatch
) -> None:
    account = register(email="cv-rich-suggest@example.com")
    captured: list = []
    _patch(monkeypatch, _FakeProvider("Suggestion.", captured))

    response = client.post(
        "/api/v1/cv/ai/suggest",
        headers=_headers(account["access_token"]),
        json={
            "kind": "summary",
            "current_text": "<p><b>Profil</b> backend.</p><ul><li>API</li></ul>",
            "context": {"description": "<p>Description <i>riche</i></p>"},
        },
    )
    assert response.status_code == 200, response.text
    sent = captured[0]["messages"][-1].content
    assert "<p>" not in sent
    assert "<b>" not in sent
    assert "Profil backend." in sent
    assert "Description riche" in sent


def test_translate_sends_plain_text_for_rich_resume(
    client: TestClient, register, monkeypatch
) -> None:
    account = register(email="cv-rich-translate@example.com")
    headers = _headers(account["access_token"])
    resume_id = _rich_resume(client, headers)
    captured: list = []
    translated = {
        "summary": "Experienced backend developer profile.",
        "experiences": [{"description": "Backend-rich description."}],
        "education": [{"description": "Computer science education."}],
        "custom_sections": [
            {"items": [{"description": "Useful rich section."}]}
        ],
    }
    _patch(monkeypatch, _FakeProvider(json.dumps(translated), captured))

    response = client.post(
        f"/api/v1/cv/resumes/{resume_id}/translate",
        headers=headers,
        json={"target_language": "en"},
    )
    assert response.status_code == 200, response.text
    sent = captured[0]["messages"][-1].content
    assert "<" not in sent
    assert "Profil développeuse backend expérimentée." in sent
    assert "- API robustes" in sent
    assert "Description riche en backend." in sent
    assert "Formation riche en informatique." in sent
    assert "Section riche et utile." in sent


def test_rewrite_uses_plain_text_for_html_inputs_and_diff(
    client: TestClient, register, monkeypatch
) -> None:
    account = register(email="cv-rich-rewrite@example.com")
    headers = _headers(account["access_token"])
    resume_id = _rich_resume(client, headers)
    captured: list = []
    rewritten = {
        "summary": "Profil développeuse backend confirmée.",
        "experiences": [{"description": "Description backend améliorée."}],
        "custom_sections": [
            {"items": [{"description": "Section améliorée."}]}
        ],
    }
    _patch(monkeypatch, _FakeProvider(json.dumps(rewritten), captured))

    response = client.post(
        f"/api/v1/cv/resumes/{resume_id}/rewrite",
        headers=headers,
        json={},
    )
    assert response.status_code == 200, response.text
    sent = captured[0]["messages"][-1].content
    assert "<" not in sent
    assert "Profil développeuse backend expérimentée." in sent
    assert "Description riche en backend." in sent
    assert "Section riche et utile." in sent
    body = response.json()
    changes = {change["field"]: change for change in body["changes"]}
    assert "<" not in changes["summary"]["before"]
    assert changes["summary"]["before"] == (
        "Profil développeuse backend expérimentée.\n- API robustes"
    )
    assert changes["experiences[0].description"]["before"] == "Description riche en backend."
    assert changes["custom_sections[0].items[0].description"]["before"] == "Section riche et utile."
    # Le contenu fusionné conserve le balisage riche et le texte traduit/réécrit.
    assert rich_text_to_plain_text(body["content"]["summary"]) == (
        "Profil développeuse backend confirmée."
    )
    assert "<b>" in body["content"]["summary"]


def test_rewrite_unchanged_html_field_keeps_original_markup(
    client: TestClient, register, monkeypatch
) -> None:
    account = register(email="cv-rich-rewrite-keep@example.com")
    headers = _headers(account["access_token"])
    resume_id = _rich_resume(client, headers)
    _patch(monkeypatch, _FakeProvider(json.dumps({"headline": "Titre conservé"})))

    response = client.post(
        f"/api/v1/cv/resumes/{resume_id}/rewrite",
        headers=headers,
        json={"sections": ["summary"]},
    )
    assert response.status_code == 200, response.text
    content = response.json()["content"]
    assert content["summary"].startswith("<p><b>Profil</b>")


def test_translate_preserves_rich_markup_while_sending_plain_text(
    client: TestClient, register, monkeypatch
) -> None:
    account = register(email="cv-rich-translate-keep@example.com")
    headers = _headers(account["access_token"])
    resume_id = _rich_resume(client, headers)
    captured: list = []
    translated = {
        "summary": "Experienced backend developer profile.\n- Reliable APIs",
        "experiences": [
            {
                "description": "Description rich in backend.",
                "achievements": ["- Reliable APIs"],
            }
        ],
        "education": [{"description": "Computer science education."}],
        "custom_sections": [{"items": [{"description": "Useful rich section."}]}],
    }
    _patch(monkeypatch, _FakeProvider(json.dumps(translated), captured))

    response = client.post(
        f"/api/v1/cv/resumes/{resume_id}/translate",
        headers=headers,
        json={"target_language": "en"},
    )
    assert response.status_code == 200, response.text
    content = response.json()["content"]

    # Prompt reste en texte brut.
    sent = captured[0]["messages"][-1].content
    assert "<" not in sent

    # Le paragraphe gras et la liste sont conservés.
    summary = content["summary"]
    assert "<b>" in summary
    assert "<ul>" in summary and "<li>" in summary
    assert "Reliable APIs" in rich_text_to_plain_text(summary)

    # L'alignement et l'italique du paragraphe sont conservés.
    description = content["experiences"][0]["description"]
    assert 'data-align="center"' in description
    assert "<i>" in description
    assert "Description rich in backend." in rich_text_to_plain_text(description)

    # La liste de réalisations est conservée.
    achievement = content["experiences"][0]["achievements"][0]
    assert "<ul>" in achievement and "<li>" in achievement
    assert "Reliable APIs" in rich_text_to_plain_text(achievement)

    # Les descriptions éducation / section personnalisée restent des paragraphes.
    assert content["education"][0]["description"].startswith("<p>")
    assert content["custom_sections"][0]["items"][0]["description"].startswith("<p>")


def test_translate_unchanged_text_keeps_exact_markup(
    client: TestClient, register, monkeypatch
) -> None:
    account = register(email="cv-rich-translate-same@example.com")
    headers = _headers(account["access_token"])
    resume_id = _rich_resume(client, headers)
    original = client.get(
        f"/api/v1/cv/resumes/{resume_id}", headers=headers
    ).json()["content"]["summary"]
    # Le fournisseur renvoie le texte brut original (inchangé).
    _patch(
        monkeypatch,
        _FakeProvider(
            json.dumps({"summary": rich_text_to_plain_text(original)})
        ),
    )

    response = client.post(
        f"/api/v1/cv/resumes/{resume_id}/translate",
        headers=headers,
        json={"target_language": "en"},
    )
    assert response.status_code == 200, response.text
    assert response.json()["content"]["summary"] == original


def test_rewrite_preserves_rich_markup_while_diff_stays_plain(
    client: TestClient, register, monkeypatch
) -> None:
    account = register(email="cv-rich-rewrite-markup@example.com")
    headers = _headers(account["access_token"])
    resume_id = _rich_resume(client, headers)
    captured: list = []
    rewritten = {
        "summary": "Profil développeuse backend confirmée.\n- API éprouvées",
        "experiences": [
            {
                "description": "Description backend améliorée.",
                "achievements": ["- API améliorées"],
            }
        ],
        "custom_sections": [{"items": [{"description": "Section améliorée."}]}],
    }
    _patch(monkeypatch, _FakeProvider(json.dumps(rewritten), captured))

    response = client.post(
        f"/api/v1/cv/resumes/{resume_id}/rewrite",
        headers=headers,
        json={},
    )
    assert response.status_code == 200, response.text
    body = response.json()
    content = body["content"]

    summary = content["summary"]
    assert "<b>" in summary
    assert "<ul>" in summary and "<li>" in summary
    assert "API éprouvées" in rich_text_to_plain_text(summary)

    description = content["experiences"][0]["description"]
    assert 'data-align="center"' in description
    assert "<i>" in description

    achievement = content["experiences"][0]["achievements"][0]
    assert "<ul>" in achievement and "API améliorées" in rich_text_to_plain_text(
        achievement
    )

    # Les diffs (before/after) restent du texte brut.
    changes = {change["field"]: change for change in body["changes"]}
    assert "<" not in changes["summary"]["before"]
    assert "<" not in changes["summary"]["after"]
    assert (
        changes["summary"]["before"]
        == "Profil développeuse backend expérimentée.\n- API robustes"
    )
    assert changes["summary"]["after"] == (
        "Profil développeuse backend confirmée.\n- API éprouvées"
    )


def test_rewrite_unknown_section_returns_400_without_provider_call(
    client: TestClient, register, monkeypatch
) -> None:
    account = register(email="cv-rich-rewrite-bad-section@example.com")
    headers = _headers(account["access_token"])
    resume_id = _rich_resume(client, headers)
    captured: list = []
    _patch(monkeypatch, _FakeProvider("{}", captured))

    response = client.post(
        f"/api/v1/cv/resumes/{resume_id}/rewrite",
        headers=headers,
        json={"sections": ["inconnu"]},
    )
    assert response.status_code == 400, response.text
    error = response.json()["error"]
    assert error["code"] == "app_error"
    assert "section" in error["message"].lower()
    # Aucun appel fournisseur n'est effectué.
    assert captured == []


def test_rewrite_mixed_unknown_section_still_rewrites_valid_section(
    client: TestClient, register, monkeypatch
) -> None:
    account = register(email="cv-rich-rewrite-mixed-section@example.com")
    headers = _headers(account["access_token"])
    resume_id = _rich_resume(client, headers)
    captured: list = []
    _patch(
        monkeypatch,
        _FakeProvider(
            json.dumps({"summary": "Profil backend confirmée."}), captured
        ),
    )

    response = client.post(
        f"/api/v1/cv/resumes/{resume_id}/rewrite",
        headers=headers,
        json={"sections": ["summary", "inconnu"]},
    )
    assert response.status_code == 200, response.text
    assert captured
    body = response.json()
    assert "Profil backend confirmée." in rich_text_to_plain_text(
        body["content"]["summary"]
    )


def test_analysis_uses_plain_text_not_markup() -> None:
    content = ResumeContent.model_validate(
        {
            "basics": {
                "first_name": "Camille",
                "last_name": "Martin",
                "headline": "Développeuse",
            },
            "summary": "<p><b>Développeuse</b> teh backend expérimentée</p>",
            "experiences": [
                {
                    "title": "Développeuse",
                    "company": "Acme",
                    "description": "<p>Conçu 200 000 utilisateurs.</p>",
                    "achievements": ["<ul><li>Réduit 40% de latence</li></ul>"],
                }
            ],
            "skills": [{"name": "Python"}],
        }
    )

    result = analyze_content(content)

    assert result.word_count == 18
    assert result.quantified_count == 2
    assert result.quantified_ratio == 1.0
    assert result.spelling_issues
    for issue in result.spelling_issues:
        assert "<" not in issue.context
        assert "data-align" not in issue.context
